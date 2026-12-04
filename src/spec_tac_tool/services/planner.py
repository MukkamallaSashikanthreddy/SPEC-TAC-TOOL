from __future__ import annotations
import itertools
import uuid
import json
import re
from typing import Any
import pandas as pd
from pydantic import ValidationError
from spec_tac_tool.schemas.analysis_plan import AnalysisPlan, HypothesisSpec, CorrectionFamily
from spec_tac_tool.schemas.common import PlanStatus, StudyDesign, HypothesisRole, CorrectionMethod
from spec_tac_tool.schemas.request import AnalysisRequest
from spec_tac_tool.config import settings
from spec_tac_tool.data.profiler import profile_dataframe
from spec_tac_tool.llm.client import LiteLLMClient, LLMUnavailable
from spec_tac_tool.llm.prompts import PLAN_SYSTEM_PROMPT, PLAN_USER_TEMPLATE


def _json_safe_study_context(context) -> dict:
    return context.model_dump(mode="json") if hasattr(context, "model_dump") else dict(context)


def _make_hypothesis(hid: str, outcome: str, method: str, family: str, **kwargs) -> HypothesisSpec:
    return HypothesisSpec(
        hypothesis_id=hid,
        null_hypothesis=kwargs.pop("null_hypothesis", f"There is no association or difference for {outcome} under the specified comparison."),
        alternative_hypothesis=kwargs.pop("alternative_hypothesis", f"There is an association or difference for {outcome} under the specified comparison."),
        outcome_column=outcome, method_id=method, family_id=family, **kwargs,
    )



def _explicitly_requested_outcomes(question: str, numeric_columns: list[str]) -> list[str] | None:
    """Return all requested numeric outcomes when the user explicitly asks for them.

    None means the request does not explicitly ask for every outcome, so the
    conservative single-outcome behaviour remains in effect.
    """
    q = question.lower()
    asks_for_all = bool(
        re.search(r"\b(?:all|each|every)\s+(?:(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+)?(?:numeric|numerical\s+)?outcomes?\b", q)
        or re.search(r"\boutcome[_\s-]*\d+\s*(?:to|through|[-–])\s*outcome[_\s-]*\d+\b", q)
    )
    if not asks_for_all:
        return None

    # Prefer semantically named outcome columns so numeric identifiers are not
    # accidentally treated as response variables. If none are named, use the
    # numeric columns except obvious ID/index fields.
    named = [c for c in numeric_columns if re.search(r"outcome", str(c), re.IGNORECASE)]
    if named:
        return named
    return [c for c in numeric_columns if not re.search(r"(^|[_\s-])(id|index|row|serial)([_\s-]|$)", str(c), re.IGNORECASE)]


def _validate_explicit_outcome_request(plan: AnalysisPlan, request: AnalysisRequest, frame: pd.DataFrame) -> None:
    """Reject an LLM draft that silently omits explicitly requested outcomes/family."""
    numeric = list(frame.select_dtypes(include="number").columns)
    expected = _explicitly_requested_outcomes(request.research_question, numeric)
    if not expected:
        return
    actual = {h.outcome_column for h in plan.hypotheses}
    missing = [column for column in expected if column not in actual]
    if missing:
        raise ValueError("The requested all-outcomes plan is incomplete; missing hypotheses for: " + ", ".join(missing))

    q = request.research_question.lower()
    if re.search(r"\b(?:one|single)\s+(?:correction\s+)?family\b", q):
        if len(plan.correction_families) != 1:
            raise ValueError("The request specifies one correction family, but the drafted plan contains more than one.")
        family = plan.correction_families[0]
        if str(family.method) != request.preferred_correction:
            raise ValueError("The drafted correction method does not match the user's selected method.")
        if set(family.hypothesis_ids) != {h.hypothesis_id for h in plan.hypotheses}:
            raise ValueError("The single correction family must contain every drafted hypothesis.")

def _deterministic_plan(request: AnalysisRequest, frame: pd.DataFrame, dataset: dict, provider_note: str) -> AnalysisPlan:
    numeric = [c for c in frame.select_dtypes(include="number").columns]
    categorical = [c for c in frame.columns if c not in numeric and 2 <= frame[c].nunique(dropna=True) <= 12]
    question = request.research_question.lower()
    hypotheses: list[HypothesisSpec] = []
    design = request.study_context.design
    correction = request.preferred_correction if request.preferred_correction in {"holm", "bonferroni", "fdr_bh", "none"} else "holm"
    family_id = "F1"

    if any(word in question for word in ("correlat", "relationship", "association between", "related to")) and len(numeric) >= 2:
        x, y = numeric[0], numeric[1]
        method = "spearman_correlation" if any(w in question for w in ("rank", "monotonic", "nonparametric")) else "pearson_correlation"
        hypotheses.append(_make_hypothesis("H1", x, method, family_id, predictor_column=y, rationale="Detected a correlation-style question over two numeric metadata columns."))
    elif len(categorical) >= 2 and any(word in question for word in ("association", "independence", "relationship", "associated")):
        hypotheses.append(_make_hypothesis("H1", categorical[0], "chi_square", family_id,
                                            group_column=categorical[1], rationale="Categorical association question; check expected cell counts."))
    elif numeric and categorical:
        outcome = next((c for c in numeric if any(k in str(c).lower() for k in ("outcome", "score", "value", "sales", "result", "amount", "yield"))), numeric[0])
        group = categorical[0]
        levels = sorted(frame[group].dropna().astype(str).unique().tolist())
        if design in {StudyDesign.PAIRED, StudyDesign.REPEATED}:
            id_candidates = [c for c in frame.columns if any(token in str(c).lower() for token in ("id", "subject", "participant", "patient", "person"))]
            if len(levels) == 2 and id_candidates:
                hypotheses.append(_make_hypothesis("H1", outcome, "paired_t_test", family_id,
                    group_column=group, group_a=levels[0], group_b=levels[1], pair_id_column=id_candidates[0],
                    rationale="Paired design was supplied by the user; detected candidate pair identifier."))
        elif len(levels) >= 2:
            pairs = list(itertools.combinations(levels, 2))
            if len(pairs) > 30:
                pairs = pairs[:30]
            requested_outcomes = _explicitly_requested_outcomes(request.research_question, numeric)
            outcome_columns = requested_outcomes or [outcome]
            index = 0
            for outcome_column in outcome_columns:
                for a, b in pairs:
                    index += 1
                    hypotheses.append(_make_hypothesis(f"H{index}", outcome_column, "welch_t_test", family_id,
                        group_column=group, group_a=a, group_b=b,
                        role=HypothesisRole.PRIMARY if index == 1 else HypothesisRole.SECONDARY,
                        rationale="Welch two-sample test is the default independent-means comparison; all explicitly requested outcomes and pairwise comparisons are grouped in the pre-declared family."))
    elif len(numeric) >= 2:
        hypotheses.append(_make_hypothesis("H1", numeric[0], "pearson_correlation", family_id,
                                           predictor_column=numeric[1], rationale="Fallback correlation plan based on available numeric columns."))

    if not hypotheses:
        details = "CLARIFICATION_REQUIRED: Specify the outcome and comparison/grouping columns, confirm whether observations are independent or paired, or describe the two variables to correlate."
        raise ValueError(details)

    family = CorrectionFamily(
        family_id=family_id,
        hypothesis_ids=[h.hypothesis_id for h in hypotheses],
        method=CorrectionMethod(correction), alpha=request.alpha,
        rationale="The family was defined before confirmatory results are computed; the correction is fixed in the locked plan.",
    )
    return AnalysisPlan(
        plan_id=str(uuid.uuid4()), dataset_id=request.dataset_id, dataset_sha256=dataset["sha256"],
        research_question=request.research_question, normalized_question=request.research_question.strip(),
        study_design=design, unit_of_analysis=request.study_context.unit_of_analysis,
        independent_observations_confirmed=request.study_context.independent_observations_confirmed,
        already_explored_outcomes=request.study_context.already_explored_outcomes,
        hypotheses=hypotheses, correction_families=[family], alpha=request.alpha,
        inclusion_exclusion_rules=[], model_provider=provider_note,
        model_name="deterministic-metadata-planner", prompt_version=settings.prompt_version,
    )


def _resolve_group_placeholders(plan_data: dict[str, Any], frame: pd.DataFrame) -> dict[str, Any]:
    for hypothesis in plan_data.get("hypotheses", []):
        group_col = hypothesis.get("group_column")
        if group_col and group_col in frame.columns:
            levels = sorted(frame[group_col].dropna().astype(str).unique().tolist())
            if hypothesis.get("group_a") == "__FIRST_LEVEL__" and levels:
                hypothesis["group_a"] = levels[0]
            if hypothesis.get("group_b") == "__SECOND_LEVEL__" and len(levels) > 1:
                hypothesis["group_b"] = levels[1]
    return plan_data



def _normalize_method_id(value: Any) -> str:
    """Normalize common model aliases to the closed statistical-method registry."""
    raw = str(value or "").strip().lower()
    compact = re.sub(r"[^a-z0-9]+", " ", raw).strip()
    aliases = {
        "welch t test": "welch_t_test",
        "welch s t test": "welch_t_test",
        "welch two sample t test": "welch_t_test",
        "independent t test": "welch_t_test",
        "independent samples t test": "welch_t_test",
        "paired t test": "paired_t_test",
        "mann whitney u": "mann_whitney_u",
        "mann whitney u test": "mann_whitney_u",
        "chi square": "chi_square",
        "chi square test": "chi_square",
        "fisher exact": "fisher_exact",
        "fisher exact test": "fisher_exact",
        "pearson correlation": "pearson_correlation",
        "pearson correlation test": "pearson_correlation",
        "spearman correlation": "spearman_correlation",
        "spearman correlation test": "spearman_correlation",
    }
    allowed = {
        "welch_t_test", "paired_t_test", "mann_whitney_u", "chi_square",
        "fisher_exact", "pearson_correlation", "spearman_correlation",
    }
    if raw in allowed:
        return raw
    if compact in aliases:
        return aliases[compact]
    raise ValueError(f"Unsupported or missing statistical method in LLM plan: {value!r}")


def _normalize_alternative(value: Any, two_sided: Any = None) -> str:
    if value is None:
        if two_sided is False:
            raise ValueError("LLM specified two_sided=false but did not identify 'greater' or 'less'.")
        return "two-sided"
    raw = str(value).strip().lower().replace("_", "-").replace(" ", "-")
    aliases = {"two-sided": "two-sided", "two-tail": "two-sided", "two-tailed": "two-sided",
               "greater-than": "greater", "one-sided-greater": "greater",
               "less-than": "less", "one-sided-less": "less"}
    normalized = aliases.get(raw, raw)
    if normalized not in {"two-sided", "greater", "less"}:
        raise ValueError(f"Unsupported alternative hypothesis direction: {value!r}")
    if two_sided is True and normalized != "two-sided":
        raise ValueError("LLM alternative conflicts with two_sided=true.")
    return normalized


def _normalize_legacy_llm_plan(
    response: dict[str, Any],
    request: AnalysisRequest,
    frame: pd.DataFrame,
    dataset: dict[str, Any],
    *,
    plan_id: str,
    provider: str,
    model: str,
) -> dict[str, Any]:
    """Convert common LLM plan aliases into the application's strict current schema.

    The adapter only translates explicitly recognized field names. It does not
    change the registered method allow-list, guess a missing grouping column,
    infer sample values, or relax Pydantic validation. Identity and study-design
    fields are supplied by the local application, never trusted to the model.
    """
    if not isinstance(response, dict):
        raise TypeError("LLM plan response must be a JSON object.")
    raw = response.get("analysis_plan", response.get("plan", response))
    if not isinstance(raw, dict):
        raise TypeError("LLM plan payload must be a JSON object.")
    raw_hypotheses = raw.get("hypotheses")
    if not isinstance(raw_hypotheses, list) or not raw_hypotheses:
        raise ValueError("LLM plan must contain a non-empty hypotheses array.")

    hypotheses: list[dict[str, Any]] = []
    for index, item in enumerate(raw_hypotheses, start=1):
        if not isinstance(item, dict):
            raise TypeError(f"LLM hypothesis {index} must be a JSON object.")
        outcome = item.get("outcome_column", item.get("outcome"))
        if not isinstance(outcome, str) or outcome not in frame.columns:
            raise ValueError(f"LLM hypothesis {index} references an unknown outcome column: {outcome!r}")
        method = _normalize_method_id(item.get("method_id", item.get("test_method", item.get("method"))))

        group_column = item.get("group_column", item.get("grouping_column"))
        group_a = item.get("group_a")
        group_b = item.get("group_b")
        comparison = item.get("comparison")
        if isinstance(comparison, str) and (group_a is None or group_b is None):
            parts = re.split(r"\s+(?:vs\.?|versus)\s+", comparison.strip(), maxsplit=1, flags=re.IGNORECASE)
            if len(parts) == 2:
                group_a = group_a if group_a is not None else parts[0].strip()
                group_b = group_b if group_b is not None else parts[1].strip()

        if method in {"welch_t_test", "mann_whitney_u", "paired_t_test"}:
            if not isinstance(group_column, str) or group_column not in frame.columns:
                raise ValueError(f"LLM hypothesis {index} requires a valid group_column for {method}.")
            if group_a is None or group_b is None:
                available_levels = frame[group_column].dropna().astype(str).unique().tolist()
                if len(available_levels) != 2:
                    raise ValueError(
                        f"LLM hypothesis {index} must specify both comparison groups; "
                        f"the selected group column has {len(available_levels)} observed levels."
                    )
                if group_a is None:
                    group_a = "__FIRST_LEVEL__"
                if group_b is None:
                    group_b = "__SECOND_LEVEL__"

        hypothesis_id = str(item.get("hypothesis_id") or f"H{index}")
        role = str(item.get("role") or ("primary" if index == 1 else "secondary")).lower()
        if role not in {"primary", "secondary", "exploratory"}:
            role = "primary" if index == 1 else "secondary"

        rationale = item.get("rationale") or item.get("description") or item.get("inclusion_exclusion_rules") or ""
        if isinstance(rationale, list):
            rationale = "; ".join(str(x) for x in rationale)
        rationale = str(rationale).strip()

        null_hypothesis = item.get("null_hypothesis") or f"There is no difference or association for {outcome} under the specified comparison."
        alternative_hypothesis = item.get("alternative_hypothesis") or f"There is a difference or association for {outcome} under the specified comparison."

        hypothesis = {
            "hypothesis_id": hypothesis_id,
            "null_hypothesis": str(null_hypothesis),
            "alternative_hypothesis": str(alternative_hypothesis),
            "role": role,
            "outcome_column": outcome,
            "method_id": method,
            "group_column": group_column,
            "group_a": group_a,
            "group_b": group_b,
            "pair_id_column": item.get("pair_id_column"),
            "predictor_column": item.get("predictor_column", item.get("predictor")),
            "alternative": _normalize_alternative(item.get("alternative"), item.get("two_sided")),
            "family_id": str(item.get("family_id") or "F1"),
            "rationale": rationale,
        }
        hypotheses.append(hypothesis)

    # Keep an already structured correction_families array when supplied. For
    # older response shapes (correction_family='Holm', overall_alpha, etc.),
    # form strict families locally from the model's explicit family_id values.
    raw_families = raw.get("correction_families")
    families: list[dict[str, Any]] = []
    if isinstance(raw_families, list) and raw_families and all(isinstance(x, dict) for x in raw_families):
        for idx, family in enumerate(raw_families, start=1):
            family_id = str(family.get("family_id") or f"F{idx}")
            ids = family.get("hypothesis_ids")
            if not isinstance(ids, list) or not ids:
                ids = [h["hypothesis_id"] for h in hypotheses if h["family_id"] == family_id]
            if not ids:
                continue
            method_value = family.get("method", family.get("correction_method", request.preferred_correction))
            correction = _normalize_correction_method(method_value, request.preferred_correction)
            families.append({
                "family_id": family_id,
                "hypothesis_ids": [str(x) for x in ids],
                "method": correction,
                "alpha": float(family.get("alpha", request.alpha)),
                "rationale": str(family.get("rationale") or "The family was defined before confirmatory results were computed."),
            })
    if not families:
        grouped: dict[str, list[str]] = {}
        for hypothesis in hypotheses:
            grouped.setdefault(hypothesis["family_id"], []).append(hypothesis["hypothesis_id"])
        for family_id, ids in grouped.items():
            families.append({
                "family_id": family_id,
                "hypothesis_ids": ids,
                "method": _normalize_correction_method(
                    raw.get("correction_method", raw.get("correction_family", request.preferred_correction)),
                    request.preferred_correction,
                ),
                "alpha": request.alpha,
                "rationale": "The correction family was fixed before confirmatory results were computed.",
            })

    # Check exact one-time family coverage before Pydantic validation.
    hypothesis_ids = [h["hypothesis_id"] for h in hypotheses]
    family_ids = [hid for family in families for hid in family["hypothesis_ids"]]
    if len(family_ids) != len(set(family_ids)) or set(family_ids) != set(hypothesis_ids):
        raise ValueError("LLM correction families must cover every hypothesis exactly once.")

    top_rules = raw.get("inclusion_exclusion_rules", [])
    if isinstance(top_rules, str):
        top_rules = [top_rules] if top_rules.strip() else []
    elif not isinstance(top_rules, list):
        top_rules = []
    notes = raw.get("notes")
    if isinstance(notes, str) and notes.strip():
        top_rules = [*top_rules, notes.strip()]
    top_rules = [str(value) for value in top_rules if str(value).strip()]

    filters = raw.get("filters", [])
    if not isinstance(filters, list):
        filters = []
    diagnostics = raw.get("predeclared_diagnostics")
    if not isinstance(diagnostics, list) or not all(isinstance(x, str) for x in diagnostics):
        diagnostics = ["missingness", "sample_sizes", "variance_summary"]
    reporting = raw.get("reporting_requirements")
    if not isinstance(reporting, list) or not all(isinstance(x, str) for x in reporting):
        reporting = ["raw_p_value", "adjusted_p_value", "effect_size", "confidence_interval", "limitations"]
    missing_policy = raw.get("missing_data_policy", "complete_case")
    if missing_policy not in {"complete_case", "fail_on_missing"}:
        missing_policy = "complete_case"

    return {
        "plan_id": plan_id,
        "version": 1,
        "status": PlanStatus.DRAFT.value,
        "dataset_id": request.dataset_id,
        "dataset_sha256": dataset["sha256"],
        "research_question": request.research_question,
        "normalized_question": request.research_question.strip(),
        "study_design": request.study_context.design,
        "unit_of_analysis": request.study_context.unit_of_analysis,
        "independent_observations_confirmed": request.study_context.independent_observations_confirmed,
        "already_explored_outcomes": request.study_context.already_explored_outcomes,
        "hypotheses": hypotheses,
        "correction_families": families,
        "alpha": request.alpha,
        "inclusion_exclusion_rules": top_rules,
        "filters": filters,
        "missing_data_policy": missing_policy,
        "predeclared_diagnostics": diagnostics,
        "reporting_requirements": reporting,
        "model_provider": provider,
        "model_name": model,
        "prompt_version": settings.prompt_version,
    }


def _normalize_correction_method(value: Any, default: str) -> str:
    raw = str(value or default).strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {"holm_bonferroni": "holm", "benjamini_hochberg": "fdr_bh", "bh": "fdr_bh",
               "bonferroni_correction": "bonferroni", "no_correction": "none"}
    normalized = aliases.get(raw, raw)
    allowed = {"none", "bonferroni", "holm", "fdr_bh"}
    return normalized if normalized in allowed else str(default)

def draft_analysis_plan(request: AnalysisRequest, frame: pd.DataFrame, dataset: dict,
                        llm_client: LiteLLMClient | None = None) -> tuple[AnalysisPlan, list[str]]:
    """Attempt LLM plan drafting from metadata only; safely fall back to local rules."""
    client = llm_client or LiteLLMClient()
    warnings: list[str] = []
    if client.enabled:
        profile = profile_dataframe(frame)
        metadata = {
            "row_count": profile["row_count"],
            "columns": [{k: c[k] for k in ("name", "dtype", "missing_count", "missing_percent", "unique_count")} for c in profile["columns"]],
            "note": "No raw rows or example cell values were sent to the model.",
        }
        plan_id = str(uuid.uuid4())
        user_prompt = PLAN_USER_TEMPLATE.format(
            question=request.research_question,
            study_context=json.dumps(_json_safe_study_context(request.study_context)),
            metadata=json.dumps(metadata), plan_id=plan_id,
            dataset_id=request.dataset_id, dataset_sha256=dataset["sha256"], alpha=request.alpha,
            provider=client.provider, model=client.model, prompt_version=settings.prompt_version,
            analysis_plan_schema=json.dumps(AnalysisPlan.model_json_schema(), separators=(",", ":")),
        )
        try:
            response = client.complete_json(PLAN_SYSTEM_PROMPT, user_prompt)
            normalized_response = _normalize_legacy_llm_plan(
                response, request, frame, dataset, plan_id=plan_id,
                provider=client.provider, model=client.model,
            )
            normalized_response = _resolve_group_placeholders(normalized_response, frame)
            plan = AnalysisPlan.model_validate(normalized_response)
            _validate_explicit_outcome_request(plan, request, frame)
            return plan, warnings
        except (LLMUnavailable, ValidationError, ValueError, KeyError, TypeError) as exc:
            warnings.append(f"LLM planning was unavailable or returned an invalid plan; deterministic planner used. Detail: {exc}")
    else:
        warnings.append("LLM is not configured; used deterministic local planning. No API key is needed for the statistics engine.")
    plan = _deterministic_plan(request, frame, dataset, provider_note="deterministic")
    return plan, warnings
