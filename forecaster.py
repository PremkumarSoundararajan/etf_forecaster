"""Portfolio forecaster / historical backtester for ETFs.

Two modes:
  * Backtest  - replay a real historical window (e.g. 10 years from Jan 2000).
  * Forecast  - Monte Carlo from today, bootstrapping historical monthly returns.

If an ETF did not exist yet at the requested start, an older fund or index that
tracks the same market is spliced in (see PROXIES). If none is available, a
DataError says when the ETF began so the user can adjust start/duration.
"""
from __future__ import annotations

import argparse
import re
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
import pandas as pd

TRADING_DAYS_PER_MONTH = 21

# Ordered by preference. Symbols starting with ^ are price indexes (no dividends).
PROXIES: dict[str, list[str]] = {
    "SPY": ["VFINX", "^GSPC"],
    "VOO": ["SPY", "VFINX", "^GSPC"],
    "IVV": ["SPY", "VFINX", "^GSPC"],
    "SPLG": ["SPY", "VFINX", "^GSPC"],
    "QQQ": ["^NDX"],
    "QQQM": ["QQQ", "^NDX"],
    "DIA": ["^DJI"],
    "IWM": ["NAESX", "^RUT"],
    "VTI": ["VTSMX", "^W5000"],
    "ITOT": ["VTSMX", "^W5000"],
    "SCHB": ["VTSMX", "^W5000"],
    "VB": ["NAESX"],
    "VTV": ["VIVAX"],
    "VUG": ["VIGRX"],
    "VGT": ["VITAX"],
    "VNQ": ["VGSIX"],
    "VEA": ["VTMGX"],
    "VWO": ["VEIEX"],
    "VXUS": ["VGTSX"],
    "BND": ["VBMFX"],
    "AGG": ["VBMFX"],
    # Money-market funds hold a flat $1 price on Yahoo (income isn't in the price), so
    # T-bill / short-Treasury funds stand in as the cash-like history.
    "SPAXX": ["BIL", "VFISX"],
    "FDRXX": ["BIL", "VFISX"],
    "SPRXX": ["BIL", "VFISX"],
    "VMFXX": ["BIL", "VFISX"],
    "SWVXX": ["BIL", "VFISX"],
}


NO_DIP = "Without dip buying"


class DataError(ValueError):
    """User-facing problem with the requested portfolio, dates or data."""


CURRENCY_ALIASES = {"GBp": "GBP", "GBX": "GBP", "ZAc": "ZAR", "ILA": "ILS"}


@lru_cache(maxsize=256)
def currency_of(symbol: str) -> str | None:
    try:
        import yfinance as yf

        cur = yf.Ticker(symbol).get_history_metadata().get("currency")
    except Exception:
        return None
    return CURRENCY_ALIASES.get(cur, cur)


def resolve_symbol(ticker: str, suffix: str) -> str:
    """Append a market suffix (e.g. '.NS') to bare tickers; fall back to the plain ticker."""
    if not suffix or any(c in ticker for c in ".^=-"):
        return ticker
    try:
        fetch_prices(ticker + suffix)
        return ticker + suffix
    except Exception:
        return ticker


# ----------------------------------------------------------------- parsing
_DUR = re.compile(r"(\d+(?:\.\d+)?)\s*(years?|yrs?|y|months?|mos?|m)(?![a-z])", re.I)


def parse_duration(text: str) -> int:
    """'10y', '5 years 6 months', '18 months', '2y6m' -> total months."""
    text = text.strip()
    parts = _DUR.findall(text)
    leftover = re.sub(r"\band\b|,", "", _DUR.sub("", text)).strip()
    if not parts or leftover:
        raise DataError("Enter a duration like '10 years', '18 months' or '5 years 6 months'.")
    months = 0.0
    for num, unit in parts:
        months += float(num) * (12 if unit.lower().startswith("y") else 1)
    months = int(round(months))
    if months < 1:
        raise DataError("Duration must be at least 1 month.")
    return months


# -------------------------------------------------------------------- data
@lru_cache(maxsize=128)
def fetch_prices(symbol: str) -> pd.Series:
    """Full daily adjusted-close history for a symbol."""
    import yfinance as yf

    df = yf.download(symbol, period="max", auto_adjust=True, progress=False)
    if df is None or df.empty:
        raise DataError(
            f"No price data found for '{symbol}'. Check the symbol; stocks outside the US need "
            f"an exchange suffix (e.g. ONGC.NS for India NSE, VOD.L for London) or pick the "
            f"market in the sidebar.")
    close = df["Close"]
    if isinstance(close, pd.DataFrame):
        close = close.iloc[:, 0]
    close = close.dropna()
    close.index = pd.DatetimeIndex(close.index).tz_localize(None)
    return close.astype(float)


def build_prices(ticker: str, need_start: pd.Timestamp, strict: bool, extend: bool = False):
    """Prices for `ticker` reaching back to `need_start`, splicing a proxy if needed.

    Returns (prices, notes). With strict=False, missing history is tolerated; `extend`
    then splices the longest-running proxy even when none reaches `need_start`.
    """
    etf = fetch_prices(ticker)
    first = etf.index[0]
    if first <= need_start:
        return etf, []

    proxies = []
    for sym in PROXIES.get(ticker, []):
        try:
            proxies.append((sym, fetch_prices(sym)))
        except Exception:
            continue
    covering = [p for p in proxies if p[1].index[0] <= need_start]
    if not covering and extend and proxies:
        pool = [p for p in proxies if not p[0].startswith("^")] or proxies  # prefer total-return
        covering = [min(pool, key=lambda p: p[1].index[0])]
        if covering[0][1].index[0] >= first:
            covering = []
    if not covering:
        if strict:
            hint = "" if not proxies else (
                f" The earliest proxy ({proxies[0][0]}) only starts {proxies[0][1].index[0]:%b %Y}.")
            raise DataError(
                f"{ticker} began trading on {first:%b %d, %Y}, which is after the requested "
                f"start ({need_start + pd.Timedelta(days=1):%b %Y}) and no earlier fund/index "
                f"history is available.{hint} Start in {first + pd.offsets.MonthBegin(1):%b %Y} "
                f"or later, or adjust the duration.")
        return etf, [f"{ticker} history only starts {first:%b %Y}."]

    sym, proxy = covering[0]
    ref = proxy.asof(first)
    before = proxy[proxy.index < first]
    spliced = pd.concat([before * (etf.iloc[0] / ref), etf])
    extra = " (price index: excludes dividends, so returns are understated)" if sym.startswith("^") else ""
    note = (f"{ticker} began {first:%b %d, %Y}; before that its history is approximated "
            f"with {sym}{extra}.")
    return spliced, [note]


def _load_all(tickers, need, strict, base, extend=False):
    """Prices per ticker (proxy-spliced and currency-converted), notes, common currency."""
    curs = {t: currency_of(t) for t in tickers}
    known = {c for c in curs.values() if c}
    if not base and len(known) > 1:
        raise DataError(
            f"Your tickers trade in different currencies ({', '.join(sorted(known))}). "
            f"Choose a currency to convert everything to.")
    target = base or (next(iter(known)) if known else "")
    series, notes = {}, []
    for t in tickers:
        s, n = build_prices(t, need, strict, extend)
        notes += n
        c = curs[t]
        if base and c and c != base:
            pair = f"{c}{base}=X"
            try:
                fx = fetch_prices(pair)
            except Exception:
                raise DataError(f"No exchange-rate data for {c} to {base}.") from None
            s = (s * fx.reindex(s.index.union(fx.index)).ffill().reindex(s.index)).dropna()
            if s.empty or (strict and s.index[0] > need):
                raise DataError(f"Exchange-rate history for {c} to {base} starts too late "
                                f"for this period. Start later or pick another currency.")
            notes.append(f"{t} ({c}) converted to {base} using {pair}; currency moves are "
                         f"included in its returns.")
        series[t] = s
    return series, notes, target


def _monthly_returns(prices: pd.DataFrame) -> pd.DataFrame:
    m = prices.resample("ME").last()
    if prices.index[-1] < m.index[-1]:  # drop the still-open month
        m = m.iloc[:-1]
    return m / m.shift(1) - 1


# ------------------------------------------------------------------ engine
def _annualised(final: float, initial: float, monthly: float, n: int, flows=None) -> float:
    """Money-weighted annual return: monthly rate r solving the cash-flow equation.

    `flows` (length n, first item is the initial amount) overrides initial/monthly
    when contributions are irregular.
    """
    if flows is None:
        flows = np.full(n, float(monthly))
        flows[0] = initial
    if final <= 0 or flows.sum() <= 0:
        return float("nan")
    ks = np.arange(n)

    def fv(r):
        return float(np.sum(flows * (1 + r) ** (n - ks)))

    lo, hi = -0.99, 1.0
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if fv(mid) < final else (lo, mid)
    return (1 + lo) ** 12 - 1


def dip_rule(drop_pct: float, amount: float, is_pct: bool = False, once: bool = True):
    """Validated dip-buying rule: invest extra when the portfolio is `drop_pct`% below its peak.

    `amount` is a fixed sum, or a percentage of the portfolio's value when `is_pct`.
    With `once`, it fires once per dip and re-arms after a new peak; otherwise it repeats on
    every deposit while the portfolio stays that far down (`run` scales this to 26/12 per
    month when deposits are biweekly, since the engine steps monthly).
    """
    if not 0 < drop_pct < 100:
        raise DataError("Dip trigger must be between 0% and 100%.")
    if amount <= 0:
        raise DataError("Extra investment on a dip must be above 0.")
    return drop_pct / 100, float(amount), bool(is_pct), bool(once), 1.0


def evaluate(R: np.ndarray, w: np.ndarray, initial: float, monthly: float,
             rebalance: str = "annual", dip=None, return_contrib: bool = False):
    """End-of-month portfolio values, shape (sims, months).

    R is (sims, months, assets) of monthly returns. The initial amount goes in at
    the start of month 1 and `monthly` at the start of each later month, split by
    target weights. rebalance: 'monthly', 'annual' or 'none'. `dip` (see dip_rule) adds
    extra money at the start of a month when the portfolio, measured by a
    contribution-neutral growth index, is that far below its peak. With
    `return_contrib` also returns the (sims, months) money put in each month (or None).
    """
    S, n, A = R.shape
    hold = np.zeros((S, A))
    vals = np.empty((S, n))
    contrib = None
    if dip:
        thr, amt, is_pct, once, times = dip
        contrib = np.zeros((S, n))
        idx = np.ones(S)
        peak = np.ones(S)
        fired = np.zeros(S, bool)
        prev = np.zeros(S)
    for m in range(n):
        base = initial if m == 0 else monthly
        if dip:
            extra = np.zeros(S)
            if m > 0:
                hit = idx / peak - 1 <= -thr + 1e-12
                if once:
                    hit &= ~fired
                    fired |= hit
                extra = np.where(hit, amt * times * prev / 100 if is_pct else amt * times, 0.0)
                hold += extra[:, None] * w
            contrib[:, m] = base + extra
        hold += base * w
        hold *= 1 + R[:, m, :]
        total = hold.sum(axis=1, keepdims=True)
        if rebalance == "monthly" or (rebalance == "annual" and (m + 1) % 12 == 0):
            hold = total * w
        vals[:, m] = total[:, 0]
        if dip:
            idx = idx * total[:, 0] / (prev + contrib[:, m])
            peak = np.maximum(peak, idx)
            fired &= idx < peak
            prev = total[:, 0]
    return (vals, contrib) if return_contrib else vals


def _drawdowns(vals: np.ndarray, initial: float, monthly: float, contrib=None):
    """Growth index (with a leading 1) and drawdown path per row of `vals`."""
    S, n = vals.shape
    if contrib is None:
        contrib = np.full(n, float(monthly))
        contrib[0] = initial
    prev = np.concatenate([np.zeros((S, 1)), vals[:, :-1]], axis=1)
    idx = np.cumprod(vals / (prev + contrib), axis=1)  # time-weighted growth index
    full = np.concatenate([np.ones((S, 1)), idx], axis=1)
    return full, full / np.maximum.accumulate(full, axis=1) - 1


def _stats(vals: np.ndarray, initial: float, monthly: float, dates=None, contrib=None) -> dict:
    """`dates` (start + each month-end, length n+1) enables drawdown dates for a single path.

    `contrib` is the (sims, months) money put in when a dip rule varies it per path.
    """
    S, n = vals.shape
    full, ddfull = _drawdowns(vals, initial, monthly, contrib)
    dd = ddfull.min(axis=1)
    dd_period = None
    if dates is not None and S == 1:
        trough = int(ddfull[0].argmin())
        peak = int(full[0, : trough + 1].argmax())
        dd_period = f"{dates[peak]:%b %Y} – {dates[trough]:%b %Y}" if trough > peak else None
    final = vals[:, -1]
    med = float(np.median(final))
    extra = {}
    if contrib is None:
        invested_each = initial + monthly * (n - 1)
        invested = invested_each
        flows = None
    else:
        invested_each = contrib.sum(axis=1)
        invested = float(np.median(invested_each))
        flows = contrib[int(np.abs(final - med).argmin())]
        base_total = initial + monthly * (n - 1)
        extra = {
            "dip_extra": invested - base_total,
            "dip_events": float(np.median((contrib > np.r_[initial, np.full(n - 1, monthly)] + 1e-9).sum(axis=1))),
        }
    return {
        "invested": invested,
        "p10": float(np.percentile(final, 10)),
        "median": med,
        "p90": float(np.percentile(final, 90)),
        "gain_pct": (med / invested - 1) * 100,
        "ann_pct": _annualised(med, initial, monthly, n, flows) * 100,
        "max_dd_pct": float(np.median(dd)) * 100,
        "max_dd_period": dd_period,
        "prob_loss": float((final < invested_each).mean()),
        **extra,
    }


@dataclass
class PortfolioResult:
    mode: str  # 'backtest' or 'forecast'
    period: str
    months: int
    summary: dict
    timeline: pd.DataFrame
    assets: pd.DataFrame
    notes: list[str] = field(default_factory=list)
    currency: str = ""
    extra: dict = field(default_factory=dict)


def _normalise(assets: dict[str, float]) -> tuple[list[str], np.ndarray]:
    merged: dict[str, float] = {}
    for t, pct in assets.items():
        t = t.strip().upper()
        if not t:
            continue
        if pct < 0:
            raise DataError(f"Weight for {t} cannot be negative.")
        merged[t] = merged.get(t, 0.0) + float(pct)
    merged = {t: p for t, p in merged.items() if p > 0}
    if not merged:
        raise DataError("Add at least one ticker with a weight above 0%.")
    total = sum(merged.values())
    if abs(total - 100) > 0.01:
        raise DataError(f"Weights add up to {total:g}%; they must total 100%.")
    return list(merged), np.array(list(merged.values())) / 100


def _assets_table(R, tickers, w, initial, monthly, rebalance, summary, forecast, dates=None,
                  dip=None):
    rows = []
    entries = [(t, np.eye(len(tickers))[i], 100 * w[i]) for i, t in enumerate(tickers)]
    if len(tickers) > 1:
        entries.append(("PORTFOLIO", w, 100.0))
    for name, wt, pct in entries:
        if name == "PORTFOLIO":
            s = summary
        else:
            v, c = evaluate(R, wt, initial, monthly, rebalance, dip, return_contrib=True)
            s = _stats(v, initial, monthly, dates, c)
        row = {"Ticker": name, "Weight %": pct, "Final value": s["median"],
               "Gain %": s["gain_pct"], "Ann. return %": s["ann_pct"],
               "Max drawdown %": s["max_dd_pct"]}
        if s["max_dd_period"]:
            row["Max drawdown period"] = s["max_dd_period"]
        if forecast:
            row["Pessimistic (P10)"] = s["p10"]
            row["Optimistic (P90)"] = s["p90"]
        rows.append(row)
    return pd.DataFrame(rows)


def run(assets: dict[str, float], months: int, start: tuple[int, int] | None = None,
        initial: float = 10000.0, monthly: float = 0.0, rebalance: str = "annual",
        history_years: int = 10, n_sims: int = 5000, seed: int | None = None,
        today: pd.Timestamp | None = None, biweekly: float = 0.0,
        base_currency: str | None = None, market_suffix: str = "",
        dip: tuple | None = None) -> PortfolioResult:
    """Backtest if `start=(year, month)` is given, otherwise a Monte Carlo forecast.

    `biweekly` (26 payments/year) is folded into the monthly contribution as
    biweekly * 26 / 12, since the engine steps monthly. `market_suffix` (e.g. '.NS')
    is appended to bare tickers; `base_currency` converts all holdings to one currency.
    `dip` (from `dip_rule`) adds extra money whenever the portfolio is that far below its peak.
    """
    tickers, w = _normalise(assets)
    tickers = [resolve_symbol(t, market_suffix) for t in tickers]
    if months < 1:
        raise DataError("Duration must be at least 1 month.")
    if initial <= 0:
        raise DataError("Initial investment must be above 0.")
    if monthly < 0 or biweekly < 0:
        raise DataError("Contributions cannot be negative.")
    monthly = monthly + biweekly * 26 / 12
    if dip and biweekly > 0 and not dip[3]:
        dip = dip[:4] + (26 / 12,)
    if rebalance not in ("monthly", "annual", "none"):
        raise DataError("Rebalance must be monthly, annual or none.")
    today = (today or pd.Timestamp.today()).normalize()
    if start:
        return _backtest(tickers, w, start, months, initial, monthly, rebalance, base_currency,
                         dip)
    return _forecast(tickers, w, months, initial, monthly, rebalance,
                     history_years, n_sims, seed, today, base_currency, dip)


def run_assumed(months: int, low: float, high: float, initial: float = 10000.0,
                monthly: float = 0.0, biweekly: float = 0.0, currency: str = "",
                today: pd.Timestamp | None = None) -> PortfolioResult:
    """Forecast with user-chosen constant annual returns (percent): low, mid and high cases.

    No market data is used. The cash-flow timing matches `evaluate`: the initial amount
    goes in at the start of month 1 and recurring contributions at the start of later months.
    """
    if months < 1:
        raise DataError("Duration must be at least 1 month.")
    if initial <= 0:
        raise DataError("Initial investment must be above 0.")
    if monthly < 0 or biweekly < 0:
        raise DataError("Contributions cannot be negative.")
    low, high = sorted((float(low), float(high)))
    if low <= -100:
        raise DataError("Annual return must be above -100%.")
    monthly = monthly + biweekly * 26 / 12
    mid = (low + high) / 2
    rates = {"Low": low, "Mid": mid, "High": high}

    paths = {}
    for name, r in rates.items():
        mr = (1 + r / 100) ** (1 / 12) - 1
        v, out = 0.0, np.empty(months)
        for m in range(months):
            v = (v + (initial if m == 0 else monthly)) * (1 + mr)
            out[m] = v
        paths[name] = out

    today = (today or pd.Timestamp.today()).normalize()
    labels = pd.date_range(today + pd.offsets.MonthEnd(0), periods=months, freq="ME")
    tag = {k: f"{k} ({r:g}%/yr)" for k, r in rates.items()}
    timeline = pd.DataFrame({
        tag["Low"]: paths["Low"], tag["Mid"]: paths["Mid"], tag["High"]: paths["High"],
        "Invested": initial + monthly * np.arange(months),
    }, index=labels)
    invested = initial + monthly * (months - 1)
    final = {k: float(p[-1]) for k, p in paths.items()}
    summary = {
        "invested": invested, "p10": final["Low"], "median": final["Mid"],
        "p90": final["High"], "gain_pct": (final["Mid"] / invested - 1) * 100,
        "ann_pct": mid, "max_dd_pct": float("nan"), "max_dd_period": None,
        "prob_loss": float("nan"),
    }
    assets = pd.DataFrame([
        {"Scenario": k, "Annual return %": r, "Final value": final[k],
         "Gain %": (final[k] / invested - 1) * 100} for k, r in rates.items()])
    notes = [f"Assumes a steady {low:g}% (low), {mid:g}% (mid) and {high:g}% (high) a year, "
             "with no market ups and downs, fees or taxes. Tickers are not used."]
    return PortfolioResult("assumed", f"next {months} months", months, summary, timeline,
                           assets, notes, currency)


def run_rolling(assets: dict[str, float], months: int, initial: float = 10000.0,
                monthly: float = 0.0, rebalance: str = "annual", biweekly: float = 0.0,
                base_currency: str | None = None, market_suffix: str = "") -> PortfolioResult:
    """Replay every possible `months`-long window of history (one per start month).

    Returns best / worst / median / average / latest windows, the share of windows that lost
    money, and per-window results in `timeline` (indexed by the window's first month).
    """
    tickers, w = _normalise(assets)
    tickers = [resolve_symbol(t, market_suffix) for t in tickers]
    if months < 1:
        raise DataError("Duration must be at least 1 month.")
    if initial <= 0:
        raise DataError("Initial investment must be above 0.")
    if monthly < 0 or biweekly < 0:
        raise DataError("Contributions cannot be negative.")
    if rebalance not in ("monthly", "annual", "none"):
        raise DataError("Rebalance must be monthly, annual or none.")
    monthly = monthly + biweekly * 26 / 12

    series, notes, currency = _load_all(
        tickers, pd.Timestamp("1900-01-01"), False, base_currency, extend=True)
    rets = _monthly_returns(pd.DataFrame(series)).dropna()
    if len(rets) < months:
        raise DataError(
            f"Only {len(rets)} months of shared history are available for these tickers, "
            f"which is shorter than the {months}-month duration. Shorten the duration or "
            f"drop the newest ticker.")
    gaps = np.diff(rets.index.to_period("M").astype(int))
    if (gaps != 1).any():  # keep the longest unbroken run of months
        cut = int(np.flatnonzero(gaps != 1)[-1]) + 1
        rets = rets.iloc[cut:]
        if len(rets) < months:
            raise DataError("Not enough continuous price history for this duration.")

    arr = rets.to_numpy()
    R = np.lib.stride_tricks.sliding_window_view(arr, months, axis=0).transpose(0, 2, 1)
    N = R.shape[0]
    vals = evaluate(R, w, initial, monthly, rebalance)
    final = vals[:, -1]
    invested = initial + monthly * (months - 1)
    _, ddfull = _drawdowns(vals, initial, monthly)
    starts = rets.index[:N].to_period("M").to_timestamp()
    ends = rets.index[months - 1:]
    ann = np.array([_annualised(float(v), initial, monthly, months) * 100 for v in final])
    windows = pd.DataFrame({
        "Window": [f"{a:%b %Y} – {b:%b %Y}" for a, b in zip(starts, ends)],
        "Final value": final,
        "Gain %": (final / invested - 1) * 100,
        "Ann. return %": ann,
        "Max drawdown %": ddfull.min(axis=1) * 100,
    }, index=starts)

    order = np.argsort(final)
    pick = {"Worst": int(order[0]), "Median": int(order[N // 2]), "Best": int(order[-1]),
            "Latest": N - 1}
    rows = []
    for name, i in pick.items():
        r = windows.iloc[i]
        rows.append({"Case": name, **r.to_dict()})
    mean_final = float(final.mean())
    rows.insert(2, {
        "Case": "Average", "Window": "all windows", "Final value": mean_final,
        "Gain %": (mean_final / invested - 1) * 100,
        "Ann. return %": float(np.nanmean(ann)),
        "Max drawdown %": float(windows["Max drawdown %"].mean())})
    table = pd.DataFrame(rows)

    summary = {
        "invested": invested, "windows": N,
        "p10": float(np.percentile(final, 10)), "median": float(np.median(final)),
        "p90": float(np.percentile(final, 90)), "mean": mean_final,
        "worst": float(final[pick["Worst"]]), "best": float(final[pick["Best"]]),
        "latest": float(final[pick["Latest"]]),
        "worst_window": windows["Window"].iloc[pick["Worst"]],
        "best_window": windows["Window"].iloc[pick["Best"]],
        "median_window": windows["Window"].iloc[pick["Median"]],
        "latest_window": windows["Window"].iloc[pick["Latest"]],
        "gain_pct": (float(np.median(final)) / invested - 1) * 100,
        "ann_pct": float(np.nanmedian(ann)),
        "max_dd_pct": float(windows["Max drawdown %"].median()),
        "max_dd_period": None,
        "prob_loss": float((final < invested).mean()),
    }
    paths = pd.DataFrame(
        {k: vals[pick[k]] for k in ("Worst", "Median", "Best")}
        | {"Invested": initial + monthly * np.arange(months)},
        index=np.arange(1, months + 1))
    notes.append(
        f"{N} overlapping {months}-month windows from {windows['Window'].iloc[0].split(' – ')[0]} "
        f"to {windows['Window'].iloc[-1].split(' – ')[1]}. Neighbouring windows share most "
        f"of their months, so treat them as a range of historical experience, not "
        f"independent draws.")
    return PortfolioResult(
        "rolling", f"{N} historical windows", months, summary, windows, table, notes,
        currency, {"paths": paths})


def _backtest(tickers, w, start, months, initial, monthly, rebalance, base, dip=None):
    first_label = pd.Timestamp(start[0], start[1], 1) + pd.offsets.MonthEnd(0)
    need = first_label - pd.offsets.MonthEnd(1)  # price at the start of the window
    labels = pd.date_range(first_label, periods=months, freq="ME")

    series, notes, currency = _load_all(tickers, need, True, base)
    rets = _monthly_returns(pd.DataFrame(series))
    if labels[-1] > rets.index[-1]:
        raise DataError(
            f"Data only runs through {rets.index[-1]:%b %Y} but this window ends "
            f"{labels[-1]:%b %Y}. Shorten the duration or start earlier.")
    window = rets.reindex(labels)
    if window.isna().any().any():
        bad = ", ".join(window.columns[window.isna().any()])
        raise DataError(f"Missing price data for {bad} in this window. Try a different start.")

    R = window.to_numpy()[None, :, :]
    vals, contrib = evaluate(R, w, initial, monthly, rebalance, dip, return_contrib=True)
    dates = [need] + list(labels)
    summary = _stats(vals, initial, monthly, dates, contrib)
    base_vals = _add_baseline(summary, R, w, initial, monthly, rebalance, dip)
    invested = np.cumsum(contrib[0]) if dip else initial + monthly * np.arange(months)
    timeline = pd.DataFrame({
        "Portfolio": vals[0],
        "Invested": invested,
    }, index=labels)
    if base_vals is not None:
        timeline[NO_DIP] = base_vals[0]
    return PortfolioResult(
        "backtest", f"{labels[0]:%b %Y} – {labels[-1]:%b %Y}", months, summary, timeline,
        _assets_table(R, tickers, w, initial, monthly, rebalance, summary, False, dates, dip),
        notes, currency)


def _add_baseline(summary, R, w, initial, monthly, rebalance, dip):
    """Record what the same returns give without the dip rule; returns its values."""
    if not dip:
        return None
    vals = evaluate(R, w, initial, monthly, rebalance)
    base = _stats(vals, initial, monthly)
    summary["base_median"] = base["median"]
    summary["base_invested"] = base["invested"]
    summary["base_ann_pct"] = base["ann_pct"]
    summary["base_gain_pct"] = base["gain_pct"]
    summary["base_max_dd_pct"] = base["max_dd_pct"]
    summary["dip_events"] *= dip[4]  # biweekly deposits top up more than once a month
    return vals


def _forecast(tickers, w, months, initial, monthly, rebalance, history_years, n_sims, seed,
              today, base, dip=None):
    need = today - pd.DateOffset(years=history_years)
    series, notes, currency = _load_all(tickers, need, False, base)
    df = pd.DataFrame(series).loc[need:].ffill(limit=5).dropna()
    daily = df.pct_change().dropna()
    if len(daily) < 252:
        latest = max(series, key=lambda t: series[t].index[0])
        raise DataError(
            f"Only {len(daily)} days of shared history. {latest} began "
            f"{series[latest].index[0]:%b %Y}; use fewer/older tickers or a shorter history.")

    # Overlapping 21-day windows keep assets' same-month correlation intact.
    cs = np.log1p(daily.to_numpy()).cumsum(axis=0)
    cs = np.vstack([np.zeros((1, cs.shape[1])), cs])
    pool = np.expm1(cs[TRADING_DAYS_PER_MONTH:] - cs[:-TRADING_DAYS_PER_MONTH])
    notes.append(f"Sampled history: {daily.index[0]:%b %Y} – {daily.index[-1]:%b %Y}.")

    rng = np.random.default_rng(seed)
    R = pool[rng.integers(0, len(pool), size=(n_sims, months))]
    vals, contrib = evaluate(R, w, initial, monthly, rebalance, dip, return_contrib=True)
    summary = _stats(vals, initial, monthly, None, contrib)
    base_vals = _add_baseline(summary, R, w, initial, monthly, rebalance, dip)

    labels = pd.date_range(today + pd.offsets.MonthEnd(0), periods=months, freq="ME")
    invested = (np.median(np.cumsum(contrib, axis=1), axis=0) if dip
                else initial + monthly * np.arange(months))
    timeline = pd.DataFrame({
        "Pessimistic (P10)": np.percentile(vals, 10, axis=0),
        "Median": np.median(vals, axis=0),
        "Optimistic (P90)": np.percentile(vals, 90, axis=0),
        "Invested": invested,
    }, index=labels)
    if base_vals is not None:
        timeline[NO_DIP] = np.median(base_vals, axis=0)
    return PortfolioResult(
        "forecast", f"next {months} months", months, summary, timeline,
        _assets_table(R, tickers, w, initial, monthly, rebalance, summary, True, None, dip),
        notes, currency)


# --------------------------------------------------------------------- CLI
def _parse_asset(s: str) -> tuple[str, float]:
    try:
        t, p = re.split(r"[:=]", s, maxsplit=1)
        return t, float(p.rstrip("%"))
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{s}' should look like VOO:60") from None


def main(argv=None):
    p = argparse.ArgumentParser(description="Backtest or forecast an ETF portfolio.")
    p.add_argument("assets", nargs="+", type=_parse_asset, metavar="TICKER:PCT",
                   help="e.g. VOO:60 QQQ:30 BND:10 (must total 100)")
    p.add_argument("--duration", required=True, help="e.g. '10y', '18 months', '5y 6m'")
    p.add_argument("--start", help="YYYY-MM to backtest from; omit to forecast from today")
    p.add_argument("--amount", type=float, default=10000.0)
    p.add_argument("--monthly", type=float, default=0.0)
    p.add_argument("--biweekly", type=float, default=0.0, help="contribution every 2 weeks")
    p.add_argument("--rebalance", choices=["monthly", "annual", "none"], default="annual")
    p.add_argument("--history-years", type=int, default=10)
    p.add_argument("--sims", type=int, default=5000)
    p.add_argument("--seed", type=int)
    p.add_argument("--market", default="", help="suffix for bare tickers, e.g. .NS for India NSE")
    p.add_argument("--currency", help="convert all holdings to this currency, e.g. USD, INR")
    p.add_argument("--dip-drop", type=float, help="buy extra when down this %% from the peak")
    p.add_argument("--dip-amount", type=float, default=0.0, help="extra amount per trigger")
    p.add_argument("--dip-pct", action="store_true",
                   help="treat --dip-amount as %% of portfolio value instead of money")
    p.add_argument("--dip-once", action="store_true",
                   help="buy once per dip instead of on every deposit while down")
    a = p.parse_args(argv)
    try:
        start = None
        if a.start:
            y, m = a.start.split("-")
            start = (int(y), int(m))
        dip = None
        if a.dip_drop:
            dip = dip_rule(a.dip_drop, a.dip_amount, a.dip_pct, a.dip_once)
        res = run(dict(a.assets), parse_duration(a.duration), start, a.amount, a.monthly,
                  a.rebalance, a.history_years, a.sims, a.seed, biweekly=a.biweekly,
                  base_currency=a.currency, market_suffix=a.market, dip=dip)
    except (DataError, ValueError) as e:
        raise SystemExit(f"Error: {e}")
    pd.set_option("display.float_format", lambda v: f"{v:,.1f}")
    pd.set_option("display.width", 200)
    print(f"\n{res.mode.title()}: {res.period} ({res.months} months)")
    s = res.summary
    print(f"Invested {s['invested']:,.0f} -> median {s['median']:,.0f} "
          f"({s['gain_pct']:.1f}%, {s['ann_pct']:.1f}%/yr, max drawdown {s['max_dd_pct']:.1f}%"
          f"{' (' + s['max_dd_period'] + ')' if s['max_dd_period'] else ''})")
    if "base_median" in s:
        print(f"Dip rule: {s['dip_events']:.0f} top-ups adding {s['dip_extra']:,.0f}. Without it: "
              f"invested {s['base_invested']:,.0f} -> median {s['base_median']:,.0f}")
    print(res.assets.to_string(index=False))
    for n in res.notes:
        print("Note:", n)
    print("\nNot financial advice; past performance does not guarantee future results.")


if __name__ == "__main__":
    main()
