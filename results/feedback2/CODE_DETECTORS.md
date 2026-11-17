# Open-source detectors built for source code

Question from the meeting: are there other open-source AI-code detectors worth trying? Text detectors (Ghostbuster,
Binoculars) are out of scope. **Nothing below was run.** Every claim was checked against the paper's arXiv page or the
Hugging Face / GitHub page on 17 Nov 2026. Items that could not be confirmed are marked *unverified* or left out.

The starting point was the table in the first-draft `RESEARCH_ANSWERS.md` (section 5). Corrections to that table are
listed at the bottom.

## Summary table

| Detector | Type | Trained / evaluated on | Weights / code public | Hardware (MacBook) | Verdict |
|---|---|---|---|---|---|
| **DroidDetect-Large** (the one we use: `-Large-Binary`) | supervised, ModernBERT-large, 396M params | Trained on DroidCollection (1M+ samples, 43 generators, 6 languages incl. Python). Evaluated in-domain and out-of-domain in the same paper | Yes: HF `project-droid`, Apache-2.0 | Already runs on Apple MPS in this repo | Keep as the main signal |
| **DroidDetect-Base** (`-Base`, `-Base-Binary`, `-Base-Ternary`) | supervised, ModernBERT-base, 149M params | Same | Yes, same org | Lighter than Large | Not needed: Large is already feasible. Useful only as a cheap robustness check |
| **DroidDetect-Large-Ternary** | supervised, 3 labels: HUMAN / MACHINE_GENERATED / MACHINE_REFINED | Same data | Yes (`project-droid/DroidDetect-Large-Ternary`, Apache-2.0) | Same as the model in use | **Try next.** Same model size and loader. "Refined" is close to how students use AI |
| **Fast-DetectGPT** | zero-shot (conditional probability curvature) | Designed and tested on English text (ICLR 2024). On code, tested by the Droid paper as a baseline | Yes: GitHub `baoguangsheng/fast-detect-gpt`, MIT | Authors ran on an A100 80G with gpt-neo-2.7B. A ~1-2B code model should fit a MacBook, but that is our inference, not a tested claim | **Try next as the zero-shot comparison.** Best zero-shot baseline in the Droid paper (see below) |
| **DetectCodeGPT** | zero-shot, perturbs whitespace/newlines (no second LLM needed) | Code, CodeSearchNet and The Vault; ICSE 2025 | Yes: GitHub `YerbaPage/DetectCodeGPT`, MIT; default model CodeLlama-7B | 7B model plus many perturbed copies per file: heavy for a MacBook | Maybe later; costly |
| **ATC** (Approximated Task Conditioning) | zero-shot | Python, C++, Java; ECML-PKDD 2025 | Yes: GitHub `maorash/ATC`, MIT; model chosen by a flag | Needs generation (task guess) plus entropy per file; GPU need not stated | Interesting (the repo has a comment-removal option) but a heavier pipeline; not first choice |
| **Code-rewriting detector** (Ye et al.) | zero-shot + trained similarity model | APPS, MBPP; AAAI 2025 | No official repo found on the arXiv page: *unverified* | One LLM rewrite per file | Skip: no confirmed code, expensive |
| **GPTSniffer** | supervised, CodeBERT | ChatGPT-written code, tested in the same group's papers | Code and datasets on GitHub `MDEGroup/GPTSniffer`; trained weights not seen in the repo | Small model | Old; the authors report it fails when train and test data come from independent sources. Skip |
| **CodeGPTSensor** | supervised, UniXcoder + contrastive learning | HMCorp: ~550K human/ChatGPT pairs, Python and Java, human code from CodeSearchNet, ChatGPT = gpt-3.5-turbo (Apr 2023). TOSEM | Replication repo listed in the paper: `doriscullen/CodeGPTSensor` (contents not inspected); weights *unverified* | Small model | Trained only on single functions written by GPT-3.5 from a docstring, so it is far from student repos. Skip |
| **CoDet-M4** | supervised, fine-tuned UniXcoder (best) | ~500K samples (499,467), Python/Java/C++; out-of-domain C#, JS, Go, PHP; 5 generators | Paper says data, code and pre-trained models are at HF `datasets/DaniilOr/CoDET-M4` (the page loads; whether it also hosts model weights was not checked) | Small model | Superseded by DroidDetect. Its own result is a warning: F1 fell to about 55 on unseen domains |

## What was verified, per source

- **Droid** (Orel, Paul, Gurevych, Nakov, arXiv 2507.10583; arXiv lists no venue, submitted 11 Jul 2025, v3 6 Aug 2025):
  DroidCollection has 1M+ samples, 43 coding models, three domains. DroidDetect sizes: Base 149M, Large 396M parameters,
  both ModernBERT. Reported in 2-class and 3-class settings; Large reached an average of 97.00 (2-class) and 88.78
  (3-class). Fast-DetectGPT was "the strongest zero-shot baseline" (average weighted F1 67.85 / 77.85 in two tables),
  still far below DroidDetect. GPTZero also scored far below DroidDetect. **Binoculars does not appear anywhere in the paper**
  (full PDF text searched on 17 Nov 2026).
  The paper's text lists six languages (C/C++, C#, Go, Java, JavaScript, Python) while its abstract says seven.
- **Hugging Face `project-droid`**: six models (DroidDetect-Base / -Base-Binary / -Base-Ternary and the same three for
  Large), updated Jun-Aug 2025. Model cards for `-Large-Binary` and `-Large-Ternary`: base `answerdotai/ModernBERT-large`,
  Apache-2.0, trained on the filtered DroidCollection train split, loss = cross-entropy + 0.1 x batch-hard triplet loss.
  Labels: 0 human, 1 machine-generated, 2 machine-refined (ternary only). No evaluation numbers on the cards.
  The cards say the model needs a custom `TLModel` class (no ready-made pipeline). This repo already has a wrapper for the
  binary model in `scripts/ai_detect/supervised.py`; the ternary one would need a small extra head (3 outputs), which
  must be checked before relying on it.
- **Fast-DetectGPT** (Bao et al., ICLR 2024, arXiv 2310.05130): zero-shot, ~340x faster than DetectGPT, MIT code. It is a
  text method; its use on code comes from the Droid paper's baseline.
- **DetectCodeGPT** (Shi, Zhang, Wan, Gu, ICSE 2025, arXiv 2401.06461): perturbs code by inserting spaces and newlines.
  Repo default model `codellama/CodeLlama-7b-hf`.
- **ATC** (Ashkenazi et al., ECML-PKDD 2025, arXiv 2506.06069): claims state of the art on benchmarks and generalisation
  to Python, C++ and Java. Numbers not checked beyond the abstract.
- **Suh et al.** (arXiv 2411.04299; venue not confirmed from the arXiv page): existing AI-code detectors "perform poorly and lack sufficient
  generalizability"; their best model reached F1 82.55 and beat GPTSniffer. Dataset and languages not stated on the
  arXiv page.
- **CoDet-M4** (Orel, Azizov, Nakov, arXiv 2503.13733, Findings of ACL 2025 per the earlier draft; the arXiv page
  itself lists no venue): see table.

## Recommendation

1. **DroidDetect-Large-Ternary.** Same architecture, same Hugging Face org, and the extra "refined" class matches how
   students use AI help. Cost: a small change to our wrapper. Caveat: its training labels come from the same collection, so
   it shares the Binary model's domain-shift risk on student code.
2. **Fast-DetectGPT with a code language model**, as the only zero-shot comparison. It needs no training data, it was the
   strongest zero-shot method in the Droid evaluation, and it is a different kind of signal from DroidDetect, so
   agreement or disagreement is informative. Caveat: even there it scored far below DroidDetect, and the meeting already
   saw that a text-derived zero-shot method (Binoculars) was not suited to code. Treat it as a cross-check, not a replacement.

Not recommended now: GPTSniffer and CodeGPTSensor (narrow ChatGPT-only training data), CoDet-M4 (superseded), the
rewriting detector (no confirmed code), DetectCodeGPT and ATC (heavy; revisit if the first two are inconclusive).

## Corrections to the first-draft table

- "Fast-DetectGPT was the best zero-shot method on code in the Droid paper": confirmed, but as a *baseline* in a
  comparison; the paper still ranks it well below DroidDetect.
- CodeGPTSensor: "about 1.1M samples" was wrong. HMCorp is about 550K *pairs* (288K Python + 222K Java), i.e. about 1.1M
  snippets if each side of the pair is counted. The description was ambiguous, not false.
- CoDet-M4: "about 500K samples, many languages" is right (499,467; 3 main languages plus 4 out-of-domain).
- "Same group as Droid" (CoDet-M4): Orel and Nakov are authors on both papers.
- "ATC ... ignoring comments": the repo has a comment-removal *option*, so comments are not ignored by design.
- "ICSE 2025 ... best model on code embeddings, 82.6 F1": the arXiv abstract says F1 82.55 for the best approach; the
  abstract lists fine-tuned LLMs, static-metric classifiers and AST embeddings as candidates, so "code embeddings" is
  not confirmed.
- DroidCollection classes: the earlier text says four classes including adversarial; the model cards define three
  labels (human / machine-generated / machine-refined); adversarial samples are a *kind of sample* (Table 5 in the paper).
