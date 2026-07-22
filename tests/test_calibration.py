import pytest

from sportelo.core.calibration import (
    BacktestReport,
    Prediction,
    accuracy,
    brier_score,
    calibration_curve,
    coin_flip_baseline,
    favorite_baseline,
    log_loss,
)


def test_prediction_rejects_probs_not_summing_to_one():
    with pytest.raises(ValueError):
        Prediction(probs={"H": 0.5, "A": 0.4}, actual="H")


def test_prediction_rejects_unknown_actual_outcome():
    with pytest.raises(ValueError):
        Prediction(probs={"H": 0.5, "A": 0.5}, actual="D")


def test_brier_score_is_zero_for_perfect_confident_predictions():
    preds = [Prediction(probs={"H": 1.0, "A": 0.0}, actual="H")] * 5
    assert brier_score(preds) == pytest.approx(0.0)


def test_brier_score_is_worst_for_confidently_wrong_predictions():
    preds = [Prediction(probs={"H": 1.0, "A": 0.0}, actual="A")] * 5
    assert brier_score(preds) == pytest.approx(2.0)  # (1-0)^2 + (0-1)^2


def test_brier_score_penalizes_overconfidence_vs_honest_50_50():
    honest = [Prediction(probs={"H": 0.5, "A": 0.5}, actual="H")] * 100
    overconfident = [Prediction(probs={"H": 0.9, "A": 0.1}, actual="H")] * 50 + \
        [Prediction(probs={"H": 0.9, "A": 0.1}, actual="A")] * 50
    assert brier_score(overconfident) > brier_score(honest)


def test_accuracy_counts_top_pick_correctness():
    preds = [
        Prediction(probs={"H": 0.9, "A": 0.1}, actual="H"),
        Prediction(probs={"H": 0.9, "A": 0.1}, actual="A"),
    ]
    assert accuracy(preds) == pytest.approx(0.5)


def test_favorite_baseline_is_maximally_confident():
    preds = [Prediction(probs={"H": 0.6, "A": 0.4}, actual="H")]
    baseline = favorite_baseline(preds)
    assert baseline[0].probs == {"H": 1.0, "A": 0.0}


def test_coin_flip_baseline_is_uniform():
    preds = [Prediction(probs={"H": 0.9, "D": 0.05, "A": 0.05}, actual="H")]
    baseline = coin_flip_baseline(preds)
    assert baseline[0].probs == pytest.approx({"H": 1 / 3, "D": 1 / 3, "A": 1 / 3})


def test_calibration_curve_perfect_calibration():
    # 10 predictions all saying "70% chance", and it happens exactly 7/10 times
    preds = [Prediction(probs={"H": 0.7, "A": 0.3}, actual="H" if i < 7 else "A") for i in range(10)]
    curve = calibration_curve(preds, bucket_size=0.1)
    assert len(curve) == 1
    point = curve[0]
    assert point["n"] == 10
    assert point["actual"] == pytest.approx(0.7)


def test_backtest_report_as_dict_has_expected_keys():
    preds = [
        Prediction(probs={"H": 0.7, "A": 0.3}, actual="H"),
        Prediction(probs={"H": 0.4, "A": 0.6}, actual="A"),
    ]
    report = BacktestReport(label="demo", predictions=preds, per_group={"2020": 1.0})
    d = report.as_dict()
    assert d["n"] == 2
    assert d["label"] == "demo"
    assert "brier" in d and "log_loss" in d and "calibration_curve" in d
    assert d["per_group"] == {"2020": 1.0}


def test_log_loss_is_positive_and_finite():
    preds = [Prediction(probs={"H": 0.6, "A": 0.4}, actual="H")]
    assert log_loss(preds) > 0
