from __future__ import annotations


def _fmt(value, digits=5):
    if value is None:
        return "Not available"
    try:
        return f"{float(value):.{digits}g}"
    except (TypeError, ValueError):
        return str(value)


def build_markdown_report(plan, run, *, plan_hash=None, diagnostics=None, execution_errors=None) -> str:
    exploratory = run.classification == "exploratory"
    label = "EXPLORATORY ANALYSIS" if exploratory else "CONFIRMATORY ANALYSIS"
    lines = [
        f"# SPEC-TAC TOOL — {label}", "",
        f"- **Plan:** `{plan.plan_id}` (version {plan.version})",
        f"- **Dataset SHA-256:** `{plan.dataset_sha256}`",
        f"- **Plan SHA-256:** `{plan_hash or 'not supplied'}`",
        f"- **Question:** {plan.research_question}",
        f"- **Study design:** {plan.study_design}",
        f"- **Alpha:** {plan.alpha}",
    ]
    if exploratory:
        lines.append("- **Disclosure:** This analysis is labelled exploratory and must not be presented as prospective confirmatory evidence.")
        if plan.exploratory_reason:
            lines.append(f"- **Exploratory reason:** {plan.exploratory_reason}")
        if plan.change_request:
            lines.append(f"- **Change request:** {plan.change_request}")
    if plan.filters:
        lines.extend(["", "## Applied pre-declared filters", ""])
        for item in plan.filters:
            lines.append(f"- `{item.operator}` on `{item.column}` with `{item.value}` (include={item.include}): {item.reason}")
    if plan.inclusion_exclusion_rules:
        lines.extend(["", "## Narrative inclusion/exclusion notes", "",
                      "The following notes are descriptive only. Only typed filter entries in the plan's `filters` field are applied to rows:"])
        lines.extend([f"- {rule}" for rule in plan.inclusion_exclusion_rules])
    lines.extend(["", "## Pre-declared correction families", "", "| Family | Hypotheses | Method | Alpha | Rationale |", "|---|---|---|---:|---|"])
    for family in plan.correction_families:
        lines.append(f"| {family.family_id} | {', '.join(family.hypothesis_ids)} | {family.method} | {family.alpha} | {family.rationale} |")
    lines.extend(["", "## Results", "", "| Hypothesis | Method | n | Statistic | Raw p | Adjusted p | Decision | Effect size | 95% interval |", "|---|---|---:|---:|---:|---:|---|---|---|"])
    for result in run.results:
        effect = f"{result.effect_size.name}: {_fmt(result.effect_size.value)}" if result.effect_size else "Not reported"
        ci = f"[{_fmt(result.confidence_interval.lower)}, {_fmt(result.confidence_interval.upper)}]" if result.confidence_interval else "Not available"
        decision = "Reject H0" if result.rejected else ("Fail to reject H0" if result.rejected is False else "Not adjusted")
        n_text = ", ".join(f"{key}={value}" for key, value in result.sample_sizes.items()) or "—"
        lines.append(f"| {result.hypothesis_id} | {result.method_id} | {n_text} | {_fmt(result.statistic)} | {_fmt(result.raw_p_value)} | {_fmt(result.adjusted_p_value)} | {decision} | {effect} | {ci} |")
        for warning in result.warnings:
            lines.append(f"\n> **{result.hypothesis_id} warning:** {warning}")
    lines.extend(["", "## Audit", "", f"**Audit passed:** {run.audit.passed}"])
    for finding in run.audit.findings:
        lines.append(f"- `{finding.severity}` **{finding.code}:** {finding.message}")
    if execution_errors:
        lines.extend(["", "## Execution errors", ""])
        for error in execution_errors:
            lines.append(f"- {error['hypothesis_id']} ({error['method_id']}): {error['message']}")
    if diagnostics:
        lines.extend(["", "## Pre-declared diagnostics", "", "Diagnostics are descriptive and do not establish independence or automatically change the locked method."])
        for item in diagnostics:
            lines.append(f"- **{item['hypothesis_id']}**: {item['diagnostics']}")
    lines.extend([
        "", "## Interpretation and limitations", "",
        "A small p-value does not establish practical importance or causality. ‘Fail to reject H0’ is not acceptance of the null hypothesis. Independence and study-design assumptions require researcher confirmation and cannot be proven from the CSV alone. Filters are executed only from the typed plan.filters field; free-text inclusion/exclusion notes are not interpreted as executable code.",
        "", "### Reproducibility metadata", "", f"```json\n{__import__('json').dumps(run.reproducibility, indent=2)}\n```",
        "", "This report is generated from deterministic registered statistical tool outputs. The LLM is not the source of numeric statistics.",
    ])
    return "\n".join(lines)
