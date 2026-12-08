import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import forecaster as f

DAYS = pd.bdate_range("1998-01-01", "2024-12-31")


def make_prices(start, growth=1.0004, seed=0):
    idx = DAYS[DAYS >= pd.Timestamp(start)]
    noise = np.random.default_rng(seed).normal(0, 0.008, len(idx))
    return pd.Series(100 * np.cumprod(growth + noise), index=idx)


@pytest.fixture
def fake_data(monkeypatch):
    data = {
        "AAA": make_prices("1998-01-01", seed=1),
        "BBB": make_prices("1998-01-01", 1.0002, seed=2),
        "NEW": make_prices("2010-01-04", seed=3),
        "^IDX": make_prices("1998-01-01", seed=4),
    }
    monkeypatch.setattr(f, "fetch_prices", lambda s: data[s] if s in data else (_ for _ in ()).throw(f.DataError("none")))
    monkeypatch.setitem(f.PROXIES, "NEW", ["^IDX"])
    monkeypatch.setitem(f.PROXIES, "NEW2", [])
    monkeypatch.setattr(f, "currency_of", lambda s: "USD")
    return data


def test_parse_duration():
    assert f.parse_duration("10y") == 120
    assert f.parse_duration("10 years") == 120
    assert f.parse_duration("18 months") == 18
    assert f.parse_duration("5 years 6 months") == 66
    assert f.parse_duration("2y6m") == 30
    assert f.parse_duration("1.5 years") == 18
    for bad in ["", "10", "abc", "0 months"]:
        with pytest.raises(f.DataError):
            f.parse_duration(bad)


def test_weights_must_total_100(fake_data):
    with pytest.raises(f.DataError, match="100"):
        f.run({"AAA": 60, "BBB": 30}, 12, start=(2000, 1))
    with pytest.raises(f.DataError):
        f.run({}, 12, start=(2000, 1))


def test_backtest_single_asset_matches_prices(fake_data):
    res = f.run({"AAA": 100}, 24, start=(2000, 3))
    p = fake_data["AAA"]
    expected = 10000 * p[:"2002-02-28"].iloc[-1] / p[:"2000-02-29"].iloc[-1]
    assert res.mode == "backtest"
    assert res.summary["median"] == pytest.approx(expected, rel=1e-9)
    assert res.timeline.index[0] == pd.Timestamp("2000-03-31")
    assert len(res.timeline) == 24


def test_backtest_two_assets_monthly_rebalance(fake_data):
    res = f.run({"AAA": 50, "BBB": 50}, 12, start=(2001, 1), rebalance="monthly")
    m = f._monthly_returns(pd.DataFrame({"AAA": fake_data["AAA"], "BBB": fake_data["BBB"]}))
    w = m.loc["2001-01-31":"2001-12-31"]
    expected = 10000 * np.prod(1 + w.mean(axis=1))
    assert res.summary["median"] == pytest.approx(expected, rel=1e-9)
    assert set(res.assets["Ticker"]) == {"AAA", "BBB", "PORTFOLIO"}
    assert "Max drawdown period" in res.assets.columns
    assert res.summary["max_dd_period"] is None or " – " in res.summary["max_dd_period"]


def test_contributions_counted(fake_data):
    res = f.run({"AAA": 100}, 12, start=(2000, 1), monthly=100)
    assert res.summary["invested"] == 10000 + 100 * 11
    assert res.timeline["Invested"].iloc[-1] == 11100


def test_biweekly_equals_monthly_equivalent(fake_data):
    a = f.run({"AAA": 100}, 24, start=(2000, 1), biweekly=100)
    b = f.run({"AAA": 100}, 24, start=(2000, 1), monthly=100 * 26 / 12)
    assert a.summary["median"] == pytest.approx(b.summary["median"])
    assert a.summary["invested"] == pytest.approx(10000 + 100 * 26 / 12 * 23)
    with pytest.raises(f.DataError):
        f.run({"AAA": 100}, 12, start=(2000, 1), biweekly=-5)


def test_mixed_currencies_require_base(fake_data, monkeypatch):
    monkeypatch.setattr(f, "currency_of", lambda s: "INR" if s == "BBB" else "USD")
    with pytest.raises(f.DataError, match="different currencies"):
        f.run({"AAA": 50, "BBB": 50}, 12, start=(2000, 1))


def test_currency_conversion_changes_returns(fake_data, monkeypatch):
    fake_data["INRUSD=X"] = make_prices("1998-01-01", 1.0, seed=9)
    monkeypatch.setattr(f, "currency_of", lambda s: "INR" if s == "BBB" else "USD")
    res = f.run({"AAA": 50, "BBB": 50}, 12, start=(2000, 1), base_currency="USD")
    assert res.currency == "USD"
    assert any("converted to USD" in n for n in res.notes)


def test_market_suffix_resolution(fake_data):
    fake_data["XYZ.NS"] = make_prices("1998-01-01", seed=5)
    assert f.resolve_symbol("XYZ", ".NS") == "XYZ.NS"
    assert f.resolve_symbol("AAA", ".NS") == "AAA"  # falls back to the plain ticker
    assert f.resolve_symbol("XYZ.NS", ".L") == "XYZ.NS"


def test_proxy_splice_before_inception(fake_data):
    res = f.run({"NEW": 100}, 24, start=(2005, 1))
    assert any("^IDX" in n and "dividends" in n for n in res.notes)


def test_before_inception_without_proxy_errors(fake_data, monkeypatch):
    monkeypatch.setitem(f.PROXIES, "NEW", [])
    with pytest.raises(f.DataError, match="began trading on Jan 04, 2010"):
        f.run({"NEW": 100}, 24, start=(2005, 1))


def test_window_beyond_data_errors(fake_data):
    with pytest.raises(f.DataError, match="Data only runs through"):
        f.run({"AAA": 100}, 120, start=(2020, 1))


def test_forecast_shape_and_order(fake_data):
    res = f.run({"AAA": 70, "BBB": 30}, 36, history_years=15, n_sims=300, seed=0,
                today=pd.Timestamp("2024-12-31"), monthly=100)
    s = res.summary
    assert res.mode == "forecast"
    assert s["p10"] <= s["median"] <= s["p90"]
    assert list(res.timeline.columns[:3]) == ["Pessimistic (P10)", "Median", "Optimistic (P90)"]
    assert len(res.timeline) == 36


def test_forecast_uses_proxy_for_young_etf(fake_data):
    res = f.run({"NEW": 100}, 12, history_years=20, n_sims=100, seed=0,
                today=pd.Timestamp("2024-12-31"))
    assert any("^IDX" in n for n in res.notes)


def test_assumed_return_compounds_and_orders_cases():
    res = f.run_assumed(120, 6, 10, initial=10000, today=pd.Timestamp("2024-12-31"))
    s = res.summary
    assert s["p10"] == pytest.approx(10000 * 1.06**10, rel=1e-9)
    assert s["p90"] == pytest.approx(10000 * 1.10**10, rel=1e-9)
    assert s["p10"] < s["median"] < s["p90"]
    assert s["ann_pct"] == 8 and res.mode == "assumed"
    assert list(res.timeline.columns)[-1] == "Invested" and len(res.timeline) == 120


def test_assumed_return_contributions_and_swapped_range():
    a = f.run_assumed(24, 10, 6, initial=1000, monthly=100)
    b = f.run_assumed(24, 6, 10, initial=1000, monthly=50, biweekly=0)
    assert a.summary["invested"] == 1000 + 100 * 23
    assert a.summary["p10"] < a.summary["p90"]
    assert b.summary["invested"] == 1000 + 50 * 23
    with pytest.raises(f.DataError):
        f.run_assumed(0, 5, 8)


def test_rolling_windows_match_backtest_and_order(fake_data):
    res = f.run_rolling({"AAA": 60, "BBB": 40}, 24, 10000, 100)
    assert res.mode == "rolling"
    s = res.summary
    assert s["worst"] <= s["median"] <= s["best"]
    assert len(res.timeline) == s["windows"]
    assert 0.0 <= s["prob_loss"] <= 1.0
    first = res.timeline.index[0]
    bt = f.run({"AAA": 60, "BBB": 40}, 24, start=(first.year, first.month), initial=10000, monthly=100)
    assert res.timeline["Final value"].iloc[0] == pytest.approx(bt.summary["median"], rel=1e-9)
    worst = res.assets.set_index("Case").loc["Worst"]
    assert worst["Final value"] == pytest.approx(res.timeline["Final value"].min())
    assert " – " in worst["Window"]


def test_dip_rule_deterministic_fixed_amount():
    # +0%, -20%, +0%, +10%: 100 in, one top-up of 50 at the start of month 3 (after the drop)
    R = np.array([0.0, -0.20, 0.0, 0.10]).reshape(1, 4, 1)
    w = np.array([1.0])
    rule = f.dip_rule(10, 50)
    vals, c = f.evaluate(R, w, 100, 0, "none", rule, return_contrib=True)
    assert c[0].tolist() == [100, 0, 50, 0]
    assert vals[0].tolist() == pytest.approx([100, 80, 130, 143])
    # no rule -> identical to the plain engine
    assert f.evaluate(R, w, 100, 0, "none")[0].tolist() == pytest.approx([100, 80, 80, 88])


def test_dip_rule_once_vs_repeat_and_percent():
    R = np.array([0.0, -0.20, 0.0, 0.0, 0.0]).reshape(1, 5, 1)
    w = np.array([1.0])
    _, once = f.evaluate(R, w, 100, 0, "none", f.dip_rule(10, 10, once=True), return_contrib=True)
    _, rep = f.evaluate(R, w, 100, 0, "none", f.dip_rule(10, 10, once=False), return_contrib=True)
    assert once.sum() == 110 and rep.sum() == 130
    _, pct = f.evaluate(R, w, 100, 0, "none", f.dip_rule(10, 10, is_pct=True), return_contrib=True)
    assert pct[0, 2] == pytest.approx(8.0)  # 10% of the 80 portfolio


def test_dip_rule_biweekly_scales_repeat_topups(fake_data):
    rule = f.dip_rule(5, 100, once=False)
    kw = dict(start=(2000, 1), initial=10000, rebalance="annual")
    mon = f.run({"AAA": 100}, 60, monthly=100, dip=rule, **kw)
    bi = f.run({"AAA": 100}, 60, biweekly=100 * 12 / 26, dip=rule, **kw)
    # same regular money; biweekly repeat top-ups run 26/12 times as often per month
    assert bi.summary["invested"] - bi.summary["base_invested"] == pytest.approx(
        (mon.summary["invested"] - mon.summary["base_invested"]) * 26 / 12, rel=0.05)
    assert f.NO_DIP in bi.timeline.columns
    once = f.run({"AAA": 100}, 60, biweekly=100 * 12 / 26, dip=f.dip_rule(5, 100, once=True), **kw)
    assert once.summary["dip_extra"] <= bi.summary["dip_extra"]


def test_dip_rule_validation_and_run_summary(fake_data):
    with pytest.raises(f.DataError):
        f.dip_rule(0, 100)
    with pytest.raises(f.DataError):
        f.dip_rule(10, 0)
    rule = f.dip_rule(5, 200, once=False)
    bt = f.run({"AAA": 60, "BBB": 40}, 60, start=(2000, 1), initial=10000, monthly=100, dip=rule)
    s = bt.summary
    assert s["invested"] == pytest.approx(10000 + 100 * 59 + s["dip_extra"])
    assert s["dip_extra"] >= 0 and "base_median" in s
    assert bt.timeline["Invested"].iloc[-1] == pytest.approx(s["invested"])
    fc = f.run({"AAA": 100}, 36, initial=10000, monthly=100, n_sims=300, seed=1, dip=rule)
    assert fc.summary["invested"] >= 10000 + 100 * 35


def test_rolling_extends_young_etf_with_proxy_and_checks_length(fake_data):
    res = f.run_rolling({"NEW": 100}, 12)
    assert res.timeline.index[0] < pd.Timestamp("2009-01-01")
    with pytest.raises(f.DataError, match="shorter"):
        f.run_rolling({"AAA": 100}, 12 * 40)
