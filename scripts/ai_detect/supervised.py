"""Supervised detectors: a pre-trained one we adopt, and one we train ourselves.

DroidDetect (Orel et al., EMNLP 2025) is the strongest openly released code detector we
found: a ModernBERT encoder trained on DroidCollection (over 1M samples, 43 generators,
7 languages incl. Python, JavaScript, Java, C#), reporting weighted F1 of about 0.95-0.97
(binary) across domains and 0.92 recall on adversarially "humanised" code. Weights are
Apache-2.0 on Hugging Face (project-droid/DroidDetect-Base, -Large, -*-Binary, -*-Ternary).

GPTSniffer-style fine-tuning (Nguyen et al., JSS 2024) is the recipe for our own model: a
pre-trained code encoder (CodeBERT, UniXcoder or ModernBERT) with a classification head,
fine-tuned on labelled units. Suh et al. (2024) show such models score ~80% within their
training distribution but ~50% on other datasets, which is why ours is trained on the
in-domain benchmark built by benchmark.py (public pre-2022 student-style code + LLM counterparts).

Both return P(AI) for each text: higher = more likely AI-generated.
"""
import numpy as np

from .device import pick_device

DROID_LABELS = {0: "HUMAN_GENERATED", 1: "MACHINE_GENERATED", 2: "MACHINE_REFINED",
                3: "MACHINE_GENERATED_ADVERSARIAL"}


def _torch():
    import torch
    return torch


class DroidDetect:
    """Wrapper for the released DroidDetect checkpoints.

    The checkpoint is a state dict for the TLModel head in the model card: mean-pooled
    encoder states -> Linear(768 or 1024 -> 128) -> ReLU -> Linear(128 -> classes).
    The number of classes is read from the weights, so the binary, ternary and four-class
    releases all load. P(AI) = 1 - P(HUMAN_GENERATED).
    """

    def __init__(self, repo="project-droid/DroidDetect-Base", base=None, device=None, max_tokens=512):
        torch = _torch()
        from huggingface_hub import hf_hub_download
        from transformers import AutoConfig, AutoModel, AutoTokenizer

        base = base or ("answerdotai/ModernBERT-large" if "Large" in repo else "answerdotai/ModernBERT-base")
        self.device = pick_device(torch, device)
        self.tok = AutoTokenizer.from_pretrained(repo)
        state = torch.load(hf_hub_download(repo, "pytorch_model.bin"), map_location="cpu",
                           weights_only=True)
        enc_state = {k[len("text_encoder."):]: v for k, v in state.items() if k.startswith("text_encoder.")}
        # architecture from the base model's config only; the weights are DroidDetect's own
        self.encoder = AutoModel.from_config(AutoConfig.from_pretrained(base))
        missing, unexpected = self.encoder.load_state_dict(enc_state, strict=False)
        if len(missing) > 5:
            raise RuntimeError(f"encoder weights did not load ({len(missing)} missing keys)")
        hidden = state["text_projection.weight"].shape[1]
        proj = state["text_projection.weight"].shape[0]
        self.n_classes = state["classifier.weight"].shape[0]
        self.proj = torch.nn.Linear(hidden, proj)
        self.cls = torch.nn.Linear(proj, self.n_classes)
        self.proj.load_state_dict({"weight": state["text_projection.weight"], "bias": state["text_projection.bias"]})
        self.cls.load_state_dict({"weight": state["classifier.weight"], "bias": state["classifier.bias"]})
        for m in (self.encoder, self.proj, self.cls):
            m.to(self.device).eval()
        self.max_tokens = max_tokens

    def predict_proba(self, texts, batch_size=16):
        torch = _torch()
        out = []
        for i in range(0, len(texts), batch_size):
            enc = self.tok(list(texts[i:i + batch_size]), return_tensors="pt", padding=True,
                           truncation=True, max_length=self.max_tokens).to(self.device)
            with torch.no_grad():
                h = self.encoder(**enc).last_hidden_state
                # the model card mean-pools over all positions (padding included); padding
                # within a batch would change scores, so we pool over real tokens only and
                # recommend batch_size=1 when reproducing published numbers exactly
                mask = enc["attention_mask"].unsqueeze(-1).float()
                pooled = (h * mask).sum(1) / mask.sum(1)
                probs = torch.softmax(self.cls(torch.relu(self.proj(pooled))), -1)
            out.append(probs.cpu().numpy())
        return np.vstack(out)

    def score(self, texts, batch_size=16):
        return 1.0 - self.predict_proba(texts, batch_size)[:, 0]

    def features(self, texts, batch_size=1):
        """P(AI), the log-odds of P(AI), and the mean-pooled encoder state (the DroidDetect inputs of BinoDroid).

        One forward pass gives all three. batch_size=1 keeps the pooling free of padding."""
        torch = _torch()
        p_ai, pooled = [], []
        for i in range(0, len(texts), batch_size):
            enc = self.tok(list(texts[i:i + batch_size]), return_tensors="pt", padding=True,
                           truncation=True, max_length=self.max_tokens).to(self.device)
            with torch.no_grad():
                h = self.encoder(**enc).last_hidden_state
                mask = enc["attention_mask"].unsqueeze(-1).float()
                pool = (h * mask).sum(1) / mask.sum(1)
                probs = torch.softmax(self.cls(torch.relu(self.proj(pool))), -1)
            p_ai.append(1.0 - probs[:, 0].float().cpu().numpy())
            pooled.append(pool.float().cpu().numpy())
        p = np.concatenate(p_ai)
        q = np.clip(p, 1e-6, 1 - 1e-6)
        return p, np.log(q / (1 - q)), np.vstack(pooled)


class FineTunedClassifier:
    """GPTSniffer-style detector: code encoder + classification head, fine-tuned by us.

    base: "microsoft/unixcoder-base" (default), "microsoft/codebert-base" (GPTSniffer) or
    "answerdotai/ModernBERT-base" (DroidDetect's backbone, 8k context)."""

    def __init__(self, base="microsoft/unixcoder-base", device=None, max_tokens=512, model=None,
                 tokenizer=None):
        torch = _torch()
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
        self.device = pick_device(torch, device)
        self.tok = tokenizer or AutoTokenizer.from_pretrained(base)
        self.model = (model or AutoModelForSequenceClassification.from_pretrained(base, num_labels=2)).to(self.device)
        self.max_tokens = max_tokens

    def _batches(self, texts, labels=None, batch_size=16, shuffle=False, seed=0):
        idx = np.arange(len(texts))
        if shuffle:
            np.random.default_rng(seed).shuffle(idx)
        for i in range(0, len(idx), batch_size):
            b = idx[i:i + batch_size]
            enc = self.tok([texts[j] for j in b], return_tensors="pt", padding=True,
                           truncation=True, max_length=self.max_tokens)
            enc = {k: v.to(self.device) for k, v in enc.items()}
            if labels is not None:
                enc["labels"] = _torch().tensor([int(labels[j]) for j in b], device=self.device)
            yield enc

    def fit(self, texts, labels, epochs=3, lr=2e-5, batch_size=16, weight_decay=0.01, seed=0,
            groups=None):
        """Train with AdamW and linear warm-up/decay. `groups` (e.g. the repository or the
        original human unit of each sample) is not used for training but should be used by
        the caller to split train/validation so that a unit and its AI counterpart never
        land on different sides of the split."""
        torch = _torch()
        from transformers import get_linear_schedule_with_warmup
        torch.manual_seed(seed)
        opt = torch.optim.AdamW(self.model.parameters(), lr=lr, weight_decay=weight_decay)
        steps = epochs * int(np.ceil(len(texts) / batch_size))
        sched = get_linear_schedule_with_warmup(opt, int(0.1 * steps), steps)
        self.model.train()
        for ep in range(epochs):
            for enc in self._batches(texts, labels, batch_size, shuffle=True, seed=seed + ep):
                loss = self.model(**enc).loss
                loss.backward()
                torch.nn.utils.clip_grad_norm_(self.model.parameters(), 1.0)
                opt.step()
                sched.step()
                opt.zero_grad()
        self.model.eval()
        return self

    def score(self, texts, batch_size=32):
        torch = _torch()
        out = []
        for enc in self._batches(list(texts), batch_size=batch_size):
            with torch.no_grad():
                out.append(torch.softmax(self.model(**enc).logits, -1)[:, 1].cpu().numpy())
        return np.concatenate(out) if out else np.array([])

    def save(self, path):
        self.model.save_pretrained(path)
        self.tok.save_pretrained(path)
