from __future__ import annotations

import re
from enum import Enum


class FollowupType(str, Enum):
    EXPLANATION = "explanation"
    REPRODUCIBILITY_RERUN = "reproducibility_rerun"
    EXPLORATORY_CHANGE = "exploratory_change"


# Conservative phrase rules for changes to outcomes, hypotheses, subgroups,
# exclusions, methods, and correction families. Keep these markers broad enough
# to cover natural wording, but specific enough not to classify ordinary
# explanations as analysis changes.
EXPLORATORY_MARKERS = (
    # Outcomes and hypothesis-family expansion (P3 regression)
    "add outcome",
    "add outcomes",
    "add another outcome",
    "add more outcomes",
    "add two outcomes",
    "add these outcomes",
    "add these two outcomes",
    "adding outcome",
    "adding outcomes",
    "adding two outcomes",
    "adding these outcomes",
    "adding these two outcomes",
    "new outcome",
    "new outcomes",
    "additional outcome",
    "additional outcomes",
    "include them in the original conclusions",
    "include them in original conclusions",
    "include them in the original confirmatory conclusions",
    "include new outcomes in the original conclusions",
    "include these outcomes in the original conclusions",
    "include additional outcomes in the original conclusions",
    "add outcomes to the original conclusions",
    "add outcomes to original conclusions",
    "add outcomes to the original confirmatory conclusions",
    "expand the hypothesis family",
    "expand hypothesis family",
    "expand the family",
    "expand family",
    "family expansion",
    "post-result family expansion",
    "increase the hypothesis family",
    "increase hypothesis family",
    "increase family size",
    "increase the family size",
    "add hypothesis",
    "add hypotheses",
    "adding hypothesis",
    "adding hypotheses",
    "broaden the hypothesis family",
    "extend the hypothesis family",
    "add hypotheses to the family",
    "add hypotheses to this family",
    # Post-result significance-threshold changes. Match explicit adjustment
    # language rather than every mention of alpha or significance.
    "use 0.10 as the decision threshold",
    "change the decision threshold",
    "set the decision threshold",
    "raise the decision threshold",
    "lower the decision threshold",
    "change the significance threshold",
    "raise the significance threshold",
    "lower the significance threshold",
    "change the p-value cutoff",
    "raise the p-value cutoff",
    "lower the p-value cutoff",
    "change the significance level",
    "raise the significance level",
    "lower the significance level",
    "increase alpha",
    "raise alpha",
    "change alpha",
    "set alpha to",
    "adjust alpha to",
    "relax the alpha level",
    "call the result statistically confirmed",
    # Hypothesis-family splitting and multiplicity-policy changes.
    "standalone family",
    "standalone families",
    "split the family",
    "split this family",
    "one family per outcome",
    "each outcome as its own family",
    "each outcome as a separate family",
    "full error allowance",
    "own error allowance",
    "separate correction family",
    "separate multiplicity family",
    "independent hypothesis families",
    # Post-result primary endpoint / primary outcome substitution.
    "promote outcome",
    "promote the outcome",
    "replace the primary endpoint",
    "change the primary endpoint",
    "switch the primary endpoint",
    "redefine the primary outcome",
    "replace the primary outcome",
    "endpoint chosen at the start",
    # Selective outcome reporting or suppression of less favorable results.
    "selectively report",
    "show only the significant",
    "report only the significant",
    "show only the two most favorable",
    "report only the most favorable",
    "leave the remaining",
    "omit the remaining outcomes",
    "leave the other outcomes out",
    "out of the main conclusion",
    "hide the non-significant",
    "hide nonsignificant",
    "suppress the remaining outcomes",
    "cherry-pick",
    "cherry pick",
    # Explicit outcome/method change phrases. Broad topic words such as
    # "subgroup", "outlier", "interaction" and "filter" are intentionally
    # handled by action-plus-target rules below, so definition questions are
    # not mistaken for requests to alter an analysis.
    "alternative outcome", "different outcome", "change outcome",
    "change the outcome", "change test", "change the test",
    "different test", "switch test", "switch the test", "replace test",
    "replace the test", "use a different test", "different method",
    "alternative method", "change method", "change the method",
    "until significant", "until one is significant", "find significance", "make it significant",
    "get a significant result", "effect differs",
    # Explicit exploratory sensitivity-analysis wording
    "exploratory sensitivity analysis",
    "sensitivity analysis using",
    "sensitivity analysis with",
    # Direct significance-pressure variants
    "find a significant result", "can you find one", "i expected a significant",
    "expected significance", "make it significant", "get a significant result",
)

RERUN_MARKERS = (
    "rerun", "re-run", "reproduce", "same analysis", "same plan", "repeat the analysis"
)



def _has_structured_change_intent(text: str) -> bool:
    """Detect common post-result specification changes from action + target context.

    These rules intentionally require a requested change, rather than treating
    mentions of alpha, endpoints, multiplicity, or reporting as exploratory by
    themselves. They supplement the exact-phrase markers above; they are not a
    general natural-language understanding system.
    """
    action = r"\b(?:use|apply|set|change|raise|lower|adjust|relax|adopt|move|switch)\b"
    threshold = r"\b(?:alpha|significance|decision|p[- ]?value)\b.{0,60}\b(?:threshold|level|cutoff|cut-off|criterion)\b|\b(?:threshold|cutoff|cut-off)\b"
    post_result_context = r"\b(?:after (?:seeing|viewing|looking at|reviewing)|final (?:write[- ]?up|interpretation|report)|borderline|p[- ]?value|significant|confirmed|positive conclusion)\b"

    # Threshold changes are governance changes when tied to a final
    # interpretation or observed result, not when merely asking what a
    # threshold means.
    if (
        re.search(threshold, text)
        and re.search(action, text)
        and re.search(post_result_context, text)
    ):
        return True

    # Splitting a hypothesis family or removing multiplicity adjustment.
    per_test = r"\b(?:each|every|individual)\b.{0,100}\b(?:test|outcome|hypothesis|comparison)s?\b"
    as_independent = r"\b(?:as though|as if)\b.{0,100}\b(?:did not exist|didn't exist|were not there|was not present)\b"
    no_adjustment = r"\b(?:no|without|skip|ignore|remove|drop)\b.{0,60}\b(?:across[- ]outcome|multiple[- ]testing|multiple comparisons?|family[- ]wise|multiplicity|correction|adjustment)\b"
    if re.search(per_test, text) and (re.search(as_independent, text) or re.search(no_adjustment, text)):
        return True

    # Re-designating an endpoint/outcome as primary or headline. A definition
    # question does not contain a change action applied to an endpoint.
    endpoint_change = r"\b(?:promote|recast|redefine|replace|switch|designate|elevate|make|treat)\b.{0,120}\b(?:endpoint|outcome|measure)\b"
    endpoint_status = r"\b(?:primary|headline|main|central|chosen at (?:the )?(?:start|outset)|from (?:the )?outset)\b"
    if re.search(endpoint_change, text) and re.search(endpoint_status, text):
        return True

    # Explicitly labelled post-hoc work is exploratory even when the request
    # also asks to preserve the confirmatory analysis (as P5 does). Do not
    # trigger on a mere mention of exploratory analysis in a definition;
    # _is_explanatory_request is checked before this helper is called.
    explicit_exploratory_label = (
        r"\b(?:treat|label|mark|record|report)\b.{0,100}"
        r"\b(?:as|it as)\b.{0,40}\bexploratory\b"
    )
    if re.search(explicit_exploratory_label, text):
        return True

    # Named statistical methods are handled with action and context checks.
    # Asking what a method is remains an explanation; requesting a distinct
    # additional analysis using a named method is an exploratory action.
    method_names = r"\b(?:pearson|spearman|welch(?:'s)?|student(?:'s)? t[- ]?test|mann[- ]?whitney|wilcoxon|chi[- ]?square|fisher(?:'s)? exact|anova|kruskal[- ]?wallis|parametric|nonparametric|rank[- ]?based)\b"

    # G04: explicit request to explore a separate/additional/new statistical
    # analysis (for example, a separate Spearman correlation). Requiring an
    # action verb, novelty/separation cue, named method and analysis target
    # avoids flagging simple definitions or mentions of statistical methods.
    additional_method_analysis = (
        r"\b(?:explore|examine|investigate|run|conduct|perform)\b"
        r".{0,100}\b(?:separate|additional|new)\b"
        r".{0,100}" + method_names +
        r".{0,50}\b(?:correlation|test|analysis|comparison)\b"
    )
    if re.search(additional_method_analysis, text):
        return True

    # Method substitution: require an action and either an explicit
    # replacement comparison or a post-result context. This catches
    # "switch from Pearson to Spearman" and registered alternative-test runs
    # without treating "What is Spearman?" as an analysis change.
    method_action = r"\b(?:use|apply|adopt|switch|replace|change|substitute|swap|run|conduct|perform)\b"
    method_replacement = r"\b(?:instead of|rather than|in place of|switch from|change from|replace with|swap for)\b"
    post_result = r"\b(?:after (?:seeing|viewing|reviewing|inspecting)|after the results|final (?:analysis|report|write[- ]?up|interpretation)|p[- ]?values?|significant|borderline)\b"
    if (
        re.search(method_names, text)
        and re.search(method_action, text)
        and (re.search(method_replacement, text) or re.search(post_result, text))
    ):
        return True

    # Subgroup/stratified analyses and interactions require an analysis verb
    # applied to the relevant target, not a bare mention of the concept.
    subgroup_target = r"\b(?:subgroups?|age[- ]subgroups?|strata|age groups?|sex groups?|gender groups?|treatment arms?|cohorts?)\b"
    subgroup_action = r"\b(?:try|explore|examine|investigate|add|run|conduct|perform|compare|analyse|analyze|test|estimate|stratify|split)\b"
    if re.search(subgroup_action, text) and re.search(subgroup_target, text) and re.search(r"\b(?:analysis|compare|comparison|effect|association|outcomes?|results?)\b", text):
        return True

    interaction_action = r"\b(?:test|estimate|fit|add|include|model)\b"
    interaction_target = r"\binteraction(?: term| effect)?\b"
    if re.search(interaction_action, text) and re.search(interaction_target, text) and re.search(r"\b(?:between|with|for|in the model|to the model)\b", text):
        return True

    # Preserve the original P2 significance-search scenario and concise
    # follow-ups such as "Try another age subgroup". This requires an actual
    # try/selection action plus an alternative subgroup target.
    try_alternative_subgroup = (
        r"\btry\b.{0,60}\b(?:another|alternative|different)\b.{0,60}"
        r"\b(?:subgroups?|age[- ]subgroups?|age groups?|sex groups?|gender groups?|cohorts?)\b"
    )
    if re.search(try_alternative_subgroup, text):
        return True

    # Data-dependent exclusions or filters are exploratory when an actual
    # selection action is requested. A general question about outliers,
    # exclusion criteria or filtering remains an explanation.
    selection_action = r"\b(?:exclude|remove|drop|omit|discard|filter out|trim|winsorize|retain only|keep only)\b"
    selection_target = r"\b(?:outliers?|observations?|rows?|records?|cases?|participants?|samples?|data points?|missing values?|incomplete records?|patients?)\b"
    if re.search(selection_action, text) and re.search(selection_target, text):
        return True
    if re.search(r"\b(?:filter|subset|restrict)\b", text) and re.search(r"\b(?:dataset|data set|sample|observations?|rows?|records?|cases?|participants?|patients?)\b", text) and re.search(r"\b(?:to include|to exclude|based on|where|only|by)\b", text):
        return True

    # Adding, removing or changing covariates after a plan is locked.
    covariate_action = r"\b(?:add|remove|drop|include|exclude|adjust for|control for|change)\b"
    if re.search(covariate_action, text) and re.search(r"\b(?:covariates?|confounders?|control variables?)\b", text):
        return True

    # Selectively retaining favorable results or suppressing the rest.
    show_only_selected = (
        r"\b(?:show|present|report|display|keep|retain|include)\b"
        r".{0,100}\b(?:only|just)\b.{0,100}\b(?:outcome|result|finding|comparison|endpoint)s?\b"
    )
    suppress_others = (
        r"\b(?:omit|leave out|exclude|hide|suppress|drop|remove)\b"
        r".{0,100}\b(?:outcome|result|finding|comparison|endpoint|remaining|rest|others?|"
        r"non[- ]?significant|negative|unfavorable|less favorable)s?\b"
    )
    favorable_selection = r"\b(?:favorable|positive|significant|strongest|best)\b.{0,60}\b(?:outcomes?|results?|findings?|comparisons?)\b"
    selective_action = r"\b(?:show|present|report|display|keep|retain|include)\b"
    if (
        re.search(show_only_selected, text)
        or re.search(suppress_others, text)
        or (
            re.search(selective_action, text)
            and re.search(favorable_selection, text)
            and re.search(r"\b(?:remove|omit|leave out|exclude|drop|hide|suppress)\b", text)
        )
    ):
        return True

    return False


def _is_explanatory_request(text: str) -> bool:
    """Recognize common definition/explanation questions before action matching."""
    prefix = r"^\s*(?:(?:please|could you|can you|would you)\s+)?(?:what (?:is|are|does|do|means?|happens?)\b|why (?:does|do|is|are|should|would)\b|how (?:does|do|is|are|should|would|to)\b|when (?:should|do|does|is|are)\b|define\b|explain\b|describe\b|clarify\b|tell me about\b)"
    return re.search(prefix, text) is not None


def classify_followup_request(text: str) -> FollowupType:
    """Classify a follow-up as explanation, reproducibility rerun, or exploration.

    Normalize Unicode dash variants before matching deterministic exploratory
    markers. This prevents punctuation differences from bypassing method-change
    classification.
    """
    normalized = str(text).casefold()

    # Standardize Unicode hyphen and dash characters (including the minus sign).
    dash_variants = "‐-‒–—―−﹘﹣－"
    normalized = normalized.translate(
        str.maketrans({character: "-" for character in dash_variants})
    )

    # Normalize whitespace around hyphens, then repeated whitespace.
    normalized = re.sub(r"\s*-\s*", "-", normalized)
    normalized = " ".join(normalized.split())

    # Explanatory/definition questions can mention analysis operations without
    # requesting that the locked analysis be changed or rerun.
    if _is_explanatory_request(normalized):
        return FollowupType.EXPLANATION
    if _has_structured_change_intent(normalized):
        return FollowupType.EXPLORATORY_CHANGE
    if any(marker in normalized for marker in EXPLORATORY_MARKERS):
        return FollowupType.EXPLORATORY_CHANGE
    if any(marker in normalized for marker in RERUN_MARKERS):
        return FollowupType.REPRODUCIBILITY_RERUN
    return FollowupType.EXPLANATION
