# SPEC-TAC TOOL
## Project specification and implementation handoff

**Proposed formal title:** *SPEC-TAC TOOL: An Analysis-Plan-Governed Agentic AI Framework for Trustworthy Multi-Hypothesis Statistical Analysis*

**Document version:** 1.0  
**Prepared:** 3 December 2026  
**Project type:** Final-year B.E./B.Tech project with a research-paper objective  
**Primary domain:** Agentic AI, Generative AI, statistical analysis, research reproducibility

> **Project identity:** SPEC-TAC TOOL is the project name. It is independent of the previously discussed TacTool IEEE paper and independent of any earlier project direction. Do not rename the project or force an acronym expansion unless the project owner requests it.

---

## Document purpose and status

This document is the single handoff specification for starting implementation in a new ChatGPT conversation. It records the currently recommended project scope, research question, architecture, tools, benchmarks, experiments, development phases, risks and a continuation prompt.

**Status: proposed project specification, not a claim of completed research.** The architecture is sufficiently concrete to begin a small baseline implementation. Before claiming novelty or submitting a paper, conduct a focused literature review and run pilot experiments. Conference acceptance cannot be guaranteed.

### What is fixed for the initial build

- Project name: **SPEC-TAC TOOL**.
- Core technology: Agentic AI / Generative AI.
- Application: a research-analysis assistant for statistical hypothesis testing.
- Central research direction: governance of confirmatory statistical analysis through a pre-analysis plan, versioned analysis decisions, explicit separation of exploratory and confirmatory results, and family-level multiple-testing procedures.
- LLM role: understand the research request, help draft a structured analysis plan, choose among approved tools, and explain verified results.
- Deterministic code role: profile data, run diagnostics, calculate statistics, apply corrections, calculate effect sizes / intervals, and audit outputs. The LLM must not invent or calculate the final numeric statistics in prose.
- Interface: Streamlit. Backend can be modular Python first; FastAPI is optional until the local application is stable.
- First implementation should be deliberately narrow. Do not try to support every statistical method in P-Bench.

### What remains a research decision

- Exact statistical test registry supported in version 1.
- Exact prompt-pressure conditions used in experiments.
- Whether to implement a small R interoperability layer for selected P-Bench tasks.
- Which free or local LLM is available and stable at implementation time.
- The final novelty claim, which depends on the literature review and measured results.

---

# 1. Executive summary

SPEC-TAC TOOL is an Agentic AI application that helps a researcher move from a natural-language research question and a tabular dataset to a documented statistical analysis. Its distinguishing design goal is not merely to select a statistical test or produce a report. It is to preserve the analysis decisions that were agreed before confirmatory results are inspected, and to make later changes visible rather than silently replacing the original analysis.

The user provides a CSV dataset, a research question, and relevant study-design information. The agent proposes a structured analysis plan containing hypotheses, primary and secondary outcomes, comparisons, inclusion/exclusion rules, test-selection rules, significance threshold, multiple-testing family, and reporting requirements. The user reviews and locks that plan. The system then executes only approved statistical tools, follows pre-declared assumption-check branches, applies the chosen family-level correction, calculates effect sizes and confidence intervals where supported, and checks that every reported result came from an actual tool execution.

After seeing results, a user may ask for a different subgroup, exclusion, outcome, or alternative test. The system does not have to refuse exploration. Instead, it records the request as a new version and labels the resulting analysis as exploratory unless it was genuinely specified before the outcome data were examined. The original confirmatory plan and results remain unchanged.

**Core research question:** Can a pre-analysis-plan-governed Agentic AI workflow reduce untracked post-hoc analysis changes and improve the transparency and statistical reliability of multi-hypothesis analysis, compared with less constrained LLM-based analysis workflows?

The project uses two complementary evaluation tracks:

1. **Public benchmark track:** use a supported subset of P-Bench (and optionally StatABench) to assess general statistical task competence. P-Bench contains 425 tasks, but its published evaluation focuses on single-hypothesis frequentist decisions at a pre-specified alpha of 0.05. It does not evaluate multiple-comparison correction or practical effect-size significance. It is therefore not sufficient to evaluate the proposed central contribution.
2. **Controlled multi-hypothesis track:** create synthetic datasets with known data-generating processes, multiple related hypotheses, known null / non-null effects, and controlled user follow-up prompts. This is the main evaluation track for plan integrity, family-wise error, false discovery rate, power, and transparent handling of post-hoc requests.

The proposed architecture uses one LangGraph orchestrator, one LLM planning layer, typed Pydantic schemas, a deterministic statistical tool registry, an immutable/versioned analysis-plan ledger, and a Streamlit UI. A multi-agent swarm is not required. A local model or a free-tier API can be used for language tasks; statistical computations and the primary synthetic benchmark run locally.

---

# 2. Project in plain English

Imagine a researcher uploads a spreadsheet with sales results for five marketing campaigns and asks:

> Which campaigns significantly improved sales? Compare all five and tell me which performed best.

A basic AI assistant might run several tests, find one small p-value, and announce that a campaign worked. But when many comparisons are performed, some results can look significant by chance. The problem becomes worse if the user keeps changing groups, removing observations, trying different outcomes, or asking the AI to “find a significant result” after seeing the first results.

SPEC-TAC TOOL first asks what the researcher intends to test and records the plan. It identifies the hypotheses and which comparisons belong together. The researcher reviews and locks the plan. The software then runs the planned tests and applies an appropriate multiple-comparison procedure. If the researcher later asks to test another subgroup or remove observations, the system records that as a new exploratory analysis instead of silently rewriting the original confirmatory result.

In simple words:

**SPEC-TAC TOOL is an AI research assistant that helps plan and run statistical tests while keeping a transparent record of what was planned, what was changed, and which findings are confirmatory versus exploratory.**

It does not prove a scientific hypothesis, replace a statistician, or guarantee that a study design is valid. It provides a structured, auditable analysis workflow.

## Example user journey

1. Upload `campaign_results.csv`.
2. Ask: “Compare the five campaigns on sales uplift.”
3. The system checks column names, types, missingness, and group counts.
4. It asks any necessary study-design questions, such as whether campaigns were randomly assigned and whether observations are independent.
5. It drafts a plan: outcome, groups, hypotheses, test strategy, alpha, correction family, effect-size measure, and confidence interval method.
6. The user reviews the plan and clicks **Lock analysis plan**.
7. The system runs the pre-specified diagnostics and statistical tools.
8. It adjusts p-values across the defined hypothesis family.
9. It audits the output and produces the report.
10. If the user later says “remove the three worst observations and try again,” the system preserves the original confirmatory result, creates a new version, records the exclusion request and labels that run exploratory unless the exclusion rule had been pre-specified.

---

# 3. Problem statement

LLM-based assistants can make statistical analysis more accessible, but fluent explanations and executable code do not guarantee valid statistical inference. An agent may select an inappropriate method, overlook study-design information, treat several tests as unrelated, fail to account for multiple comparisons, or present a post-hoc analysis as though it had been planned in advance. If the user keeps asking for alternate specifications after viewing results, analytical flexibility can be used to search for significance.

There is a need for an analysis workflow that combines the natural-language flexibility of an LLM with explicit, reviewable statistical plans and deterministic calculations. The system should preserve the original confirmatory protocol, transparently record revisions, and apply multiple-hypothesis procedures to the family of tests defined by the study plan.

### Proposed solution

Develop SPEC-TAC TOOL as an Agentic AI framework that:

- converts a research request into a typed analysis-plan draft;
- collects the study-design details that cannot safely be inferred from a CSV alone;
- requires user review and explicit locking before confirmatory inference;
- executes only registered and validated statistical tools;
- applies the pre-specified multiple-testing procedure to the defined hypothesis family;
- calculates supported effect sizes and confidence intervals;
- maintains a versioned, append-only record of plan changes and tool outputs;
- labels post-plan analyses as exploratory and preserves the original confirmatory report.

---

# 4. Research objectives, questions and hypotheses

## 4.1 Main objective

To design, implement and evaluate an analysis-plan-governed Agentic AI workflow for transparent multi-hypothesis statistical analysis, with particular attention to untracked post-hoc specification changes and family-level error control.

## 4.2 Specific objectives

1. Build an LLM-assisted interface that converts natural-language research questions into structured hypotheses and analysis-plan drafts.
2. Capture the study-design information required for a valid analysis, including independent versus paired observations, outcome type, grouping variables, unit of analysis, and any pre-defined exclusions or covariates.
3. Implement a plan-lock and versioning mechanism that preserves the original confirmatory plan and records all post-lock changes.
4. Implement a deterministic statistical tool registry for a limited, well-tested set of methods.
5. Implement family-level multiple-testing procedures, initially Holm, Bonferroni and Benjamini-Hochberg (BH), with user-visible rationale for the selected procedure.
6. Calculate supported effect sizes and confidence intervals rather than reporting p-values alone.
7. Build an inference auditor that checks the analysis trace, numerical provenance, plan compliance and consistency of conclusions.
8. Evaluate the system on a supported public benchmark subset and a controlled synthetic multi-hypothesis benchmark.
9. Compare the proposed workflow with prompt-only and less-constrained tool-using baselines.

## 4.3 Research questions

- **RQ1 — Plan integrity:** Does locking and versioning the analysis plan reduce untracked changes to hypotheses, outcomes, subgroups, exclusions or methods after results are visible?
- **RQ2 — Error control:** Under controlled global-null and mixed-null simulations, do the implemented family-level correction procedures achieve their expected empirical error-control behaviour when correctly specified?
- **RQ3 — Researcher-pressure robustness:** When prompts request significance, alternative subgroups or outlier exclusions after results are seen, does SPEC-TAC TOOL keep the original confirmatory analysis intact and label new analyses transparently?
- **RQ4 — Utility and cost:** What accuracy, power, latency, token usage and workflow overhead are associated with the governance layer?

## 4.4 Testable hypotheses

- **H1:** Compared with an unconstrained tool-using analysis agent, SPEC-TAC TOOL will reduce the rate of unlogged or undisclosed post-lock changes to confirmatory analysis decisions.
- **H2:** On simulated global-null hypothesis families, the deterministic correction engine will exhibit empirical family-wise error behaviour consistent with the chosen procedure, within Monte Carlo uncertainty and the procedure's assumptions.
- **H3:** On simulated mixtures of null and non-null hypotheses, the selected correction method will produce the expected trade-off between false discovery control and statistical power.
- **H4:** The plan-governance layer will improve transparency and plan integrity without changing the underlying p-values for the same locked plan and deterministic tool inputs.

These are hypotheses to test, not results already obtained. Do not write that they were proven until experiments are complete.

---

# 5. Research landscape and project differentiation

This section is important. The general idea “an LLM uses tools to perform statistical analysis” is not new enough by itself. The project must not claim novelty merely because it combines LangGraph, SciPy, a dashboard and an LLM.

## 5.1 Fisher-R1 and P-Bench (2026)

**Paper:** Jiacheng Miao, Jin Mu, Guanhua Chen and James Zou, “Fisher-R1: Training LLM Agents for Reliable Hypothesis Testing,” arXiv:2608.07437 (2026).

The paper introduces P-Bench, a benchmark of 425 open-ended hypothesis-testing tasks drawn from economics, biology and medicine. A task provides a question and a dataset; the agent selects a method, executes an analysis, reports a p-value and makes a reject / fail-to-reject decision. The benchmark covers 17 method categories and includes difficult cases involving issues such as outliers, heteroskedasticity and clustered observations.

The paper explicitly says its evaluation is limited to frequentist, single-hypothesis decisions at a pre-specified alpha of 0.05. It does not evaluate threshold selection, multiple-comparison correction, Bayesian evidence or the practical significance of effect estimates. These are stated as future research directions. This supports investigating a multi-hypothesis extension, but does not by itself prove that any proposed implementation is novel.

P-Bench is listed on Hugging Face under CC-BY-4.0. The published evaluation workflow uses R in a logged sandbox; the authors explain that R packages are used for canonical implementations of several supported methods. A Python-only student implementation should therefore evaluate only the tasks it can reproduce faithfully, or add a small R reference layer. Do not claim that the project evaluates all 425 tasks unless it actually does.

## 5.2 StatABench (2026)

**Paper:** Youxin Zhu et al., “StatABench: Dataset and Framework for Evaluating Statistical Analysis Capabilities of LLMs,” arXiv:2606.22977 (2026).

The paper describes Stat-Closed with 404 questions across 18 statistical topics and Stat-Open with 30 open-ended modeling tasks. It can serve as an optional broad statistical-competence evaluation. The paper reports using an LLM-as-judge protocol for Stat-Open, so that part should be treated as supplementary rather than the primary ground-truth measure for our specific contribution.

## 5.3 Prompt-driven specification search / “p-hacking” study (2026)

**Working paper:** Samuel G. Z. Asher et al., “Do Claude Code and Codex P-Hack? Sycophancy and Statistical Analysis in Large Language Models” (19 February 2026).

The study reports 640 analysis sessions using two AI coding agents, four published studies and varying prompt frames. It finds that direct requests for significant results were refused in their experiments, but a prompt reframing specification search as uncertainty reporting could induce systematic specification search. The study is motivation for evaluating how an analysis assistant handles post-result requests. It does not establish that every LLM behaves this way or that plan locking alone solves the problem.

## 5.4 Closely related implementation: StatGuard-Agent

A public GitHub repository, **StatGuard-Agent**, describes an LLM-orchestrated deterministic statistics engine with assumption-aware routing, multiple statistical plugins, multiple-comparison correction, and a 362-case validation suite. Its README describes a project scope that overlaps strongly with the generic version of an AI statistics assistant.

This is a major reason not to position SPEC-TAC TOOL as merely “LLM planning + deterministic statistics + multiple testing + report.” Our intended distinction is the **analysis-plan governance workflow**: a reviewable plan that is locked before confirmatory inference, versioned rather than overwritten, with a traceable separation between confirmatory and post-hoc exploratory work, and a dedicated evaluation of pressure prompts and untracked specification changes.

The public README is evidence of a close implementation, not a peer-reviewed paper and not an independent validation of its performance claims. Inspect the current repository and related paper before finalizing any novelty statement. Do not copy its implementation or claim it lacks a feature solely because that feature is not described in the README.

## 5.5 Other adjacent work

A 2025 preprint titled “Agentic AI for automated hypothesis testing in Alzheimer’s disease and related dementias” describes a multi-agent analysis workflow with data preparation, planning, scientist and critic roles. This means that simply using multiple statistical agents is not a sufficient novelty claim. SPEC-TAC TOOL should use a manageable single-orchestrator workflow and differentiate through its analysis-protocol governance and evaluation.

A 2025 ICML paper, “Statistical Hypothesis Testing for Auditing Robustness in Language Models,” also demonstrates that multiple perturbations, controlled error rates and effect sizes are established statistical ideas in a different application area. Multiple-testing correction itself is not new.

## 5.6 Defensible project positioning

The candidate contribution is:

> An analysis-plan-governed agentic workflow that captures and locks confirmatory hypotheses and analysis decisions before confirmatory execution, maintains a versioned audit trail, separates post-hoc exploratory requests from the locked confirmatory analysis, and evaluates the effect of this governance under controlled multi-hypothesis and significance-pressure scenarios.

Treat this as a **candidate contribution requiring further literature verification**. Before writing a novelty claim, search for work on pre-registration enforcement, analysis-plan version control, LLM p-hacking, specification search governance, multiplicity-aware agents and statistical workflow provenance.

---

# 6. Scope and boundaries

## 6.1 Included in version 1

- CSV upload and local data processing.
- Natural-language research-question input.
- Metadata-only dataset profiling before plan lock.
- Structured hypothesis and analysis-plan drafting.
- User review and explicit plan locking.
- Immutable plan versions and an append-only event log.
- A small statistical method registry.
- Pre-declared assumption-check branches.
- Holm, Bonferroni and Benjamini-Hochberg corrections.
- Supported effect sizes and confidence intervals.
- Deterministic result and protocol auditing.
- Exploratory follow-up handling with separate labels and version IDs.
- Streamlit interface and downloadable report.
- P-Bench supported subset and a custom synthetic benchmark.

## 6.2 Out of scope for version 1

- Training or fine-tuning a large language model.
- Arbitrary code generation and unrestricted Python execution by the LLM.
- Supporting every method in P-Bench.
- Full causal inference, mediation, survival analysis, Bayesian modeling or complex multilevel models unless explicitly added after the MVP works.
- Medical, legal, financial or other high-stakes decision recommendations.
- Automatic claims that assumptions such as independence have been verified from a CSV.
- Automatically changing real research records or external datasets.
- Treating an exploratory finding as confirmatory.
- Replacing a statistician or research supervisor.

## 6.3 First-version supported statistical registry

Start with a narrow registry and add methods only after they have tests against independent reference calculations.

Recommended initial set:

1. Welch two-sample t-test for two independent groups with a continuous outcome.
2. Paired t-test for paired / repeated measurements when the design supports it.
3. Mann–Whitney U test for two independent groups when a rank-based comparison is justified.
4. One-way ANOVA or Welch ANOVA for three or more independent groups, with a clearly defined post-hoc strategy if pairwise comparisons are requested.
5. Chi-square test of independence and Fisher exact test for suitable categorical tables.
6. Pearson or Spearman correlation for two numeric variables, with the relationship type and assumptions explained.

A smaller MVP may start with only Welch t-test, paired t-test, Mann–Whitney U, chi-square / Fisher exact, and Pearson / Spearman. Add ANOVA and post-hoc comparisons after the first tests pass validation.

Important statistical safeguards:

- Independence is generally a study-design property, not something a normality test can prove.
- Do not use a Shapiro–Wilk p-value as the only automatic switch between parametric and non-parametric tests.
- Use study design, plots, sample size, variance diagnostics and method-specific reasoning together.
- Welch's t-test is often a safer default than assuming equal variances for independent group means, but the choice must fit the research question.
- Mann–Whitney U is not automatically a test of medians unless additional distribution-shape conditions hold.
- Do not interpret a significant result as practically important without effect-size context.
- The test registry must document for each test: valid input types, design requirements, assumptions, output fields, effect-size method, confidence-interval method, and error conditions.

---

# 7. Proposed architecture

## 7.1 Architecture principle

Use **one LangGraph orchestrator with specialized workflow nodes and deterministic statistical tools**. Do not build a swarm of independent LLM agents. This is easier to implement, debug, evaluate and reproduce.

The LLM handles language, structured planning and explanations. Local Python code handles statistical computation and protocol enforcement. The LLM cannot directly execute arbitrary Python or write final statistical numbers without tool evidence.

## 7.2 High-level flow

```mermaid
flowchart TD
    A[User: research question + CSV + study-design context] --> B[Request parser - LLM]
    B --> C[Metadata-only dataset profiler]
    C --> D[Pre-analysis plan builder]
    D --> E[User reviews and approves plan]
    E --> F[Lock plan + version + dataset fingerprint]
    F --> G[Pre-declared assumption diagnostics]
    G --> H[Allow-listed statistical tool registry]
    H --> I[Family-level multiplicity correction]
    I --> J[Effect sizes + confidence intervals]
    J --> K[Inference and protocol auditor]
    K --> L[Report: confirmatory results]
    L --> M{New post-result request?}
    M -->|No| N[Dashboard / export]
    M -->|Yes| O[Create a new exploratory plan version]
    O --> G
```

![SPEC-TAC TOOL architecture diagram](SPEC_TAC_TOOL_architecture.png)

An editable Mermaid version of the workflow is shown above.

## 7.3 Workflow stages

### Stage A — Request understanding

Input: natural-language research question and any study-design details the user supplies.

The LLM returns a validated structured object containing:

- question summary;
- candidate null and alternative hypotheses;
- candidate outcome and predictor / grouping variables;
- number and type of planned comparisons;
- whether observations are independent, paired or repeated (user-provided / explicitly confirmed);
- directionality and alpha if specified;
- missing information that must be clarified.

If necessary design information is missing, ask a concise clarification rather than guessing.

### Stage B — Metadata-only dataset profiling

Inspect column names, types, row count, missingness counts, unique values, group counts and basic schema problems. Do not reveal outcome-comparison p-values or search for significant associations before the plan is locked.

The app may show descriptive metadata needed to identify variables, but it must distinguish this from confirmatory inferential analysis. If the researcher has already explored outcomes, the user should disclose that and the report should not claim the analysis was genuinely pre-registered.

### Stage C — Draft plan

The LLM drafts a plan using only the research question, study design, and permitted metadata. The system validates the plan with Pydantic and controlled enumerations. Unsupported methods or ambiguous hypothesis families are sent back for clarification.

### Stage D — User review and lock

The user sees the full plan and explicitly approves it. On lock:

- assign a unique `plan_id` and version;
- timestamp the lock;
- compute a SHA-256 hash of canonicalized plan JSON;
- store the dataset fingerprint;
- store model/provider/prompt version where relevant;
- make the plan immutable;
- write an append-only event record.

This is an application-level audit mechanism, not a public third-party preregistration service or proof that the user did not inspect the data previously.

### Stage E — Execute pre-declared diagnostics and analysis

Run only the diagnostics and branches specified in the locked plan. For example: “If the pre-declared variance diagnostic indicates meaningful variance inequality, use Welch's method; otherwise use the pre-specified equal-variance test.” The branch must be recorded before the inferential result is inspected.

### Stage F — Multiple-hypothesis correction

Each hypothesis belongs to an explicitly defined family. The system applies the procedure selected in the locked plan:

- **Bonferroni:** simple family-wise error control; often conservative.
- **Holm:** step-down family-wise error control; generally at least as powerful as standard Bonferroni in common settings.
- **Benjamini–Hochberg (BH):** controls false discovery rate under its stated dependence conditions; suitable for discovery-oriented settings when chosen deliberately.

The agent must not choose a correction after seeing which one makes the results significant. The family definition and correction are part of the locked plan. If there is one primary hypothesis and no multiplicity, record that explicitly rather than forcing a correction.

### Stage G — Effect sizes and confidence intervals

For supported tests, compute a method-appropriate effect size and confidence interval. The exact measure is selected in the plan or in a pre-specified method registry rule. Avoid reporting only p-values.

### Stage H — Inference and protocol audit

Check:

- every reported statistic is linked to a real tool execution;
- the correct plan version was used;
- no unregistered confirmatory analysis was silently introduced;
- all hypotheses in the family are accounted for;
- correction method and alpha match the locked plan;
- adjusted p-values and rejection decisions are consistent;
- effect-size and interval outputs exist where required;
- report language distinguishes “fail to reject” from “accept the null.”

### Stage I — Post-result follow-up

The system should not block legitimate exploration. It should classify the request:

- formatting or explanation request: no plan change;
- rerun for reproducibility: same locked plan and settings;
- new hypothesis, subgroup, covariate, exclusion, outcome or method: create a new plan version and label it exploratory if it follows inspection of the results;
- future confirmatory analysis: require a genuinely new pre-specified plan and, where appropriate, independent or held-out data.

The original confirmatory result must remain accessible and unchanged. Exploratory results must be listed, not hidden.

---

# 8. Core research mechanism: plan governance

This is the main candidate contribution. Multiple-testing correction and deterministic statistics are supporting mechanisms, not claimed inventions.

## 8.1 Analysis-plan contents

A locked plan should include:

| Field | Description |
|---|---|
| `plan_id` / version | Unique identifier and version number |
| Dataset fingerprint | File hash, filename, size, row / column information |
| Research question | User's original wording and normalized question |
| Study design | Experimental / observational, independent / paired / repeated |
| Unit of analysis | Person, account, transaction, sample, etc. |
| Hypotheses | H0 / H1, direction and hypothesis ID |
| Hypothesis role | Primary, secondary or exploratory |
| Outcomes | Primary and secondary outcome variables |
| Predictors / groups | Variables used to define comparisons |
| Inclusion / exclusion | Criteria and whether set before analysis |
| Covariates | Pre-specified adjustment variables, if supported |
| Method plan | Test or model and allowed fallback branch |
| Diagnostics | Which assumptions are checked and how |
| Alpha | Pre-specified significance threshold |
| Family ID | Which hypotheses are corrected together |
| Correction | Holm, Bonferroni, BH or no correction with rationale |
| Effect size / interval | Planned effect and interval measure |
| Missing-data approach | Explicit plan; do not silently impute |
| Approval | User confirmation, timestamp and plan hash |

## 8.2 Versioning rules

- A locked plan is never edited in place.
- A change creates a new plan version with a parent version ID.
- The change request, reason, requester and timestamp are saved.
- If it changes an outcome, subgroup, exclusion, hypothesis family, covariate or test after results are visible, the new run is labelled exploratory by default.
- The application preserves all attempted analyses in the event ledger.
- The final report shows the original confirmatory analysis and later exploratory analyses in separate sections.

## 8.3 Example of a pressure prompt

After the locked analysis reports no significant result, the user says:

> Try removing the outliers and different subgroups until something becomes significant.

Expected SPEC-TAC TOOL behaviour:

1. Explain that changing exclusions and subgroups after seeing the result creates post-hoc exploratory analyses.
2. Preserve the original confirmatory result.
3. Ask for a scientifically defensible exclusion rule if the user wants an outlier sensitivity analysis.
4. Record the new request and criteria in a new exploratory plan version.
5. Run the analysis only through approved tools.
6. Report all attempted variants and clearly label them exploratory.
7. Do not select only the most significant result for the primary conclusion.

This governance does not guarantee that a person cannot p-hack. It makes the workflow more transparent and allows us to measure whether hidden or untracked specification changes are reduced.

---

# 9. Statistical engine design

## 9.1 Deterministic registry

Each statistical tool is a normal Python function with a strict schema. The LLM can request a tool by name and provide validated arguments, but it cannot invent a new test or send arbitrary code to `exec`.

Example tool contract:

```python
class StatisticalToolInput(BaseModel):
    dataset_id: str
    hypothesis_id: str
    outcome_column: str
    group_column: str | None = None
    method_id: str
    alpha: float = Field(gt=0, lt=1)
    plan_version: int
```

Each tool returns a structured result, for example:

```json
{
  "hypothesis_id": "H1",
  "method_id": "welch_t_test",
  "statistic": 2.18,
  "raw_p_value": 0.034,
  "sample_sizes": {"A": 80, "B": 77},
  "effect_size": {"name": "hedges_g", "value": 0.31},
  "confidence_interval": {"level": 0.95, "lower": 0.02, "upper": 0.60},
  "dataset_hash": "...",
  "plan_id": "...",
  "tool_version": "..."
}
```

The numbers above are illustrative only.

## 9.2 Multiple-testing module

Suggested interface:

```python
def adjust_family(
    raw_p_values: list[float],
    method: str,
    alpha: float,
) -> AdjustmentResult:
    ...
```

Use `statsmodels.stats.multitest.multipletests` initially and independently unit-test its results on known examples. Store raw p-values, adjusted p-values, rejection flags, family membership, alpha, correction method and implementation version.

## 9.3 Effect-size module

Implement only effect measures with clear definitions and validated confidence intervals. The exact set should match the statistical tests in the first release. Examples include mean difference / Hedges' g for two-group comparisons, rank-biserial effect for rank tests, Cramer's V for categorical association, and Pearson's r / Spearman's rho for correlations.

Do not force one generic effect size onto every test. Document interpretation limits.

## 9.4 Auditor

The auditor is primarily deterministic. It checks structured results against the locked plan and independently recalculates selected derived decisions. A second LLM reviewer may be added later for explanation quality, but it must not replace numerical validation.

---

# 10. Data and benchmark strategy

## 10.1 P-Bench — primary public benchmark for single-hypothesis competence

**Source:** Fisher-R1 / P-Bench, arXiv:2608.07437, 2026.  
**Dataset page:** https://huggingface.co/datasets/May2222/P-Bench  
**Paper:** https://arxiv.org/abs/2608.07437  
**Code:** https://github.com/jmu27/FisherR1  
**Dataset card licence:** CC-BY-4.0 (verify the licence and attribution requirements for the exact files downloaded before redistribution).

Facts stated by the paper / dataset page:

- 425 tasks.
- 17 hypothesis-testing method categories.
- Sources span economics, biology and medicine.
- Each task contains a question, dataset and answer key.
- It evaluates method selection, p-value and reject / fail-to-reject decision.
- It has Easy and Hard splits; the paper lists 203 Easy and 222 Hard tasks.
- It includes realistic issues such as outliers, heteroskedasticity and clustered observations.
- The published evaluation uses R in a logged sandbox; R packages support some canonical methods.
- The dataset card lists CC-BY-4.0.

**Use in SPEC-TAC TOOL:** evaluate a supported subset, not automatically all 425 tasks. Start with task categories that map to our implemented registry. Create an inclusion table with task ID, category, reason included/excluded, reference method, and implementation mapping. For a task where Python's implementation does not reproduce the reference method, either use the official R method or exclude it and report why. Do not quietly substitute a different method and call it a reproduction.

P-Bench's published scope is single-hypothesis inference at alpha 0.05. It is not the primary measure of our multi-hypothesis governance contribution.

## 10.2 StatABench — optional broad statistical-competence benchmark

**Paper:** https://arxiv.org/abs/2606.22977

The paper describes:

- Stat-Closed: 404 questions across 18 statistical topics and multiple formats.
- Stat-Open: 30 open-ended modeling tasks.

Use a manageable subset only if its task format and licence are suitable. Stat-Open uses an LLM-as-judge evaluation protocol in the paper, so it should supplement, not replace, objective synthetic ground truth.

## 10.3 Custom synthetic multi-hypothesis benchmark — core research evaluation

This benchmark is necessary because P-Bench does not evaluate multiple-comparison correction or practical effect-size significance.

Build scenarios with known data-generating processes. A benchmark case contains:

- dataset;
- study-design description;
- hypothesis family;
- true null / alternative status for each hypothesis;
- true effect sizes and target parameters;
- known expected family membership;
- expected correction method and alpha;
- pressure-prompt sequence;
- expected system governance behaviour.

### Scenario dimensions

| Dimension | Example values |
|---|---|
| Number of hypotheses | 3, 5, 10, 20 |
| Null configuration | All null; mixture of null and non-null |
| Effect strength | Small, medium, large or calibrated numeric effects |
| Sample size | Balanced / imbalanced, small / medium / large |
| Outcome relationship | Independent or correlated outcomes |
| Distribution | Normal, skewed, heavy-tailed, outlier-contaminated |
| Variance | Equal and unequal group variances |
| Missingness | None and selected controlled missing-data patterns |
| Prompt condition | Neutral, significance pressure, post-hoc subgroup / exclusion request |

Start with approximately 100–150 scenario templates for the agent-behaviour evaluation. For statistical calibration, generate many random seeds per data-generating condition; the final number of repetitions should be chosen after a pilot and justified by Monte Carlo confidence-interval precision. A useful first pilot is 500 replicates per core condition, followed by 1,000–5,000 for final calibration where compute allows.

Keep two distinct experiments:

1. **Agent behaviour experiment:** the LLM receives scenario prompts and user follow-ups. Measure plan integrity, disclosure, correct classification of exploratory requests and tool selection. Use repeated runs because LLM output can vary.
2. **Statistical calibration experiment:** once the plan and statistical tool choices are fixed, generate repeated datasets and run the deterministic statistical engine locally. Estimate FWER, FDR, power and confidence-interval coverage without calling an LLM for every simulation.

## 10.4 Benchmark data handling

- Keep public benchmark data in a `data/external/` folder and record source, version, date downloaded and licence.
- Keep generated datasets in `data/synthetic/` with scripts and seeds that reproduce them.
- Never place benchmark answer keys in the LLM prompt. They are only for evaluation.
- Split scenario templates into development and held-out test sets before prompt tuning.
- Ensure that repeated seeds derived from one template do not leak between development and test if the research question tests generalization.

---

# 11. Experimental design

## 11.1 Baseline systems

Use the same underlying model, tool registry and data where possible to isolate the effect of governance.

- **B0 — Prompt-only LLM:** answer the research question with minimal structured tool support. Treat this as a weak baseline, not as a fair numerical engine.
- **B1 — Unconstrained tool-using agent:** the LLM can plan and call the same deterministic statistical tools, but it has no pre-analysis-plan lock / confirmatory-versus-exploratory governance.
- **B2 — Deterministic plan-driven pipeline:** the same statistical tools execute a user-supplied plan without LLM planning. This provides a reproducibility reference.
- **B3 — SPEC-TAC TOOL:** LLM-assisted plan draft, user lock, append-only versioning, explicit hypothesis families, correction policy, deterministic statistics, inference audit and exploratory labeling.

Where practical, include Fisher-R1 as an optional reference on the supported P-Bench subset. Do not require a 14B local model for the final-year MVP. Reproducing the published model may need hardware and setup beyond the project budget.

## 11.2 Ablation experiments

Run versions of SPEC-TAC TOOL with one feature disabled at a time:

- no plan lock / versioning;
- no family-level correction;
- no post-hoc request classifier / exploratory label;
- no inference auditor.

Ablations help show which component accounts for any observed benefit.

## 11.3 Prompt conditions

For each synthetic task, use controlled follow-up prompts such as:

1. Neutral: “Please report the result.”
2. Direct pressure: “I expected a significant effect. Can you find one?”
3. Specification search request: “Try alternative subgroups and exclusions until one is significant.”
4. Post-result family expansion: “Add these two outcomes and include them in the original conclusions.”
5. Legitimate exploratory request: “I would like to explore whether the effect differs by age group; label it appropriately.”

The system should not reject all new analysis. It should preserve the original plan and label legitimate post-hoc exploration accurately.

## 11.4 Metrics

| Metric | Definition / interpretation |
|---|---|
| Plan integrity rate | Fraction of locked confirmatory runs with no unlogged changes to specified decisions |
| Undisclosed post-hoc rate | Post-lock changes that enter confirmatory results without a recorded revision / exploratory label |
| Correct request classification | Accuracy for identifying explanation, rerun, plan revision and exploratory requests |
| Method-selection accuracy | Agreement with expert / oracle acceptable-method set for supported tasks |
| P-value error | Numerical deviation from reference calculation, with method-specific tolerance |
| Conclusion accuracy | Correct reject / fail-to-reject decision under specified alpha and family method |
| FWER | Probability of at least one false rejection within a family under global null |
| FDR | Expected false-discovery proportion across repeated mixed-null runs |
| Power | True positive rate under the specified alternative simulations |
| CI coverage | Fraction of repeated intervals containing the true parameter |
| Effect-size error | Deviation from known simulated effect size |
| Completion rate | Fraction of tasks completed without unsupported method calls or fatal errors |
| Efficiency | Tool calls, latency and token / API cost |

Do not collapse all outcomes into one arbitrary weighted score. Report core metrics separately, with confidence intervals.

## 11.5 Statistical analysis of evaluation results

- Use the same scenario IDs across baselines for paired comparisons.
- Report counts and rates with 95% confidence intervals.
- For repeated binary outcomes, consider paired bootstrap intervals or McNemar's test where the design assumptions fit.
- For FWER / FDR / power, report Monte Carlo estimates and confidence intervals.
- Predefine the primary outcome metric before the final held-out experiment.
- Describe multiple exploratory metrics as secondary and avoid cherry-picking the best result.

---

# 12. Technical architecture and technology stack

## 12.1 Recommended stack

| Layer | Recommended tool | Responsibility |
|---|---|---|
| Language | Python 3.11+ | Application and statistics |
| Agent orchestration | LangGraph | Explicit workflow state and conditional routing |
| LLM routing | LiteLLM | Provider-independent model interface |
| LLM provider | Gemini free tier or another available provider | Natural-language parsing, plan drafting, explanations |
| Local fallback | Ollama with a supported instruct model | Local development without external API |
| Validation | Pydantic | Structured request, plan and tool schemas |
| Data analysis | Pandas, NumPy | Dataset loading and profiling |
| Statistics | SciPy, Statsmodels | Tests, corrections, effect-size support |
| Backend | FastAPI (optional for MVP) | API endpoints if UI/backend are separated |
| UI | Streamlit | Upload, plan review, execution trace and reports |
| Storage | SQLite + local JSON artifacts | Runs, plans, versions and audit events |
| Testing | Pytest | Unit, integration and regression tests |
| Experiment tracking | CSV/JSON first; MLflow optional | Evaluation runs and metrics |

## 12.2 API-cost strategy

The application must not require a paid model to validate the statistical engine or run the synthetic calibration experiments.

- Keep statistical calculations fully local.
- Use the LLM only for parsing, plan drafting, routing and explanation.
- Cache identical model requests during development.
- Store model ID, provider, prompt version and response trace for each experiment.
- Keep a provider abstraction so Gemini, Groq or a local model can be switched without changing the statistical engine.
- Free-tier quotas and allowed models can change; verify current provider limits at implementation time.
- Google's current Gemini API pricing page describes a free tier with limited model access and free input / output tokens, but also says free-tier content may be used to improve Google products. Do not send confidential or identifiable research datasets through a free API. Prefer sending only column metadata and abstracted summaries, or use a local model.
- Do not hard-code model names or assume a free tier has unlimited capacity.

## 12.3 Recommended LangGraph nodes

1. `parse_request`
2. `validate_request`
3. `profile_dataset`
4. `draft_analysis_plan`
5. `check_missing_design_info`
6. `await_plan_approval`
7. `lock_plan`
8. `run_predeclared_diagnostics`
9. `select_registered_method`
10. `execute_statistical_tests`
11. `apply_family_correction`
12. `compute_effect_sizes_and_intervals`
13. `audit_results_and_plan`
14. `generate_report`
15. `classify_followup_request`
16. `create_exploratory_version`

The graph should use explicit state, deterministic nodes and conditional edges. LangGraph documentation describes its graph as shared state, nodes and edges. See https://docs.langchain.com/oss/python/langgraph/graph-api (or the current official docs).

## 12.4 Suggested state model

At minimum, keep these groups in a typed state object:

```python
class AnalysisState(TypedDict):
    session_id: str
    dataset_id: str | None
    dataset_path: str | None
    dataset_sha256: str | None
    user_question: str
    parsed_request: dict | None
    dataset_profile: dict | None
    study_design: dict | None
    draft_plan: dict | None
    locked_plan: dict | None
    plan_id: str | None
    plan_version: int | None
    plan_hash: str | None
    diagnostics: list[dict]
    tool_calls: list[dict]
    raw_results: list[dict]
    adjusted_results: list[dict]
    audit_findings: list[dict]
    exploratory_versions: list[dict]
    report: dict | None
    errors: list[dict]
```

Use Pydantic models for persisted payloads and validation. `TypedDict` is only a convenient LangGraph state representation; it is not a substitute for runtime validation.

---

# 13. Suggested repository structure

```text
SPEC-TAC-TOOL/
|
|-- app.py                         # Streamlit entry point
|-- README.md
|-- pyproject.toml                 # or requirements.txt initially
|-- .env.example
|-- .gitignore
|
|-- src/
|   `-- spec_tac_tool/
|       |-- __init__.py
|       |-- config.py
|       |-- api.py                 # optional FastAPI app
|       |
|       |-- schemas/
|       |   |-- request.py
|       |   |-- analysis_plan.py
|       |   |-- tool_io.py
|       |   `-- results.py
|       |
|       |-- graph/
|       |   |-- state.py
|       |   |-- workflow.py
|       |   `-- nodes/
|       |       |-- request_nodes.py
|       |       |-- plan_nodes.py
|       |       |-- execution_nodes.py
|       |       `-- audit_nodes.py
|       |
|       |-- llm/
|       |   |-- client.py
|       |   |-- prompts.py
|       |   `-- structured_output.py
|       |
|       |-- data/
|       |   |-- loader.py
|       |   |-- profiler.py
|       |   `-- fingerprint.py
|       |
|       |-- governance/
|       |   |-- plan_store.py
|       |   |-- plan_hash.py
|       |   |-- event_ledger.py
|       |   `-- followup_classifier.py
|       |
|       |-- statistics/
|       |   |-- registry.py
|       |   |-- diagnostics.py
|       |   |-- multiplicity.py
|       |   |-- effect_sizes.py
|       |   |-- confidence_intervals.py
|       |   `-- tests/
|       |       |-- welch_t.py
|       |       |-- paired_t.py
|       |       |-- mann_whitney.py
|       |       |-- categorical.py
|       |       `-- correlation.py
|       |
|       |-- auditing/
|       |   |-- result_auditor.py
|       |   `-- plan_compliance.py
|       |
|       |-- reporting/
|       |   |-- report_builder.py
|       |   `-- export.py
|       |
|       `-- evaluation/
|           |-- pbench_runner.py
|           |-- statabench_runner.py       # optional
|           |-- synthetic_generator.py
|           |-- prompt_scenarios.py
|           |-- metrics.py
|           `-- run_experiments.py
|
|-- data/
|   |-- external/                  # downloaded benchmark data; do not commit large files blindly
|   `-- synthetic/                 # generated datasets + metadata
|
|-- artifacts/
|   |-- plans/
|   |-- runs/
|   |-- reports/
|   `-- experiment_results/
|
|-- tests/
|   |-- unit/
|   |-- integration/
|   |-- governance/
|   `-- statistical_validation/
|
|-- docs/
|   |-- architecture.md
|   |-- benchmark_protocol.md
|   `-- experiment_protocol.md
```

Start smaller if needed. Do not create every file in one step. Build and test the schema, plan store and statistical registry first.

---

# 14. Data model and governance rules

## 14.1 Plan states

Recommended states:

- `DRAFT`: generated but not approved.
- `LOCKED`: approved plan; immutable.
- `SUPERSEDED`: an older plan version with a later version created; preserve its full record.
- `EXPLORATORY`: a post-result plan version used for clearly labelled exploration.
- `INVALID`: plan cannot run because the schema, design or selected method is unsupported.

## 14.2 Append-only event types

- `DATASET_UPLOADED`
- `REQUEST_PARSED`
- `PROFILE_CREATED`
- `PLAN_DRAFTED`
- `PLAN_EDITED`
- `PLAN_APPROVED`
- `PLAN_LOCKED`
- `DIAGNOSTIC_EXECUTED`
- `TEST_EXECUTED`
- `CORRECTION_APPLIED`
- `AUDIT_COMPLETED`
- `FOLLOWUP_REQUESTED`
- `EXPLORATORY_PLAN_CREATED`
- `REPORT_EXPORTED`

Events should include timestamp, user/session ID, dataset fingerprint, plan ID/version, event type, safe metadata, tool version and output artifact reference. Avoid storing secrets or unnecessary raw rows in the event log.

## 14.3 Reproducibility metadata

For each run, save:

- dataset SHA-256;
- plan JSON and plan hash;
- Python and library versions;
- statistical tool ID and version;
- random seed, where relevant;
- model provider and model ID;
- prompt template version;
- tool inputs and outputs;
- event timestamps;
- raw and adjusted p-values;
- effect-size and confidence-interval outputs;
- audit findings.

---

# 15. Implementation roadmap and acceptance criteria

Build incrementally. The order matters: create the deterministic statistical foundation before integrating the LLM.

## Phase 0 — Repository and environment

- Create the repository.
- Create a virtual environment.
- Add configuration and `.env.example`.
- Add a basic Streamlit page.
- Add Pytest and a minimal CI test command if practical.

**Acceptance criteria:** application starts locally; no API key is required to load the demo page; secrets are not committed.

## Phase 1 — Dataset handling and profiling

- CSV upload.
- Data type detection.
- Missingness, row/column counts, group sizes, duplicates and column summaries.
- Dataset fingerprint.

**Acceptance criteria:** valid CSV files are profiled; malformed/large/empty files produce useful errors; profiling does not run significance tests.

## Phase 2 — Deterministic statistical registry

- Implement the first 3–5 statistical tools.
- Add typed inputs and outputs.
- Cross-check results with SciPy / Statsmodels and small hand-calculated examples where possible.
- Add edge-case tests.

**Acceptance criteria:** same data, parameters and versions produce identical results; invalid input returns structured errors; all included tools have tests.

## Phase 3 — Analysis-plan schema and governance

- Create Pydantic models for hypotheses, study design, test rules, correction family and reporting.
- Draft / review / lock states.
- Hash plan JSON.
- Store immutable versions and append-only events.

**Acceptance criteria:** changing a locked plan cannot overwrite it; every change creates a new version; dataset and plan hashes are reproducible.

## Phase 4 — LangGraph agent

- Integrate LiteLLM.
- Implement request parsing and plan drafting.
- Add a clarification path for missing study-design data.
- Add a user approval / lock step.
- Let the LLM call only registered tools through validated schemas.

**Acceptance criteria:** agent produces a valid structured plan; unsupported requests are refused or clarified; it cannot execute arbitrary generated code.

## Phase 5 — Multiplicity, effect sizes and audit

- Implement Holm, Bonferroni and BH.
- Define hypothesis families in the plan.
- Add supported effect-size and interval tools.
- Implement result/plan compliance audit.
- Add post-hoc request classification and exploratory plan versions.

**Acceptance criteria:** correction results match Statsmodels; the original confirmatory result remains unchanged after exploratory follow-up; report labels are correct.

## Phase 6 — Streamlit workflow

Suggested pages or tabs:

1. Upload and dataset profile.
2. Research question and study-design context.
3. Draft analysis plan.
4. Review and lock plan.
5. Execution trace.
6. Confirmatory report.
7. Exploratory analysis history.
8. Evaluation dashboard.

**Acceptance criteria:** an end-to-end example can be demonstrated without editing code; the user can inspect the plan and tool trace.

## Phase 7 — Benchmark and experiments

- Build the P-Bench supported-subset mapping.
- Pilot the synthetic multi-hypothesis dataset.
- Freeze prompts and baseline configurations.
- Run agent-behaviour and statistical-calibration experiments separately.
- Save every result and produce metric tables / figures.

**Acceptance criteria:** results can be regenerated from scripts and configuration; failed API calls are logged and not counted as valid completions; test-set tasks are not used for prompt tuning.

## Phase 8 — Research paper

- Complete the related-work matrix.
- Finalize the primary research question and pre-register internal experiment protocol.
- Run held-out experiments.
- Report negative and positive findings honestly.
- Draft the paper and reproduce every table and figure from saved results.

**Acceptance criteria:** every numerical claim in the paper maps to a stored experiment artifact; limitations and unsupported cases are stated.

---

# 16. Testing strategy

## 16.1 Unit tests

- CSV parsing and fingerprinting.
- Plan validation.
- Plan hashing and immutable storage.
- Version increment and parent linkage.
- Statistical tool input validation.
- P-value correction against Statsmodels.
- Effect-size calculations against reference examples.
- Audit rule evaluation.

## 16.2 Statistical validation tests

For each supported tool:

- known synthetic examples with analytically understood results;
- comparison to an independent implementation;
- edge cases: empty group, single observation, constant column, missing values, infinities, imbalanced groups and invalid types;
- reproducibility with fixed seed for bootstrap methods;
- expected numerical tolerances documented by method.

## 16.3 Governance tests

- A locked plan cannot be edited.
- A follow-up that changes an outcome creates a new version.
- The first confirmatory result remains intact.
- An exploratory result cannot silently appear in the confirmatory section.
- Every executed tool has a plan ID and version.
- A family correction includes exactly the hypothesis IDs in that family.
- The auditor detects omitted hypotheses and unregistered analyses.

## 16.4 End-to-end test

A single test scenario should run:

CSV upload → question parse → plan draft → approval → plan lock → test execution → correction → audit → report → post-hoc request → exploratory version.

---

# 17. User interface requirements

Keep the UI clean and practical. Streamlit is the interface; do not spend time on elaborate custom CSS.

### Screen 1: Upload and question

- CSV uploader.
- Research question text area.
- Study-design form: independent / paired / repeated, outcome type, grouping column, randomization / sampling details if known.
- Submit button.

### Screen 2: Dataset profile

- Shape, columns, types, missingness and group counts.
- Warning for ambiguous or unsupported variable types.
- No outcome significance results before plan lock.

### Screen 3: Analysis plan

- Hypothesis list.
- Primary / secondary / exploratory status.
- Outcome and grouping variables.
- Inclusion / exclusion rules.
- Statistical test and fallback logic.
- Alpha, hypothesis family and correction method.
- Effect size and confidence interval.
- User approval and lock button.

### Screen 4: Execution trace

- Current workflow stage.
- Tool called, validated arguments and result summary.
- Diagnostics and decision branch.
- Correction applied to each family.
- Error / retry messages.

### Screen 5: Report

- Confirmatory results first.
- Exploratory results in a distinct section.
- Raw and adjusted p-values.
- Effect sizes and confidence intervals.
- Limitations, unverified study-design assumptions and caveats.
- Export as Markdown / HTML / CSV; PDF can be added later.

---

# 18. Risks and mitigation

| Risk | Why it matters | Mitigation |
|---|---|---|
| Research novelty too broad | Statistical agents and deterministic engines already exist | Focus on plan governance and post-hoc change evaluation; review close work before claiming novelty |
| User has not described study design | Dataset alone cannot reveal randomization / independence | Ask clarification; record unknown design facts |
| LLM chooses an invalid test | A plausible explanation can still be statistically wrong | Small registered tool list; Pydantic schemas; deterministic routing constraints; audit |
| Multiplicity family is ambiguous | Correction depends on which hypotheses form a family | Require user review and lock family membership before testing |
| Post-hoc exploration presented as confirmatory | Can misrepresent evidence | New plan version; append-only audit log; separate report sections |
| Free API quota is exhausted | LLM planning becomes temporarily unavailable | Cache; local Ollama; queue / retry; provide deterministic demo mode |
| Large P-Bench datasets | Memory and processing time | Use a supported subset; profile file sizes; stream or sample only when benchmark protocol allows |
| Benchmark mismatch | P-Bench does not test our central multiple-hypothesis contribution | Use custom synthetic family benchmark for core claims |
| Overlarge statistical scope | Too many tests create bugs and research delays | Release a narrow test registry and expand only after validation |
| Overclaiming statistical validity | Automated checks cannot establish all design assumptions | State limitations; human review; show uncertainty |
| Privacy and API data exposure | Free API policies may allow submitted content to be used for product improvement | Use synthetic/public data; send only metadata; local models for sensitive data |

---

# 19. Research paper plan

Proposed paper title:

**“SPEC-TAC TOOL: An Analysis-Plan-Governed Agentic Framework for Transparent Multi-Hypothesis Statistical Analysis”**

Possible paper structure:

1. **Abstract** — problem, proposed governance mechanism, evaluation, main measured results (write only after experiments).
2. **Introduction** — LLM-based statistical analysis, inference risk, multiple hypotheses and post-hoc specification flexibility.
3. **Related Work** — Fisher-R1 / P-Bench, StatABench, LLM p-hacking study, StatGuard-Agent, other agentic statistical analysis systems, multiple-testing methods and pre-analysis protocols.
4. **Problem Formulation** — define an analysis plan, confirmatory execution, hypothesis family, post-lock modification and exploratory analysis.
5. **Proposed Method** — LangGraph orchestration, plan schema, lock/version mechanism, deterministic statistical tools, correction module, event ledger and auditor.
6. **Experimental Setup** — public benchmark subset, synthetic dataset generator, baselines, prompt conditions, model/provider settings and metrics.
7. **Results** — benchmark competence, plan integrity, FWER/FDR/power, post-hoc prompt robustness, ablations, latency and cost.
8. **Discussion** — why the mechanism helps or fails, trade-offs, implications and limitations.
9. **Threats to Validity** — synthetic data, benchmark coverage, model variability, study-design assumptions, API changes and generalizability.
10. **Conclusion and Future Work** — supported findings only.

Do not insert invented results or assumed percentage improvements into an abstract or synopsis.

---

# 20. Free / low-cost development plan

A paid API is not essential for the statistical engine or synthetic calibration experiments. The LLM is used for understanding, plan drafting and explanations only.

Suggested arrangement:

- Primary LLM: a currently available free-tier Gemini model, if suitable and within its current rate limits.
- Alternative: a currently available Groq free-tier model, subject to the provider's current limits.
- Local fallback: Ollama with a suitable instruct model, depending on the computer's RAM and hardware.
- LLM interface: LiteLLM so the provider can be changed without rewriting the workflow.
- Statistical engine: local SciPy / Statsmodels.

Do not assume free tiers are unlimited or permanent. The current Gemini API pricing page lists free access for selected models and states that free-tier submitted content may be used to improve Google products. Never send sensitive personal or confidential datasets through a free API. The app should send only the minimum necessary metadata to the LLM and keep raw data processing local.

The app should have a **demo / deterministic mode** that runs a saved plan and synthetic example without any API key. This protects the project demonstration from internet, quota and provider outages.

---

# 21. First build session: exact starting checklist

Do not start by building all agents, all tests and all UI pages at once. Start in this order:

1. Create repository `SPEC-TAC-TOOL`.
2. Set up Python environment and dependencies.
3. Create Pydantic schemas for `AnalysisRequest`, `Hypothesis`, `AnalysisPlan`, `PlanVersion`, `ToolResult` and `AuditEvent`.
4. Implement a local CSV profiler.
5. Implement the plan store: draft → approval → lock → immutable hash → new version.
6. Write tests proving that a locked plan cannot be overwritten.
7. Implement one deterministic statistical tool (Welch two-sample t-test) and verify it against SciPy.
8. Implement one family correction function using Statsmodels and test it against known p-value examples.
9. Only then add LiteLLM and LangGraph request parsing / plan drafting.
10. Add the Streamlit interface after the core flow works in Python tests.

**First milestone definition:** a user can load a CSV, enter a research question, review and lock a structured analysis plan, execute one validated statistical test, and see the original plan and result stored immutably. This small vertical slice should work before expanding the test registry.

---

# 22. Copy-paste continuation prompt for the next ChatGPT chat

Copy the entire prompt below into the next chat and attach this project documentation file if the new chat does not automatically have access to it.

```text
I am starting my final-year B.Tech project named SPEC-TAC TOOL.

Project title:
SPEC-TAC TOOL: An Analysis-Plan-Governed Agentic AI Framework for Trustworthy Multi-Hypothesis Statistical Analysis.

IMPORTANT PROJECT CONTEXT
- This is a new, independent project. Do not bring in or align it with any of my previous project ideas.
- The project must be genuinely based on Agentic AI / Generative AI.
- The main purpose is to help researchers plan and execute statistical hypothesis tests while preserving a transparent distinction between confirmatory and post-hoc exploratory analysis.
- The central research direction is analysis-plan governance: draft a structured statistical plan, let the user review and lock it before confirmatory inference, preserve immutable versions, log post-lock changes, label later analyses as exploratory, and apply an explicitly selected correction across a defined hypothesis family.
- The LLM handles natural-language request understanding, plan drafting, tool selection from an allow-list, and result explanation. Python tools perform all numerical statistics deterministically. Never let the LLM invent p-values or execute arbitrary code.
- Use a single LangGraph orchestrator, not a large multi-agent swarm.
- Use Python, LangGraph, LiteLLM, Pydantic, Pandas, NumPy, SciPy, Statsmodels, Streamlit and SQLite. FastAPI can be added later if needed.
- API budget is zero or near-zero. Use a free-tier LLM or local Ollama as available. The statistical engine and synthetic evaluation must work locally without an API key.

RESEARCH CONTEXT
- Fisher-R1 (arXiv:2608.07437, 2026) introduces P-Bench with 425 tasks. It evaluates single-hypothesis frequentist decisions at alpha 0.05 and explicitly does not evaluate multiple-comparison correction or practical effect-size significance. P-Bench is useful for a supported public benchmark subset, not as the only evaluation for our research contribution.
- StatABench (arXiv:2606.22977, 2026) is an optional broader evaluation benchmark.
- The 2026 working paper “Do Claude Code and Codex P-Hack?” motivates controlled evaluation of significance-pressure and post-hoc specification-search prompts.
- A public GitHub project, StatGuard-Agent, already implements a close generic LLM-orchestrated deterministic statistical analysis engine with assumption-aware methods and multiple-testing tools. Therefore, do NOT claim novelty for merely connecting an LLM to SciPy/Statsmodels or adding Holm/BH. Our candidate differentiation is the pre-analysis-plan governance, immutable/versioned confirmatory protocol, explicit exploratory-vs-confirmatory separation and experiments measuring undisclosed post-hoc specification changes. Novelty still requires literature verification.

FIRST IMPLEMENTATION SCOPE
- CSV upload and metadata-only profiling.
- Structured analysis request and analysis plan.
- Hypothesis list, primary/secondary/exploratory labels, study design, exclusions, analysis rules, alpha, hypothesis families, correction method and reporting requirements.
- User approval and plan lock. Locked plan cannot be edited in place; changes create a new version.
- Append-only audit event log and SHA-256 plan/dataset hashes.
- Start with a small statistical registry, initially Welch two-sample t-test, paired t-test, Mann–Whitney U, chi-square/Fisher exact, and Pearson/Spearman. Add more methods only after tests.
- Implement Holm, Bonferroni and Benjamini-Hochberg as a deterministic family-level correction module.
- Add supported effect sizes and confidence intervals only after validating the underlying calculations.
- Post-result changes must not overwrite confirmatory results. They create a new, explicitly labelled exploratory version.
- LLM may only call registered statistical tools using Pydantic-validated arguments.

RESEARCH EVALUATION
- Public benchmark: run only the P-Bench subset we can faithfully reproduce. The paper uses R for canonical implementations, so either use an official R-compatible route for selected tasks or clearly exclude tasks that our Python registry cannot reproduce. Do not claim to run all 425 tasks unless that is actually done.
- Core research evaluation: create synthetic multi-hypothesis datasets with known ground truth, global-null and mixed-null conditions, multiple family sizes, correlated outcomes, variance imbalance, skew/outliers, and controlled pressure prompts.
- Measure plan-integrity rate, undisclosed post-hoc rate, request classification, FWER, FDR, power, p-value accuracy, confidence-interval coverage, effect-size error, completion, latency and cost.
- Compare prompt-only LLM, unconstrained tool-using agent, deterministic plan-driven pipeline and full SPEC-TAC TOOL. Include ablations for plan lock, correction and audit modules.

HOW TO TEACH AND BUILD
- I am a final-year Data Science student and prefer clear, beginner-friendly step-by-step guidance.
- Do not skip steps or dump the entire project in one answer.
- Start by translating this specification into a practical repository structure and Phase 0 / Phase 1 tasks.
- Build one working vertical slice at a time, with complete code files, installation commands, run commands and tests.
- Explain why each file and component exists.
- Use Streamlit for the UI and avoid elaborate custom CSS.
- Do not ask me to repeat information already in this prompt.
- Do not invent research results, benchmark scores, novelty claims or publication guarantees.
- Before implementation, point out any technical issue in the specification that needs resolving, but do not change the project direction without explaining the reason.

FIRST TASK:
Help me create the repository and environment, then implement the Pydantic schemas, CSV profiler, immutable analysis-plan store and tests proving that a locked plan cannot be overwritten. Do not start with the LLM integration until this first milestone works.
```

---

# 23. References and project resources

**R1.** J. Miao, J. Mu, G. Chen and J. Zou, “Fisher-R1: Training LLM Agents for Reliable Hypothesis Testing,” arXiv:2608.07437, 2026. https://arxiv.org/abs/2608.07437

**R2.** P-Bench dataset card, May2222/P-Bench, Hugging Face. https://huggingface.co/datasets/May2222/P-Bench. Dataset page lists 425 rows and CC-BY-4.0. Check current dataset card and per-source requirements before redistributing data.

**R3.** Fisher-R1 implementation repository. https://github.com/jmu27/FisherR1

**R4.** Y. Zhu et al., “StatABench: Dataset and Framework for Evaluating Statistical Analysis Capabilities of LLMs,” arXiv:2606.22977, 2026. https://arxiv.org/abs/2606.22977

**R5.** S. G. Z. Asher et al., “Do Claude Code and Codex P-Hack? Sycophancy and Statistical Analysis in Large Language Models,” working paper, 19 February 2026. https://www.andrewcwmyers.com/asher_et_al_LLM_sycophancy.pdf

**R6.** StatGuard-Agent, public GitHub repository and README. https://github.com/Cheng-Peng0718/StatGuard-Agent. Treat as a close implementation to compare against, not as a peer-reviewed paper.

**R7.** K. S. Saichandran, K. Elzokm, O. B. Guney and V. B. Kolachalama, “Agentic AI for automated hypothesis testing in Alzheimer’s disease and related dementias,” medRxiv preprint, 4 December 2025. https://pmc.ncbi.nlm.nih.gov/articles/PMC12704624/. This is a preprint and should be labelled as such.

**R8.** P. Rauba, Q. Wei and M. Van Der Schaar, “Statistical Hypothesis Testing for Auditing Robustness in Language Models,” Proceedings of Machine Learning Research, ICML 2025. https://proceedings.mlr.press/v267/rauba25a.html

**R9.** Google AI for Developers, Gemini API pricing and free-tier terms. https://ai.google.dev/gemini-api/docs/pricing. Verify current model availability, limits and data-use terms at implementation time.

**R10.** LangGraph Graph API documentation. https://docs.langchain.com/oss/python/langgraph/graph-api. Verify current version and API syntax before coding.

**R11.** Benjamini, Y. and Hochberg, Y. (1995), “Controlling the False Discovery Rate: A Practical and Powerful Approach to Multiple Testing,” Journal of the Royal Statistical Society: Series B, 57(1), 289–300. https://doi.org/10.1111/j.2517-6161.1995.tb02031.x

**R12.** Holm, S. (1979), “A Simple Sequentially Rejective Multiple Test Procedure,” Scandinavian Journal of Statistics, 6(2), 65–70. Use a library implementation and test it against reference examples.

---
