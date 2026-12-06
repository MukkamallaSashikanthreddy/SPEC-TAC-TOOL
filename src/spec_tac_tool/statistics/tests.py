from __future__ import annotations
import math
import numpy as np
import pandas as pd
from scipy import stats
from spec_tac_tool.schemas.analysis_plan import HypothesisSpec
from spec_tac_tool.schemas.results import StatisticalResult, EffectSize, ConfidenceInterval
from spec_tac_tool import __version__
from .effect_sizes import hedges_g, cramers_v


class StatisticalExecutionError(ValueError):
    pass


def _numeric(series: pd.Series, label: str) -> np.ndarray:
    values = pd.to_numeric(series, errors="coerce").dropna().to_numpy(dtype=float)
    values = values[np.isfinite(values)]
    if len(values) < 2:
        raise StatisticalExecutionError(f"{label} needs at least two finite observations; found {len(values)}.")
    return values


def _interval(lower: float, upper: float, parameter: str, method: str) -> ConfidenceInterval:
    return ConfidenceInterval(lower=float(lower), upper=float(upper), parameter=parameter, method=method)


def _base(h: HypothesisSpec, plan, *, method: str, statistic: float, p_value: float, sizes: dict, df=None,
          effect=None, ci=None, warnings=None) -> StatisticalResult:
    return StatisticalResult(
        hypothesis_id=h.hypothesis_id, method_id=method, statistic=float(statistic),
        degrees_of_freedom=float(df) if df is not None and np.isfinite(df) else None,
        raw_p_value=float(min(1.0, max(0.0, p_value))), sample_sizes=sizes,
        effect_size=effect, confidence_interval=ci, warnings=warnings or [],
        dataset_sha256=plan.dataset_sha256, plan_id=plan.plan_id, plan_version=plan.version,
    )


def run_welch_t(frame: pd.DataFrame, h: HypothesisSpec, plan) -> StatisticalResult:
    a_mask = frame[h.group_column].astype(str) == str(h.group_a)
    b_mask = frame[h.group_column].astype(str) == str(h.group_b)
    a, b = _numeric(frame.loc[a_mask, h.outcome_column], str(h.group_a)), _numeric(frame.loc[b_mask, h.outcome_column], str(h.group_b))
    test = stats.ttest_ind(a, b, equal_var=False, alternative=h.alternative)
    df = float(test.df)
    mean_diff = float(np.mean(a) - np.mean(b))
    se = math.sqrt(float(np.var(a, ddof=1)) / len(a) + float(np.var(b, ddof=1)) / len(b))
    critical = stats.t.ppf(0.975, df)
    ci = _interval(mean_diff - critical * se, mean_diff + critical * se, "mean_difference_A_minus_B", "Welch-Satterthwaite t interval")
    return _base(h, plan, method="welch_t_test", statistic=test.statistic, p_value=test.pvalue,
                 sizes={str(h.group_a): len(a), str(h.group_b): len(b)}, df=df,
                 effect=EffectSize(name="hedges_g", value=hedges_g(a, b), interpretation_note="Small-sample corrected standardized mean difference; pooled SD used for effect-size scaling."), ci=ci)


def run_paired_t(frame: pd.DataFrame, h: HypothesisSpec, plan) -> StatisticalResult:
    subset = frame.loc[frame[h.group_column].astype(str).isin([str(h.group_a), str(h.group_b)]), [h.pair_id_column, h.group_column, h.outcome_column]].copy()
    subset[h.group_column] = subset[h.group_column].astype(str)
    subset[h.outcome_column] = pd.to_numeric(subset[h.outcome_column], errors="coerce")
    duplicated_mask = subset.duplicated([h.pair_id_column, h.group_column], keep=False)
    if duplicated_mask.any():
        duplicated = subset.loc[duplicated_mask, h.pair_id_column].astype(str).unique().tolist()[:5]
        raise StatisticalExecutionError(f"Each pair ID must have at most one row per group. Duplicate pair/group keys include: {duplicated}")
    wide = subset.pivot(index=h.pair_id_column, columns=h.group_column, values=h.outcome_column)
    if str(h.group_a) not in wide.columns or str(h.group_b) not in wide.columns:
        raise StatisticalExecutionError("Both paired group levels must be present.")
    wide = wide[[h.group_a, h.group_b]].dropna()
    a = wide[h.group_a].to_numpy(dtype=float)
    b = wide[h.group_b].to_numpy(dtype=float)
    if len(a) < 2:
        raise StatisticalExecutionError("Paired t-test requires at least two complete pairs.")
    diff = a - b
    test = stats.ttest_rel(a, b, alternative=h.alternative)
    df = len(diff) - 1
    mean_diff = float(np.mean(diff))
    se = float(stats.sem(diff))
    critical = stats.t.ppf(0.975, df)
    ci = _interval(mean_diff - critical * se, mean_diff + critical * se, "paired_mean_difference_A_minus_B", "Paired t interval")
    sd = float(np.std(diff, ddof=1))
    dz = mean_diff / sd if sd > 0 else (0.0 if mean_diff == 0 else None)
    return _base(h, plan, method="paired_t_test", statistic=test.statistic, p_value=test.pvalue,
                 sizes={"complete_pairs": len(diff)}, df=df,
                 effect=EffectSize(name="cohens_dz", value=dz, interpretation_note="Mean paired difference divided by SD of paired differences."), ci=ci)


def run_mann_whitney(frame: pd.DataFrame, h: HypothesisSpec, plan) -> StatisticalResult:
    a = _numeric(frame.loc[frame[h.group_column].astype(str) == str(h.group_a), h.outcome_column], str(h.group_a))
    b = _numeric(frame.loc[frame[h.group_column].astype(str) == str(h.group_b), h.outcome_column], str(h.group_b))
    test = stats.mannwhitneyu(a, b, alternative=h.alternative, method="auto")
    rb = 2 * float(test.statistic) / (len(a) * len(b)) - 1
    return _base(h, plan, method="mann_whitney_u", statistic=test.statistic, p_value=test.pvalue,
                 sizes={str(h.group_a): len(a), str(h.group_b): len(b)},
                 effect=EffectSize(name="rank_biserial_correlation", value=rb,
                                   interpretation_note="Positive values indicate larger ranks in group A; this is not automatically a median difference."),
                 warnings=["Mann–Whitney U is not automatically a test of medians unless distribution-shape conditions hold."])


def run_chi_square(frame: pd.DataFrame, h: HypothesisSpec, plan, fisher: bool = False) -> StatisticalResult:
    data = frame[[h.outcome_column, h.group_column]].dropna()
    table = pd.crosstab(data[h.outcome_column], data[h.group_column])
    if table.shape[0] < 2 or table.shape[1] < 2:
        raise StatisticalExecutionError("Categorical association requires at least a 2x2 contingency table after dropping missing rows.")
    warnings = []
    if fisher:
        if table.shape != (2, 2):
            raise StatisticalExecutionError("Fisher exact test in this MVP supports 2x2 tables only.")
        test = stats.fisher_exact(table.to_numpy(), alternative=h.alternative)
        odds_ratio = float(test.statistic)
        effect = EffectSize(name="odds_ratio", value=odds_ratio if np.isfinite(odds_ratio) else None,
                            interpretation_note="Odds ratio for the 2x2 table; an infinite value indicates a zero cell.")
        statistic = float(test.statistic)
        p_value = float(test.pvalue)
        method = "fisher_exact"
    else:
        test = stats.chi2_contingency(table, correction=False)
        statistic, p_value = float(test.statistic), float(test.pvalue)
        effect = EffectSize(name="cramers_v", value=cramers_v(table), interpretation_note="Bias-uncorrected Cramér's V.")
        method = "chi_square"
        if (np.asarray(test.expected_freq) < 5).any():
            warnings.append("Some expected cell counts are below 5; consider a design-appropriate exact method.")
    return _base(h, plan, method=method, statistic=statistic, p_value=p_value,
                 sizes={"rows": int(table.to_numpy().sum()), "categories": int(table.shape[0] * table.shape[1])}, effect=effect, warnings=warnings)


def run_correlation(frame: pd.DataFrame, h: HypothesisSpec, plan, *, spearman: bool = False) -> StatisticalResult:
    data = frame[[h.outcome_column, h.predictor_column]].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
    if len(data) < 3:
        raise StatisticalExecutionError("Correlation requires at least three complete paired observations.")
    if data.nunique().min() < 2:
        raise StatisticalExecutionError("Correlation is undefined for a constant variable.")
    test = stats.spearmanr(data[h.outcome_column], data[h.predictor_column], alternative=h.alternative) if spearman else stats.pearsonr(data[h.outcome_column], data[h.predictor_column], alternative=h.alternative)
    coefficient = float(test.statistic)
    ci = None
    if not spearman and len(data) > 3 and abs(coefficient) < 1:
        z = np.arctanh(coefficient)
        margin = stats.norm.ppf(0.975) / math.sqrt(len(data) - 3)
        ci = _interval(np.tanh(z - margin), np.tanh(z + margin), "pearson_r", "Fisher z interval")
    return _base(h, plan, method="spearman_correlation" if spearman else "pearson_correlation",
                 statistic=coefficient, p_value=float(test.pvalue), sizes={"complete_pairs": len(data)},
                 effect=EffectSize(name="spearman_rho" if spearman else "pearson_r", value=coefficient), ci=ci,
                 warnings=["Spearman correlation confidence intervals are not included in this MVP."] if spearman else [])


REGISTRY = {
    "welch_t_test": run_welch_t,
    "paired_t_test": run_paired_t,
    "mann_whitney_u": run_mann_whitney,
    "chi_square": lambda frame, h, p: run_chi_square(frame, h, p, fisher=False),
    "fisher_exact": lambda frame, h, p: run_chi_square(frame, h, p, fisher=True),
    "pearson_correlation": lambda frame, h, p: run_correlation(frame, h, p, spearman=False),
    "spearman_correlation": lambda frame, h, p: run_correlation(frame, h, p, spearman=True),
}


def execute_registered_test(frame: pd.DataFrame, hypothesis: HypothesisSpec, plan):
    method = hypothesis.method_id
    if method not in REGISTRY:
        raise StatisticalExecutionError(f"Method is not in the allow-listed registry: {method}")
    if plan.missing_data_policy == "fail_on_missing":
        required = [hypothesis.outcome_column]
        if hypothesis.group_column:
            required.append(hypothesis.group_column)
        if hypothesis.pair_id_column:
            required.append(hypothesis.pair_id_column)
        if hypothesis.predictor_column:
            required.append(hypothesis.predictor_column)
        missing_columns = [column for column in required if column not in frame.columns]
        if missing_columns:
            raise StatisticalExecutionError(f"Required column(s) not found: {missing_columns}")
        missing_counts = {column: int(frame[column].isna().sum()) for column in required if frame[column].isna().any()}
        if missing_counts:
            raise StatisticalExecutionError(f"Plan missing-data policy is fail_on_missing, but missing values were found: {missing_counts}")
    return REGISTRY[method](frame, hypothesis, plan)
