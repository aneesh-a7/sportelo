import pytest

from sportelo.core.elo import EloConfig, EloEngine, expected, margin_of_victory_multiplier


def test_expected_is_half_for_equal_ratings():
    assert expected(1500, 1500) == pytest.approx(0.5)


def test_expected_favors_higher_rating():
    assert expected(1600, 1400) > 0.5
    assert expected(1400, 1600) < 0.5


def test_expected_symmetric():
    assert expected(1600, 1400) == pytest.approx(1 - expected(1400, 1600))


def test_update_moves_winner_up_and_loser_down():
    engine = EloEngine(EloConfig(k_factor=32))
    before_home = engine.rating("Home")
    before_away = engine.rating("Away")
    engine.update("Home", "Away", 2, 0)
    assert engine.rating("Home") > before_home
    assert engine.rating("Away") < before_away


def test_draw_between_equal_teams_is_a_no_op():
    engine = EloEngine(EloConfig(k_factor=32))
    engine.update("A", "B", 1, 1)
    assert engine.rating("A") == pytest.approx(1500.0)
    assert engine.rating("B") == pytest.approx(1500.0)


def test_zero_sum_rating_transfer():
    engine = EloEngine(EloConfig(k_factor=32, home_advantage=0))
    engine.update("A", "B", 3, 1)
    delta_a = engine.rating("A") - 1500.0
    delta_b = engine.rating("B") - 1500.0
    assert delta_a == pytest.approx(-delta_b)


def test_home_advantage_helps_home_side_win_expectation():
    neutral_engine = EloEngine(EloConfig(home_advantage=100))
    assert neutral_engine.expected("A", "B", neutral=True) == pytest.approx(0.5)
    assert neutral_engine.expected("A", "B", neutral=False) > 0.5


def test_k_overrides_scale_rating_change():
    low_k = EloEngine(EloConfig(k_factor=10))
    high_k = EloEngine(EloConfig(k_factor=10, k_overrides={"final": 60}))
    low_k.update("A", "B", 1, 0, category="final")
    high_k.update("A", "B", 1, 0, category="final")
    assert (high_k.rating("A") - 1500.0) > (low_k.rating("A") - 1500.0)


def test_k_fallback_used_only_when_category_not_in_overrides():
    config = EloConfig(k_factor=10, k_overrides={"final": 60}, k_fallback=lambda c: 99)
    assert config.k_for("final") == 60
    assert config.k_for("random qualifier") == 99
    assert config.k_for(None) == 10


def test_mov_multiplier_scales_rating_change_with_margin():
    close = EloEngine(EloConfig(k_factor=20, mov_multiplier=margin_of_victory_multiplier([(0, 1.0), (2, 1.5), (3, 1.75)])))
    blowout = EloEngine(EloConfig(k_factor=20, mov_multiplier=margin_of_victory_multiplier([(0, 1.0), (2, 1.5), (3, 1.75)])))
    close.update("A", "B", 1, 0)
    blowout.update("A", "B", 4, 0)
    assert (blowout.rating("A") - 1500.0) > (close.rating("A") - 1500.0)


def test_soccer_mov_curve_matches_known_breakpoints():
    mov = margin_of_victory_multiplier([(0, 1.0), (2, 1.5), (3, 1.75)])
    assert mov(0) == pytest.approx(1.0)
    assert mov(1) == pytest.approx(1.0)
    assert mov(2) == pytest.approx(1.5)
    assert mov(3) == pytest.approx(1.75)
    assert mov(4) == pytest.approx(1.875)
    assert mov(11) == pytest.approx(1.75 + 8 / 8.0)


def test_regress_to_mean_pulls_toward_base():
    engine = EloEngine(EloConfig(base_rating=1500))
    engine.ratings["A"] = 1800.0
    engine.regress_to_mean(0.25)
    assert engine.rating("A") == pytest.approx(1800.0 - 0.25 * 300.0)


def test_regress_to_mean_rejects_out_of_range_weight():
    engine = EloEngine()
    with pytest.raises(ValueError):
        engine.regress_to_mean(1.5)


def test_snapshot_is_a_detached_copy():
    engine = EloEngine()
    engine.update("A", "B", 1, 0)
    snap = engine.snapshot()
    engine.update("A", "B", 1, 0)
    assert snap["A"] != engine.rating("A")
