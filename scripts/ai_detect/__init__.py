"""Estimating how much of a repository is AI-generated code.

Modules
  units        split a snapshot into function / window units
  provenance   commit-level AI traces (co-author trailers, agent accounts...) -> lines
  features     stylometric features
  zero_shot    LM-based detectors: log-likelihood, log-rank, entropy, Fast-DetectGPT,
               Binoculars, DetectCodeGPT
  supervised   DroidDetect (adopted, pre-trained) and a GPTSniffer-style fine-tuned model
  stylometric  gradient-boosted trees on the features
  ensemble     calibration + stacking + threshold at a target false-positive rate
  evaluate     AUROC, TPR@FPR, F1 with bootstrap CIs; agreement between detectors
  prevalence   Rogan-Gladen corrected AI share per repository / year
  benchmark    in-domain benchmark: pre-Copilot public student-style code + LLM counterparts

Run everything through scripts/10_ai_detect.py; the method is in docs/ai_detection.md.
"""
