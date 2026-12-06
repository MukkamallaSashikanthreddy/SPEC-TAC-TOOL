# SPEC-TAC TOOL — Evidence and Research-Positioning Review

**Review date:** 6 December 2026
**Repository:** https://github.com/MukkamallaSashikanthreddy/SPEC-TAC-TOOL
**Purpose:** Consolidate verified implementation and benchmark evidence, correct the interpretation of P-Bench scores, and state the defensible research contribution and limits.

## 1. Project scope and defensible contribution

SPEC-TAC TOOL is an analysis-plan-governed statistical research assistant. Its defensible focus is not inventing statistical tests or claiming to be a universal autonomous statistician. The candidate contribution is a governed research-analysis workflow that connects:

1. AI-assisted interpretation and drafting of a statistical analysis plan;
2. human review and explicit locking of a confirmatory plan;
3. execution through a bounded statistical-method registry;
4. family-level multiple-hypothesis correction;
5. immutable confirmatory plan/run records;
6. separately versioned and labelled exploratory follow-ups; and
7. audit events, provenance hashes and traceable reports.

The claim must remain narrow: these controls make analysis changes and their status more visible and auditable. They do not prove that a study was genuinely preregistered before outcome inspection, prevent every form of p-hacking, establish that the scientific design is valid, or guarantee correct statistical conclusions for unsupported methods.

## 2. Verified implementation and software evidence

### Repository and CI

The live GitHub `main` branch was checked at commit `3a3c61f530b5648178deac955e9117a80d94edf7` (`fix: honor directional alternatives in Spearman tests`). GitHub Actions run 13 for that commit completed with conclusion `success`. This CI result applies to that committed repository state, not to later unpushed local changes.

The owner previously reported a local full-suite result of **73 passing tests** after applying two follow-up-classifier patches. At that point the classifier source and two regression test files were local and uncommitted. The final additional classifier patch supplied with this review has **not** been run against the owner's entire repository suite. In an isolated snapshot of the post-second-patch classifier files, the final patch applied cleanly and its focused regression suite passed **11/11 tests**. A broader, hand-authored **32-prompt classifier matrix passed 32/32** in that isolated snapshot. These are software regression checks, not a representative NLP benchmark.

### Implemented workflow, as documented in the repository

- CSV upload, SHA-256 dataset fingerprinting and metadata-only profiling.
- Pydantic plan and result schemas.
- LangGraph planning workflow with explicit human review.
- LiteLLM adapter; deterministic local mode is available without a provider key.
- SQLite-backed immutable locked plan versions, run records, append-only events and hash-chained ledger.
- Registered statistical tests and Bonferroni, Holm and Benjamini–Hochberg correction.
- FastAPI backend and Streamlit UI.

The repository documents the supported statistical registry and known limitations. Do not imply that unsupported repeated-measures, regression, survival, Bayesian, causal or multilevel procedures are implemented merely because an LLM can discuss them.

## 3. Benchmark evidence

### 3.1 Synthetic Welch + Holm calibration

The dated simulation evidence report consolidates seven archived experiments, each with 5,000 replicate families: **35,000 replicate families total**. Each family contains five hypotheses, with two groups of 80 observations per replicate. The tested pipeline is Welch's two-sample test per outcome followed by Holm correction at alpha 0.05.

| Evidence | Observed result |
|---|---:|
| Empirical FWER point estimates | 0.0384–0.0482 |
| Welch mean-difference CI coverage | approximately 0.950 |
| Power, equal-variance mixed scenarios | approximately 0.729–0.734 |
| Power, unequal-variance scenarios at the same raw mean difference | approximately 0.466 |
| Power, unequal-variance matched-effect scenarios | approximately 0.729–0.730 |
| Replicate-cluster bootstrap | 10,000 draws per scenario; 7/7 reports completed |
| Aggregate audit | stored metrics independently recomputed from the raw replicate records; 7/7 matched within 1e-10 |

**Interpretation:** the evidence is consistent with family-wise error near the nominal 0.05 level for these seven Gaussian data-generating configurations. Some bootstrap intervals extend above 0.05, so the experiments do not prove that true FWER is below 0.05 in every setting. The power decrease under variance imbalance at the same raw difference is largely reversed when the standardized effect is matched; it must not be described as a failure of Welch's test or Holm correction.

**Limits:** these simulations do not validate arbitrary empirical distributions, outliers, missing-data mechanisms, complex dependence, clustered data or the full agent's planning quality.

### 3.2 P-Bench supported-subset execution

The benchmark revision used was `402205db5904b45b3f1f0aca895980f712fd61d3`. The curated subset contains **31 Easy tasks**: 23 Spearman-correlation tasks and 8 two-group t-test tasks. The manifest/data integrity audit matched task ID, question, method family and dataset hashes for all 31 selected tasks.

| Metric | Primary formal-H1 run |
|---|---:|
| Evaluated | 31/31 |
| Raw decision matches | 30/31 = 96.77% |
| Strict matches | 28/31 = 90.32% |
| Mean absolute p-value error | 0.0103031593 |
| Spearman subset | 23/23 raw and strict |
| Welch subset | 7/8 raw; 5/8 strict |

Two Rwanda task descriptions contain directional prose suggesting “less likely”, while their formal H1 statements say the probability “differs”. The **primary score uses two-sided alternatives to follow the formal H1**. The earlier one-sided interpretation is retained as sensitivity analysis: those two cases scored 2/2 raw and 1/2 strict under that alternative. This discrepancy must be disclosed, not silently resolved.

**Official metric interpretation matters.** The Fisher-R1 evaluator defines Raw as conclusion agreement at alpha 0.05. Strict requires Raw agreement and an absolute difference below 0.5 after converting the observed and reference p-values to two-sided normal z-scores; it applies a p-value floor of 2.2e-16 and caps z at 10. The official evaluation script requires exactly three result directories to compute pass@1/pass@3. Therefore SPEC-TAC's 31-task single deterministic run should be reported as **single-run Raw accuracy and single-run Strict accuracy**, not as official three-run pass@1 or pass@3.

The runner's manifest pre-specifies method, columns and alternative. This evaluation measures execution on a mapped subset; it does **not** measure autonomous method selection. The eight Welch cases include binary, count and ordinal outcomes, so reference-procedure parity for those cases remains more limited than the aggregate score alone suggests. The result is not a full 425-task P-Bench score.

### 3.3 Governance baseline evidence

The provenance-preserving governance summary selected 70 primary records across B0–B3. All 70 selected records completed successfully and all 12 structural/state checks passed. B0/B1 flags are model-reported self-assessments; B3 checks are verified against application state, hashes, run records and ledger checks. These evidence types must not be pooled as though they were equally observable.

The repeated targeted phase P6–P9 used three repetitions per scenario. B3 passed the specified P6 reproducibility check 3/3 and the selected plan-preservation, audit/ledger and exploratory-version checks 3/3 in each of P7–P9. This supports implementation-level behaviour under the tested prompts. It is not independent held-out generalization: P6–P9 are repeated targeted scenarios, P0–P4 were preliminary single-repetition pilots, and P5 explicitly prompted B1/B3 to use a tool. P7–P9 recorded exploratory requests and versioning; they did not automatically execute every requested subgroup or alternative-method computation.

### 3.4 Follow-up classifier regression checks

The deterministic follow-up classifier is a rule-based risk classifier, not a general natural-language understanding model. Broad topic words such as “subgroup”, “outlier”, “interaction” or “filter” can create false positives when used in explanatory questions; missing explicit action-target language can create false negatives. The supplied final hardening patch replaces several bare topic triggers with action-plus-target checks and adds direct method-substitution recognition.

In an isolated snapshot matching the current two-patch local classifier state:

- focused classifier regression tests after the final patch: **11 passed**;
- hand-authored intent matrix: **32/32** across exploratory-change, explanation and reproducibility-rerun examples;
- separate 9-case diagnostic: **9/9**.

These tests are small, deliberately constructed regression sets. They are not independent, blind, representative or sufficient evidence of broad prompt generalization. Retain human review and the conservative exploratory default for post-result changes.

## 4. Related work and research positioning

### Fisher-R1 and P-Bench

Miao et al.'s Fisher-R1 work introduces P-Bench with 425 hypothesis-testing tasks across economics, biology and medicine, requiring method selection, p-value computation and conclusion drawing. It directly covers statistical reasoning and execution correctness. SPEC-TAC's P-Bench result is narrower because method and variable mapping are supplied in advance. The defensible distinction is workflow governance around the analysis plan, not benchmark superiority or autonomous test selection.

### StatABench

Zhu et al.'s StatABench contains 404 closed questions across 18 statistical topics and 30 open-ended modeling tasks. It evaluates broader statistical-analysis capability, including methodological decision-making and tool use. SPEC-TAC has not been evaluated on StatABench; do not imply direct comparative performance.

### StatGuard-Agent

The public StatGuard-Agent repository describes an LLM-orchestrated, deterministic statistical engine with reference cross-validation, a 362-case plugin benchmark and a 42-case end-to-end benchmark. Its README contains both 362-case and 356-case descriptions in different sections, so the exact current denominator should be checked before citing it in a formal paper. This is a close architectural comparator for deterministic statistical computation and auditability. SPEC-TAC should not claim those ideas as novel. Its intended differentiator is explicit confirmatory-plan locking, separate exploratory versions, correction-family governance and a plan/run event history.

### Data-agent research and preregistration

The 2025 survey by Sun et al. reviews LLM data agents, planning, reasoning, reflection and workflow design. A 2026 discussion distinguishes exploratory data-analysis workflows from confirmatory hypothesis-testing workflows and notes that confirmatory statistical analysis is less systematically supported and evaluated. This supports the importance of the problem area, but does not establish novelty for SPEC-TAC.

Center for Open Science guidance emphasizes that planned analyses and results should be reported and that selective interpretation of pre-planned tests can undermine the diagnostic value of inference. SPEC-TAC's plan-locking and exploratory labelling are aligned with this principle, but an application-level lock is not the same as public preregistration or proof that outcome data were unseen at lock time.

## 5. Publication-safe claims

The following statements are supported by the current evidence:

- The application implements a bounded, analysis-plan-governed workflow with immutable confirmatory plan versions and separately recorded exploratory versions.
- Across seven specified synthetic configurations (5,000 replicate families each), the Welch-plus-Holm implementation produced empirical FWER estimates from 0.0384 to 0.0482 and Welch mean-difference CI coverage near 0.95.
- A curated 31-task Easy subset execution pilot achieved 30/31 single-run Raw matches and 28/31 single-run Strict matches under the primary formal-H1 scoring policy.
- The selected governance pilot artifacts show successful state-preservation and audit checks under the specified repeated targeted scenarios.

The following statements are **not** supported:

- “SPEC-TAC achieves 96.8% on the full P-Bench benchmark.”
- “SPEC-TAC outperforms Fisher-R1, GPT-5.4 or other agents.”
- “SPEC-TAC autonomously selects the correct statistical method on P-Bench.”
- “SPEC-TAC prevents p-hacking” or “guarantees statistically valid conclusions.”
- “The governance result generalizes to arbitrary prompts.”
- “The work is novel” or “publication-ready” without a more complete comparison and independent evaluation.

## 6. External verification still bound to the owner's machine

This review cannot validate the current Windows working tree, local provider quota, actual browser UI flow or local data paths. After applying the accompanying classifier patch, the project owner must run the full repository test suite and compilation, smoke-test FastAPI `/health` and `/docs`, and complete one Streamlit upload → profile → draft → review/lock → execute → report-download flow. The complete local state must then be committed and pushed. No live provider call is needed for these deterministic checks.

## 7. References

1. Miao, J., Mu, J., Chen, G., & Zou, J. (2026). *Fisher-R1: Training LLM Agents for Reliable Hypothesis Testing*. arXiv:2608.07437. https://arxiv.org/abs/2608.07437
2. P-Bench dataset card. https://huggingface.co/datasets/May2222/P-Bench
3. Fisher-R1 official P-Bench evaluator. https://github.com/jmu27/FisherR1/blob/main/evaluation/evaluate.py
4. Zhu, Y., Ding, Y., Lai, P., Wang, L., Jing, B., & Chen, G. (2026). *StatABench: Dataset and Framework for Evaluating Statistical Analysis Capabilities of LLMs*. arXiv:2606.22977. https://arxiv.org/abs/2606.22977
5. StatGuard-Agent repository. https://github.com/Cheng-Peng0718/StatGuard-Agent
6. Sun, M., Han, R., Jiang, B., Qi, H., Sun, D., Yuan, Y., & Huang, J. (2025). *A Survey on Large Language Model-based Agents for Statistics and Data Science*. The American Statistician. https://doi.org/10.1080/00031305.2025.2561140
7. Liu, C. (2026). *From AI to Statistics: On LLM-Based Agents for Data Science* (discussion/rejoinder context). https://doi.org/10.1080/00031305.2026.2689530
8. Center for Open Science. *Preregistration*. https://www.cos.io/initiatives/prereg

---

**Overall assessment:** the implementation and simulation evidence are substantial for the stated scope. The P-Bench and governance results are useful but limited pilots. The project has a coherent, defensible final-year contribution when framed as analysis-plan governance rather than a universally reliable statistical agent. It is not yet an independently validated or publication-ready research system.
