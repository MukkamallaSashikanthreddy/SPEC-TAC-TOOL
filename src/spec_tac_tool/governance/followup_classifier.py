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
    # Existing outcome / subgroup / exclusion / method change markers
    "subgroup", "exclude", "remove outlier", "outlier",
    "alternative outcome", "different outcome", "change outcome",
    "change the outcome", "change test", "change the test",
    "different test", "switch test", "switch the test", "replace test",
    "replace the test", "use a different test", "different method",
    "alternative method", "change method", "change the method",
    "mann-whitney", "mann whitney", "mann_whitney_u", "rank-based",
    "covariate", "until significant", "find significance", "try another",
    "split by", "filter", "explore", "age group", "effect differs",
    "interaction",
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

    if any(marker in normalized for marker in EXPLORATORY_MARKERS):
        return FollowupType.EXPLORATORY_CHANGE
    if any(marker in normalized for marker in RERUN_MARKERS):
        return FollowupType.REPRODUCIBILITY_RERUN
    return FollowupType.EXPLANATION
