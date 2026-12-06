from __future__ import annotations
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multitest import multipletests
from spec_tac_tool.statistics.tests import execute_registered_test
from spec_tac_tool.statistics.multiplicity import adjust_family
from tests.helpers import make_plan
from spec_tac_tool.schemas.analysis_plan import HypothesisSpec


def test_welch_t_matches_scipy_reference():
    frame = pd.DataFrame({"group": ["A"] * 5 + ["B"] * 5,
                          "score": [1, 2, 3, 4, 6, 2, 3, 3, 5, 7]})
    plan = make_plan()
    result = execute_registered_test(frame, plan.hypotheses[0], plan)
    reference = stats.ttest_ind(frame.loc[frame.group == "A", "score"],
                                frame.loc[frame.group == "B", "score"], equal_var=False)
    assert abs(result.raw_p_value - reference.pvalue) < 1e-12
    assert result.effect_size.name == "hedges_g"
    assert result.confidence_interval is not None


def test_paired_t_and_duplicate_pair_group_validation():
    frame = pd.DataFrame({"id": [1, 1, 2, 2, 3, 3], "time": ["pre", "post"] * 3,
                          "score": [3, 4, 5, 7, 4, 6]})
    plan = make_plan()
    h = HypothesisSpec(hypothesis_id="H1", null_hypothesis="No change.", alternative_hypothesis="A change exists.",
                       outcome_column="score", method_id="paired_t_test", group_column="time",
                       group_a="pre", group_b="post", pair_id_column="id", family_id="F1")
    result = execute_registered_test(frame, h, plan)
    assert result.sample_sizes == {"complete_pairs": 3}
    duplicate = pd.concat([frame, frame.iloc[[0]]], ignore_index=True)
    try:
        execute_registered_test(duplicate, h, plan)
    except Exception as exc:
        assert "pair/group" in str(exc)
    else:
        raise AssertionError("Expected duplicate pair/group key to fail")


def test_mann_whitney_and_correlation():
    frame = pd.DataFrame({"group": ["A"] * 4 + ["B"] * 4,
                          "score": [1, 2, 3, 4, 7, 8, 9, 10],
                          "x": list(range(8)), "y": [1, 3, 2, 4, 5, 7, 6, 8]})
    plan = make_plan()
    h = plan.hypotheses[0].model_copy(update={"method_id": "mann_whitney_u"})
    result = execute_registered_test(frame, h, plan)
    assert 0 <= result.raw_p_value <= 1
    corr = h.model_copy(update={"method_id": "pearson_correlation", "outcome_column": "x",
                                "group_column": None, "group_a": None, "group_b": None,
                                "predictor_column": "y"})
    correlation_result = execute_registered_test(frame, corr, plan)
    assert correlation_result.effect_size.name == "pearson_r"
    assert correlation_result.confidence_interval is not None


def test_spearman_respects_directional_alternative_hypothesis():
    frame = pd.DataFrame({
        "x": [1, 2, 3, 4, 5, 6, 7, 8],
        "y": [1, 3, 2, 5, 4, 7, 6, 8],
    })
    plan = make_plan()

    for alternative in ("greater", "less"):
        hypothesis = plan.hypotheses[0].model_copy(update={
            "method_id": "spearman_correlation",
            "outcome_column": "x",
            "predictor_column": "y",
            "group_column": None,
            "group_a": None,
            "group_b": None,
            "alternative": alternative,
        })
        actual = execute_registered_test(frame, hypothesis, plan)
        expected = stats.spearmanr(frame["x"], frame["y"], alternative=alternative)

        assert abs(actual.raw_p_value - expected.pvalue) < 1e-12
        assert abs(actual.statistic - expected.statistic) < 1e-12

def test_chi_square_and_fisher_exact():
    frame = pd.DataFrame({"exposure": ["A"] * 10 + ["B"] * 10,
                          "outcome": ["yes"] * 8 + ["no"] * 2 + ["yes"] * 3 + ["no"] * 7})
    plan = make_plan()
    h = HypothesisSpec(hypothesis_id="H1", null_hypothesis="No association.", alternative_hypothesis="An association exists.",
                       outcome_column="outcome", method_id="chi_square", group_column="exposure", family_id="F1")
    result = execute_registered_test(frame, h, plan)
    assert result.effect_size.name == "cramers_v"
    fisher = h.model_copy(update={"method_id": "fisher_exact"})
    fisher_result = execute_registered_test(frame, fisher, plan)
    assert 0 <= fisher_result.raw_p_value <= 1


def test_fail_on_missing_data_policy_stops_test():
    frame = pd.DataFrame({"group": ["A", "A", "B", "B"], "score": [1.0, None, 3.0, 4.0]})
    plan = make_plan()
    plan.missing_data_policy = "fail_on_missing"
    try:
        execute_registered_test(frame, plan.hypotheses[0], plan)
    except Exception as exc:
        assert "fail_on_missing" in str(exc)
    else:
        raise AssertionError("Expected fail_on_missing policy to reject missing values")


def test_multiplicity_matches_statsmodels():
    pvalues = [0.01, 0.04, 0.2, 0.03]
    actual = adjust_family([(f"H{i}", p) for i, p in enumerate(pvalues)], "holm", 0.05)
    reject, adjusted, _, _ = multipletests(pvalues, alpha=0.05, method="holm")
    assert np.allclose([item.adjusted_p_value for item in actual], adjusted)
    assert [item.rejected for item in actual] == list(reject)
