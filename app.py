from datetime import date

import altair as alt
import pandas as pd
import streamlit as st

import html
import importlib

import forecaster as f

# After a redeploy the server may keep a stale cached copy of the module.
if not hasattr(f, "run_assumed"):
    f = importlib.reload(f)

st.set_page_config(
    page_title="Portfolio Forecaster",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """<style>
    .block-container {padding-top: 4rem; max-width: 1200px;}
    .hero {
        background: linear-gradient(120deg, #1E3A8A 0%, #2563EB 45%, #7C3AED 100%);
        color: #fff;
        padding: 1.6rem 1.8rem;
        border-radius: 1.1rem;
        margin-bottom: 1.1rem;
        box-shadow: 0 10px 30px rgba(37, 99, 235, 0.28);
    }
    .hero h1 {
        color: #fff !important; margin: 0.5rem 0 0.4rem 0; padding: 0;
        font-size: clamp(1.4rem, 4.5vw, 2.2rem) !important; line-height: 1.2;
    }
    .hero p {color: rgba(255,255,255,0.88); margin: 0; font-size: 1rem; max-width: 46rem;}
    .hero-badge {
        display: inline-block; font-size: 0.78rem; font-weight: 600; letter-spacing: 0.03em;
        padding: 0.25rem 0.7rem; border-radius: 999px;
        background: rgba(255,255,255,0.18); border: 1px solid rgba(255,255,255,0.3);
    }
    h2, h3 {letter-spacing: -0.01em;}
    [data-testid="stExpander"] h3 {font-size: 1.15rem !important; margin-bottom: 0.2rem;}
    [data-testid="stExpander"] {
        border-radius: 1rem; border: 1px solid rgba(37, 99, 235, 0.25);
        box-shadow: 0 4px 18px rgba(15, 23, 42, 0.07);
    }
    [data-testid="stExpander"] summary {font-weight: 600;}
    /* Collapsed panel: tinted and pulsing so the way back to the inputs is obvious. */
    [data-testid="stExpander"]:has(details:not([open])) {
        border: 2px solid #2563EB;
        background: linear-gradient(90deg, #EFF6FF, #F5F3FF);
        animation: edit-pulse 2.2s ease-in-out 4;
    }
    @keyframes edit-pulse {
        0%, 100% {box-shadow: 0 0 0 0 rgba(37, 99, 235, 0.45);}
        50% {box-shadow: 0 0 0 9px rgba(37, 99, 235, 0);}
    }
    @media (prefers-reduced-motion: reduce) {
        [data-testid="stExpander"]:has(details:not([open])) {animation: none;}
    }
    button[kind="primaryFormSubmit"], button[kind="primary"] {
        background: linear-gradient(120deg, #2563EB, #7C3AED) !important;
        border: 0 !important; color: #fff !important; font-weight: 600;
        border-radius: 0.8rem; box-shadow: 0 6px 16px rgba(37, 99, 235, 0.35);
        transition: transform .12s ease, box-shadow .12s ease;
    }
    button[kind="primaryFormSubmit"]:hover, button[kind="primary"]:hover {
        transform: translateY(-1px); box-shadow: 0 10px 22px rgba(37, 99, 235, 0.45);
    }
    [role="tablist"] {gap: 0.35rem;}
    [role="tab"] {
        border-radius: 0.7rem 0.7rem 0 0; padding: 0 1rem; font-weight: 600;
    }
    [role="tab"][aria-selected="true"] {background: rgba(37, 99, 235, 0.10);}
    [class*="st-key-kpi_"] {
        border-radius: 1rem !important; border: 1px solid rgba(128, 128, 128, 0.2) !important;
        border-top: 4px solid #2563EB !important;
        background: linear-gradient(180deg, rgba(37,99,235,0.08), rgba(37,99,235,0) 70%);
        box-shadow: 0 6px 18px rgba(15, 23, 42, 0.08);
    }
    .st-key-kpi_1 {border-top-color: #10B981 !important;
        background: linear-gradient(180deg, rgba(16,185,129,0.10), rgba(16,185,129,0) 70%);}
    .st-key-kpi_2 {border-top-color: #7C3AED !important;
        background: linear-gradient(180deg, rgba(124,58,237,0.10), rgba(124,58,237,0) 70%);}
    .st-key-kpi_3 {border-top-color: #F43F5E !important;
        background: linear-gradient(180deg, rgba(244,63,94,0.10), rgba(244,63,94,0) 70%);}
    .st-key-kpi_4 {border-top-color: #F59E0B !important;
        background: linear-gradient(180deg, rgba(245,158,11,0.11), rgba(245,158,11,0) 70%);}
    [data-testid="stAltairChart"], [data-testid="stVegaLiteChart"] {
        padding: 0.6rem; border-radius: 1rem;
        border: 1px solid rgba(128, 128, 128, 0.2);
        box-shadow: 0 6px 18px rgba(15, 23, 42, 0.06);
    }
    button, [role="tab"] {min-height: 44px;}            /* comfortable touch targets */
    [data-testid="stMetricValue"] {
        font-size: 1.7rem; font-weight: 700;
        font-variant-numeric: tabular-nums;
    }
    [data-testid="stMetricValue"] > div {
        overflow: visible;
        text-overflow: clip;
        white-space: normal;
    }
    .summary-strip {
        padding: 0.8rem 1.1rem;
        border-radius: 0.8rem;
        border: 1px solid rgba(37, 99, 235, 0.25);
        border-left: 5px solid #2563EB;
        background: linear-gradient(90deg, rgba(37,99,235,0.10), rgba(124,58,237,0.05));
        font-size: 0.92rem;
        line-height: 1.5;
        margin: 0.7rem 0 0.9rem 0;
    }
    @media (max-width: 640px) {
        .hero {padding: 1.1rem 1.1rem;}
        .st-key-money_row [data-testid="stColumn"]:first-child {
            min-width: 55% !important; flex: 1 1 55% !important;
        }
        .st-key-money_row [data-testid="stColumn"]:last-child {
            min-width: 35% !important; flex: 1 1 35% !important;
        }
        [data-testid="stMetricValue"] {font-size: 1.35rem;}
        /* keep KPI cards two-up on phones instead of one tall stack */
        .st-key-kpis [data-testid="stColumn"] {
            min-width: calc(50% - 1rem) !important;
            flex: 1 1 calc(50% - 1rem) !important;
        }
    }
    </style>""",
    unsafe_allow_html=True,
)

today = date.today()
CUSTOM = "Custom (use year/month below)"
SCENARIOS = {
    CUSTOM: None,
    "Dot-com bust / lost decade (Jan 2000)": (2000, 1),
    "Global financial crisis (Oct 2007)": (2007, 10),
    "Post-crisis boom (Jan 2010)": (2010, 1),
    "COVID crash (Jan 2020)": (2020, 1),
    "2022 tech rout (Jan 2022)": (2022, 1),
}
MARKETS = {
    "US (no suffix)": "",
    "India NSE (.NS)": ".NS",
    "India BSE (.BO)": ".BO",
    "UK London (.L)": ".L",
    "Canada TSX (.TO)": ".TO",
    "Germany (.DE)": ".DE",
    "Japan (.T)": ".T",
    "Australia (.AX)": ".AX",
    "Hong Kong (.HK)": ".HK",
}
CURRENCIES = [
    "Native (no conversion)",
    "USD",
    "INR",
    "EUR",
    "GBP",
    "CAD",
    "JPY",
    "AUD",
    "HKD",
]
SYMBOLS = {
    "USD": "$",
    "INR": "₹",
    "EUR": "€",
    "GBP": "£",
    "JPY": "¥",
    "CAD": "C$",
    "AUD": "A$",
    "HKD": "HK$",
}
STARTERS = {
    "60/40 (VOO/BND)": {"VOO": 60, "BND": 40},
    "Three-fund (VTI/VXUS/BND)": {"VTI": 50, "VXUS": 30, "BND": 20},
    "Tech tilt (QQQ/VOO)": {"QQQ": 60, "VOO": 40},
}
DURATIONS = {"1y": "1 year", "5y": "5 years", "10y": "10 years", "20y": "20 years"}
BLUE, AMBER, CORAL = "#3B82F6", "#F59E0B", "#EF4444"  # colour-blind-safe palette
HISTORY, ASSUMED = "Sample history", "My own return"
ROLLING = "Historical windows"
DIP_FIXED, DIP_PCT = "Fixed amount", "% of portfolio"


def pf_df(weights: dict) -> pd.DataFrame:
    return pd.DataFrame(
        {"Ticker": list(weights), "Weight %": [float(v) for v in weights.values()]}
    )


def k(base: str, i: int) -> str:
    """Session key for portfolio i (portfolio 0 keeps the original key names)."""
    return base if i == 0 else f"{base}{i}"


def parse_tickers(text: str) -> dict:
    rows = {}
    for part in text.split(","):
        t, _, w = part.partition(":")
        ticker = t.strip().upper()
        if ticker:
            rows[ticker] = float(w)
    return rows


PF_NAMES = ["A", "B", "C"]
COMPARE_DEFAULTS = [{"VOO": 100}, STARTERS["Three-fund (VTI/VXUS/BND)"]]


# ------------------------------------------------------------ state / URL
def init_state():
    if st.session_state.get("_init"):
        return
    ss = st.session_state
    ss.update(
        _init=True,
        pf=pf_df(STARTERS["60/40 (VOO/BND)"]),
        pf_ver=0,
        pf1=pf_df(COMPARE_DEFAULTS[0]),
        pf_ver1=0,
        pf2=pf_df(COMPARE_DEFAULTS[1]),
        pf_ver2=0,
        compare=False,
        n_pf=2,
        mode="Backtest",
        market=list(MARKETS)[0],
        duration="10 years",
        currency=CURRENCIES[0],
        amount=10000.0,
        contrib=0.0,
        freq="Monthly",
        rebalance="annual",
        scenario=CUSTOM,
        start_year=2000,
        start_month=1,
        history=10,
        sims=5000,
        fc_method=HISTORY,
        ret_range=(6.0, 10.0),
        dip_on=False,
        dip_drop=10.0,
        dip_amt=200.0,
        dip_unit=DIP_FIXED,
        dip_repeat=True,
    )
    q = st.query_params
    if "tickers" not in q:
        return
    try:  # a shared link restores the scenario and runs it
        rows = parse_tickers(q["tickers"])
        if rows:
            ss["pf"] = pf_df(rows)
        for i in (1, 2):
            extra = parse_tickers(q.get(f"tickers{i + 1}", ""))
            if extra:
                ss[k("pf", i)] = pf_df(extra)
                ss["compare"], ss["n_pf"] = True, i + 1
        ss["mode"] = {"forecast": "Forecast", "windows": ROLLING}.get(q.get("mode"), "Backtest")
        ss["duration"] = q.get("dur", ss["duration"])
        ss["amount"] = float(q.get("amount", ss["amount"]))
        monthly, biweekly = float(q.get("monthly", 0)), float(q.get("biweekly", 0))
        if biweekly and not monthly:
            ss["contrib"], ss["freq"] = biweekly, "Biweekly"
        else:
            ss["contrib"], ss["freq"] = round(monthly + biweekly * 26 / 12, 2), "Monthly"
        ss["rebalance"] = (
            q.get("reb", "annual")
            if q.get("reb") in ("annual", "monthly", "none")
            else "annual"
        )
        ss["market"] = q["mkt"] if q.get("mkt") in MARKETS else ss["market"]
        ss["currency"] = q["cur"] if q.get("cur") in CURRENCIES else ss["currency"]
        if "start" in q:
            y, m = q["start"].split("-")
            ss["start_year"], ss["start_month"] = int(y), int(m)
        ss["history"] = int(q.get("history", 10))
        ss["sims"] = int(q.get("sims", 5000))
        if q.get("method") == "assumed" and "ret" in q:
            lo, _, hi = q["ret"].partition("-to-")
            ss["ret_range"] = (float(lo), float(hi))
            ss["fc_method"] = ASSUMED
        if "dip" in q:
            drop, amt, unit, rep = q["dip"].split(":")
            ss.update(
                dip_on=True,
                dip_drop=float(drop),
                dip_amt=float(amt),
                dip_unit=DIP_PCT if unit == "pct" else DIP_FIXED,
                dip_repeat=rep == "repeat",
            )
        ss["run_clicked"] = True
    except (ValueError, KeyError):
        pass


def on_run():
    st.session_state["run_clicked"] = True


def apply_starter(i=0):
    pick = st.session_state.get(k("starter", i))
    if pick:
        st.session_state[k("pf", i)] = pf_df(STARTERS[pick])
        st.session_state[k("pf_ver", i)] += 1
        st.session_state[k("starter", i)] = None


def apply_duration():
    pick = st.session_state.get("dur_pick")
    if pick:
        st.session_state["duration"] = DURATIONS[pick]
        st.session_state["dur_pick"] = None


def normalize(i=0):
    df = st.session_state.get(k("pf_latest", i), st.session_state[k("pf", i)]).copy()
    if df.empty:
        return
    df["Weight %"] = df["Weight %"].fillna(0)
    total = df["Weight %"].sum()
    if total > 0:
        df["Weight %"] = (df["Weight %"] / total * 100).round(1)
        df.loc[df.index[-1], "Weight %"] += round(100 - df["Weight %"].sum(), 1)
        st.session_state[k("pf", i)] = df
        st.session_state[k("pf_ver", i)] += 1


def load_example():
    st.session_state.update(
        pf=pf_df(STARTERS["60/40 (VOO/BND)"]),
        mode="Backtest",
        compare=False,
        scenario="Dot-com bust / lost decade (Jan 2000)",
        duration="10 years",
        run_clicked=True,
    )
    st.session_state["pf_ver"] += 1


def contribs():
    amt = float(st.session_state["contrib"])
    return (amt, 0.0) if st.session_state["freq"] == "Monthly" else (0.0, amt)


init_state()
# Re-assigning keeps widget values alive while their widgets are hidden (e.g. mode switch).
for _k in (
    "start_year", "start_month", "scenario", "history", "sims", "fc_method", "ret_range",
    "compare", "n_pf", "dip_on", "dip_drop", "dip_amt", "dip_unit", "dip_repeat",
):
    if _k in st.session_state:
        st.session_state[_k] = st.session_state[_k]
clicked = st.session_state.pop("run_clicked", False)
force_open = st.session_state.pop("force_open", False)
if force_open:
    st.session_state["panel_open"] = True
elif clicked:
    st.session_state["panel_open"] = False
expanded = st.session_state.get("panel_open", True)

st.markdown(
    """<div class="hero">
    <div class="hero-badge">📈 Backtest &amp; Monte&nbsp;Carlo forecast</div>
    <h1>Stock, ETF &amp; Mutual Fund Portfolio Forecaster</h1>
    <p>Test your portfolio through the dot-com bust, 2008 or COVID, or simulate thousands of
    possible futures. Works with most world markets.</p>
    </div>""",
    unsafe_allow_html=True,
)

def ss_get(key):
    return st.session_state.get(key)


def portfolio_editor(i: int) -> pd.DataFrame:
    st.pills(
        "Starter portfolios",
        list(STARTERS),
        key=k("starter", i),
        on_change=apply_starter,
        args=(i,),
        help="Fills the table below; edit it freely.",
    )
    table = st.data_editor(
        st.session_state[k("pf", i)],
        key=f"pf_editor{i}_{st.session_state[k('pf_ver', i)]}",
        num_rows="dynamic",
        hide_index=True,
        width="stretch",
        column_config={
            "Ticker": st.column_config.TextColumn(
                required=True, help="e.g. VOO, AAPL, ONGC.NS"
            ),
            "Weight %": st.column_config.NumberColumn(
                min_value=0.0, max_value=100.0, step=1.0, format="%.1f"
            ),
        },
    )
    table = table.dropna(subset=["Ticker"])
    st.session_state[k("pf_latest", i)] = table
    total = float(table["Weight %"].fillna(0).sum())
    ok = abs(total - 100) < 0.01
    msg_col, btn_col = st.columns([3, 2], vertical_alignment="center")
    (msg_col.success if ok else msg_col.warning)(
        f"Total: {total:g}%" + ("" if ok else " (must be 100%)")
    )
    if not ok and not table.empty:
        btn_col.button(
            "Scale to 100%", on_click=normalize, args=(i,), key=f"scale{i}", width="stretch"
        )
    return table


# --------------------------------------------------------------- settings
# on_click callbacks run before the script body, so the panel collapses in the same
# pass as Run, keeping results in view on phones.
with st.expander(
    "📝 Portfolio & investment details"
    if expanded
    else "✏️ Portfolio & investment details — tap to edit",
    expanded=expanded,
):
    mode = st.segmented_control(
        "Mode",
        ["Backtest", "Forecast", ROLLING],
        key="mode",
        required=True,
        help="Backtest replays real history from a start date you pick. "
        "Forecast simulates the future from today. Historical windows tries every "
        "start date in history and shows the best, worst and average outcome.",
    )
    backtest = mode == "Backtest"
    rolling = mode == ROLLING

    st.subheader("1. Portfolio")
    m1, m2, m3 = st.columns(3)
    m1.selectbox(
        "Market for bare tickers",
        list(MARKETS),
        key="market",
        help="e.g. India NSE turns ONGC into ONGC.NS. You can also type full Yahoo "
        "symbols (ONGC.NS, VOD.L, SAP.DE) to mix markets.",
    )
    m2.selectbox(
        "Currency",
        CURRENCIES,
        key="currency",
        help="Native uses each holding's own currency (fine when all share one). "
        "Pick one to convert mixed-market portfolios; exchange-rate moves "
        "are included.",
    )
    m3.selectbox(
        "Rebalancing",
        ["annual", "monthly", "none"],
        key="rebalance",
        help="How often holdings are reset to your target weights.",
    )
    assumed_now = mode == "Forecast" and ss_get("fc_method") == ASSUMED
    if not (assumed_now or rolling):
        st.toggle(
            "Compare portfolios",
            key="compare",
            help="Test up to 3 portfolios side by side with the same duration, money "
            "and dates, e.g. VOO + BND vs VOO alone.",
        )
    comparing = bool(st.session_state.get("compare")) and not (assumed_now or rolling)
    tables = []
    if comparing:
        n_pf = st.segmented_control(
            "Portfolios to compare", [2, 3], key="n_pf", required=True
        )
        for i, tab in enumerate(st.tabs([f"Portfolio {n}" for n in PF_NAMES[:n_pf]])):
            with tab:
                tables.append(portfolio_editor(i))
    else:
        tables.append(portfolio_editor(0))
    table = tables[0]

    col1, col2, col3 = st.columns([1, 1, 1])
    with col1:
        st.subheader("2. Duration")
        st.text_input(
            "How long?",
            key="duration",
            help="e.g. 10 years, 18 months, 5 years 6 months, 2y6m",
        )
        st.pills(
            "Quick pick",
            list(DURATIONS),
            key="dur_pick",
            on_change=apply_duration,
            label_visibility="collapsed",
        )
    with col2:
        st.subheader("3. Money")
        st.number_input(
            "Initial investment",
            1.0,
            step=1000.0,
            key="amount",
            help="Amount invested on day one.",
        )
        with st.container(key="money_row"):
            c_amt, c_freq = st.columns([3, 2], vertical_alignment="bottom")
            c_amt.number_input("Add regularly", 0.0, step=100.0, key="contrib")
            c_freq.selectbox("Every", ["Monthly", "Biweekly"], key="freq")
    with col3:
        st.subheader("4. When")
        start = None
        if backtest:
            st.selectbox(
                "Quick scenario",
                list(SCENARIOS),
                key="scenario",
                help="Overrides the year/month below when not Custom.",
            )
            c1, c2 = st.columns(2)
            c1.number_input("Start year", 1950, today.year, key="start_year")
            c2.selectbox("Start month", range(1, 13), key="start_month")
        elif rolling:
            st.caption(
                "No start date needed: every possible period of this length in "
                "history is replayed, from the earliest data available to the latest month."
            )
        else:
            method = st.segmented_control(
                "Forecast method",
                [HISTORY, ASSUMED],
                key="fc_method",
                required=True,
                help="Sample history: simulate by reshuffling the past returns of your "
                "tickers. My own return: ignore history and assume a steady annual "
                "return that you choose, e.g. a cautious 6-8%.",
            )
            if method == ASSUMED:
                st.slider(
                    "Expected annual return (%)",
                    -5.0,
                    25.0,
                    step=0.5,
                    key="ret_range",
                    help="Drag both handles for a low and high case, or put them on "
                    "the same value for a single rate.",
                )
            else:
                st.slider("Years of history to sample", 3, 30, key="history")
                st.select_slider("Simulations", [1000, 5000, 10000], key="sims")
    if backtest or (not rolling and method != ASSUMED):
        st.toggle(
            "Invest extra when the portfolio dips",
            key="dip_on",
            help="Optional. Whenever your portfolio falls a set % below its previous peak, "
            "add extra money that month, then see how much that would have changed the outcome.",
        )
        if st.session_state.get("dip_on"):
            d1, d2, d3, d4 = st.columns([1, 1, 1, 1], vertical_alignment="bottom")
            d1.number_input(
                "Down from peak by (%)", 1.0, 90.0, step=1.0, key="dip_drop",
                help="Measured on your portfolio's growth, so your own deposits don't hide a dip.",
            )
            d2.selectbox("Extra is a", [DIP_FIXED, DIP_PCT], key="dip_unit")
            d3.number_input(
                "Extra amount" if st.session_state.get("dip_unit") == DIP_FIXED
                else "Extra (% of portfolio)",
                0.0, step=100.0 if st.session_state.get("dip_unit") == DIP_FIXED else 1.0,
                key="dip_amt",
            )
            biweekly = st.session_state.get("freq") == "Biweekly"
            d4.checkbox(
                "Repeat every 2 weeks while down" if biweekly else "Repeat monthly while down",
                key="dip_repeat",
                help="On: top up with every deposit (every 2 weeks if your regular "
                "investment is biweekly) for as long as the portfolio stays that far "
                "below its peak. Off: top up once per dip, then wait for a new peak.",
            )
    st.button("Run", type="primary", on_click=on_run, width="stretch")

ss = st.session_state
if backtest:
    preset = SCENARIOS.get(ss["scenario"])
    start = preset or (int(ss["start_year"]), int(ss["start_month"]))
assumed = mode == "Forecast" and ss.get("fc_method") == ASSUMED
compare = bool(ss.get("compare")) and mode != ROLLING and not assumed


@st.cache_data(show_spinner=False)
def compute_rolling(assets, months, amount, monthly, biweekly, rebalance, base_currency, suffix):
    return f.run_rolling(
        dict(assets),
        months,
        amount,
        monthly,
        rebalance,
        biweekly=biweekly,
        base_currency=base_currency,
        market_suffix=suffix,
    )


@st.cache_data(show_spinner=False)
def compute(
    assets,
    months,
    start,
    amount,
    monthly,
    biweekly,
    rebalance,
    history,
    sims,
    base_currency,
    suffix,
    dip=None,
):
    return f.run(
        dict(assets),
        months,
        start,
        amount,
        monthly,
        rebalance,
        history,
        sims,
        biweekly=biweekly,
        base_currency=base_currency,
        market_suffix=suffix,
        dip=dip,
    )


def fail(message):
    st.session_state.update(err=message, force_open=True, panel_open=True)
    st.rerun()


def write_params(all_assets, start, dip=None):
    assets = all_assets[0]
    q = {
        "tickers": ",".join(f"{t}:{w:g}" for t, w in assets),
        "mode": "backtest" if start else ("windows" if rolling else "forecast"),
        "dur": ss["duration"],
        "amount": f"{ss['amount']:g}",
        "monthly": f"{contribs()[0]:g}",
        "biweekly": f"{contribs()[1]:g}",
        "reb": ss["rebalance"],
        "mkt": ss["market"],
        "cur": ss["currency"],
    }
    for i, extra in enumerate(all_assets[1:], start=2):
        q[f"tickers{i}"] = ",".join(f"{t}:{w:g}" for t, w in extra)
    if start:
        q["start"] = f"{start[0]}-{start[1]:02d}"
    elif assumed:
        lo, hi = ss["ret_range"]
        q.update(method="assumed", ret=f"{lo:g}-to-{hi:g}")
    elif not rolling:
        q.update(history=str(ss.get("history", 10)), sims=str(ss.get("sims", 5000)))
    if dip:
        q["dip"] = (
            f"{ss['dip_drop']:g}:{ss['dip_amt']:g}:"
            f"{'pct' if dip[2] else 'fixed'}:{'once' if dip[3] else 'repeat'}"
        )
    st.query_params.clear()
    st.query_params.update(q)


if clicked:
    try:
        months = f.parse_duration(ss["duration"])
        all_assets = [
            tuple(
                (str(t).strip().upper(), float(w))
                for t, w in zip(tb["Ticker"], tb["Weight %"].fillna(0))
                if str(t).strip()
            )
            for tb in (tables if compare else tables[:1])
        ]
        assets = all_assets[0]
        if not assumed:
            for n, a in zip(PF_NAMES, all_assets):
                if not a:
                    raise f.DataError(
                        f"Add at least one valid ticker to Portfolio {n} before running."
                        if compare
                        else "Add at least one valid ticker before running."
                    )
        with st.spinner("Fetching data and calculating..."):
            dip = None
            if ss.get("dip_on") and not (assumed or rolling):
                dip = f.dip_rule(
                    ss["dip_drop"],
                    ss["dip_amt"],
                    ss["dip_unit"] == DIP_PCT,
                    not ss["dip_repeat"],
                )
            if assumed:
                lo, hi = ss["ret_range"]
                res = f.run_assumed(
                    months,
                    lo,
                    hi,
                    ss["amount"],
                    *contribs(),
                    currency=(
                        ss["currency"]
                        if ss["currency"] != CURRENCIES[0]
                        else ("USD" if MARKETS[ss["market"]] == "" else "")
                    ),
                )
                results = [res]
            elif rolling:
                res = compute_rolling(
                    all_assets[0],
                    months,
                    ss["amount"],
                    *contribs(),
                    ss["rebalance"],
                    None if ss["currency"] == CURRENCIES[0] else ss["currency"],
                    MARKETS[ss["market"]],
                )
                results = [res]
            else:
                results = []
                for n, a in zip(PF_NAMES, all_assets):
                    try:
                        results.append(
                            compute(
                                a,
                                months,
                                start,
                                ss["amount"],
                                *contribs(),
                                ss["rebalance"],
                                ss.get("history", 10),
                                ss.get("sims", 5000),
                                None if ss["currency"] == CURRENCIES[0] else ss["currency"],
                                MARKETS[ss["market"]],
                                dip,
                            )
                        )
                    except f.DataError as e:
                        raise f.DataError(f"Portfolio {n}: {e}" if compare else str(e))
                res = results[0]
        cmp_data = (
            [(n, a, r) for n, a, r in zip(PF_NAMES, all_assets, results)]
            if compare
            else None
        )
        ss.update(res=res, cmp=cmp_data, months=months, err=None)
        write_params(all_assets, start, dip)
    except f.DataError as e:
        fail(str(e))
    except Exception as e:
        fail(f"Something went wrong: {e}")

if ss.get("err"):
    st.error(ss["err"], icon="🚫")
    st.stop()

res = ss.get("res")
if res is None:
    st.info(
        "Build your portfolio above and tap **Run** to see how it would have performed "
        "(Backtest) or could perform (Forecast).",
        icon="👆",
    )
    st.button(
        "Try an example: 60/40 through the 2000s lost decade",
        on_click=load_example,
    )
    st.stop()

# ---------------------------------------------------------------- results
months = ss["months"]
s = res.summary
cur = res.currency
sym = SYMBOLS.get(cur, f"{cur} " if cur else "")
is_bt = res.mode == "backtest"
is_fixed = res.mode == "assumed"
unit_label = cur or "local currency"
tl_cols = list(res.timeline.columns)


def money(v):
    return f"{sym}{v:,.0f}"


if not expanded:
    def _gist():
        n = int(ss.get("n_pf") or 2) if compare else 1
        pfs = []
        for i in range(n):
            t = ss.get(k("pf_latest", i), ss.get(k("pf", i)))
            if t is None or t.empty:
                continue
            txt = ", ".join(
                f"{html.escape(str(r['Ticker']).upper())} {r['Weight %']:g}%"
                for _, r in t.iterrows()
            )
            pfs.append(f"{PF_NAMES[i]}: {txt}" if n > 1 else txt)
        money_txt = f"{money(float(ss['amount']))} start"
        if float(ss["contrib"]) > 0:
            money_txt += f" + {money(float(ss['contrib']))} {str(ss['freq']).lower()}"
        if "dip_extra" in res.summary:
            top_up = (
                f"{ss['dip_amt']:g}%" if ss["dip_unit"] == DIP_PCT else money(ss["dip_amt"])
            )
            money_txt += f" + {top_up} when down {ss['dip_drop']:g}%"
        if mode == "Backtest":
            when = ss["scenario"] if SCENARIOS.get(ss["scenario"]) else (
                f"from {int(ss['start_month']):02d}/{int(ss['start_year'])}"
            )
        elif mode == ROLLING:
            when = "every start date"
        elif ss.get("fc_method") == ASSUMED:
            lo, hi = ss["ret_range"]
            when = f"assumed {lo:g}–{hi:g}%/yr"
        else:
            when = "from today"
        chips = [f"<b>{mode}</b>", " | ".join(pfs), f"{ss['duration']}", money_txt, when]
        return " &nbsp;•&nbsp; ".join(c for c in chips if c)

    st.markdown(
        f'<div class="summary-strip"><b>Your choices:</b> {_gist()}</div>',
        unsafe_allow_html=True,
    )


def make_value_chart():
    t = res.timeline.reset_index(names="Date")
    main = "Portfolio" if is_bt else tl_cols[1]
    available_series = [col for col in (main, f.NO_DIP, "Invested") if col in t.columns]
    long = t.melt("Date", available_series, var_name="Series", value_name="Value")
    series_color = {main: BLUE, f.NO_DIP: "#10B981", "Invested": AMBER}
    series_dash = {main: [1, 0], f.NO_DIP: [2, 2], "Invested": [5, 4]}
    colors = [series_color[col] for col in available_series]
    dashes = [series_dash[col] for col in available_series]

    lines = (
        alt.Chart(long)
        .mark_line(strokeWidth=2.5)
        .encode(
            x=alt.X("Date:T", title=None, axis=alt.Axis(format="%b %Y")),
            y=alt.Y(
                "Value:Q",
                title=f"Value ({unit_label})",
                axis=alt.Axis(format="~s"),
            ),
            color=alt.Color(
                "Series:N",
                scale=alt.Scale(domain=available_series, range=colors),
                legend=alt.Legend(orient="bottom", title=None),
            ),
            strokeDash=alt.StrokeDash(
                "Series:N",
                legend=None,
                scale=alt.Scale(domain=available_series, range=dashes),
            ),
            tooltip=[
                alt.Tooltip("Date:T", title="Date", format="%b %d, %Y"),
                alt.Tooltip("Series:N", title="Series"),
                alt.Tooltip("Value:Q", title=f"Value ({unit_label})", format=",.0f"),
            ],
        )
    )
    layers = [lines]
    if not is_bt:
        band_df = t.rename(columns={tl_cols[0]: "p10", tl_cols[2]: "p90"})
        band = (
            alt.Chart(band_df)
            .mark_area(opacity=0.18, color=BLUE)
            .encode(
                x="Date:T",
                y="p10:Q",
                y2="p90:Q",
                tooltip=[
                    alt.Tooltip("Date:T", title="Date", format="%b %d, %Y"),
                    alt.Tooltip("p90:Q", title=tl_cols[2], format=",.0f"),
                    alt.Tooltip("p10:Q", title=tl_cols[0], format=",.0f"),
                ],
            )
        )
        layers.insert(0, band)
    return alt.layer(*layers).properties(height=330)


def make_drawdown_chart():
    t = res.timeline.reset_index(names="Date")
    if "Portfolio" not in t.columns or t["Portfolio"].empty:
        return None
    dd = (t["Portfolio"] / t["Portfolio"].cummax() - 1.0) * 100.0
    df = pd.DataFrame({"Date": t["Date"], "Drawdown %": dd})
    return (
        alt.Chart(df)
        .mark_area(opacity=0.28, color=CORAL, line={"color": CORAL, "strokeWidth": 1.8})
        .encode(
            x=alt.X("Date:T", title=None, axis=alt.Axis(format="%b %Y")),
            y=alt.Y("Drawdown %:Q", title="Drawdown (%)", axis=alt.Axis(format=".0f")),
            tooltip=[
                alt.Tooltip("Date:T", title="Date", format="%b %d, %Y"),
                alt.Tooltip("Drawdown %:Q", title="Drawdown %", format="+.1f"),
            ],
        )
        .properties(height=210)
    )


def short_label(name, assets, limit=3):
    parts = [f"{t} {w:g}" for t, w in assets[:limit]]
    extra = f" +{len(assets) - limit}" if len(assets) > limit else ""
    return f"{name}: " + ", ".join(parts) + extra


def render_compare(cmp_data):
    PALETTE = [BLUE, "#10B981", "#8B5CF6"]
    labels = [short_label(n, a) for n, a, _ in cmp_data]
    main = "Portfolio" if is_bt else "Median"
    st.subheader(
        f"Comparing {len(cmp_data)} portfolios: {res.period} ({months // 12}y {months % 12}m)"
    )
    rows = []
    for lab, (_, _, r) in zip(labels, cmp_data):
        r_s = r.summary
        row = {
            "Portfolio": lab,
            "Final value": round(r_s["median"]),
            "Gain %": r_s["gain_pct"],
            "Ann. return %": r_s["ann_pct"],
            "Max drawdown %": r_s["max_dd_pct"],
        }
        if not is_bt:
            row["Chance of loss %"] = r_s["prob_loss"] * 100
            row["Pessimistic (P10)"] = round(r_s["p10"])
            row["Optimistic (P90)"] = round(r_s["p90"])
        rows.append(row)
    cmp_df = pd.DataFrame(rows)
    best = cmp_df.loc[cmp_df["Final value"].idxmax(), "Portfolio"]
    st.markdown(
        f'<div class="summary-strip"><b>{"Highest final value" if is_bt else "Highest median"}:'
        f"</b> {best} &nbsp;•&nbsp; <b>Invested:</b> {money(s['invested'])} each</div>",
        unsafe_allow_html=True,
    )
    final_label = f"{'Final' if is_bt else 'Median final'} value ({cur})" if cur else "Final value"
    st.dataframe(
        cmp_df,
        hide_index=True,
        width="stretch",
        column_config={
            "Final value": st.column_config.NumberColumn(final_label, format="localized"),
            "Gain %": st.column_config.NumberColumn(format="%.1f"),
            "Ann. return %": st.column_config.NumberColumn(format="%.1f"),
            "Max drawdown %": st.column_config.NumberColumn(format="%.1f"),
            "Chance of loss %": st.column_config.NumberColumn(format="%.1f"),
            "Pessimistic (P10)": st.column_config.NumberColumn(format="localized"),
            "Optimistic (P90)": st.column_config.NumberColumn(format="localized"),
        },
    )
    view = "Value"
    if is_bt:
        view = st.segmented_control(
            "Chart view", ["Value", "Drawdown %"], key="cmp_view", default="Value"
        ) or "Value"
    frames = []
    for lab, (_, _, r) in zip(labels, cmp_data):
        series = r.timeline[main]
        if view == "Drawdown %":
            series = (series / series.cummax() - 1.0) * 100.0
        frames.append(pd.DataFrame({"Date": series.index, "Series": lab, "Value": series.values}))
    domain = list(labels)
    colors = PALETTE[: len(labels)]
    dashes = [[1, 0]] * len(labels)
    if view == "Value":
        inv = cmp_data[0][2].timeline["Invested"]
        frames.append(pd.DataFrame({"Date": inv.index, "Series": "Invested", "Value": inv.values}))
        domain.append("Invested")
        colors.append("#94A3B8")
        dashes.append([5, 4])
    long = pd.concat(frames)
    chart = (
        alt.Chart(long)
        .mark_line(strokeWidth=2.5)
        .encode(
            x=alt.X("Date:T", title=None, axis=alt.Axis(format="%b %Y")),
            y=alt.Y(
                "Value:Q",
                title="Drawdown (%)" if view == "Drawdown %" else f"Value ({unit_label})",
                axis=alt.Axis(format=".0f" if view == "Drawdown %" else "~s"),
            ),
            color=alt.Color(
                "Series:N",
                scale=alt.Scale(domain=domain, range=colors),
                legend=alt.Legend(orient="bottom", title=None, columns=1),
            ),
            strokeDash=alt.StrokeDash(
                "Series:N", legend=None, scale=alt.Scale(domain=domain, range=dashes)
            ),
            tooltip=[
                alt.Tooltip("Date:T", title="Date", format="%b %d, %Y"),
                alt.Tooltip("Series:N", title="Series"),
                alt.Tooltip("Value:Q", title="Value", format=",.1f" if view != "Value" else ",.0f"),
            ],
        )
        .properties(height=330)
    )
    st.altair_chart(chart, width="stretch")
    if not is_bt:
        st.caption("Lines show the median outcome of each portfolio's simulations.")


def render_rolling():
    s = res.summary
    win = res.timeline
    dur_txt = f"{months // 12}-yr" if months % 12 == 0 else f"{months}-month"
    st.subheader(
        f"Historical windows: every {months // 12}y {months % 12}m period "
        f"({s['windows']} windows)"
    )
    with st.container(key="kpis"):
        cols = st.columns(5)
        cards = [
            ("Worst window", s["worst"], s["worst_window"]),
            ("Median window", s["median"], s["median_window"]),
            ("Average", s["mean"], "Mean final value across all windows"),
            ("Best window", s["best"], s["best_window"]),
        ]
        for i, (label, value, tip) in enumerate(cards):
            with cols[i].container(border=True, key=f"kpi_{i}"):
                st.metric(
                    label, money(value), f"{(value / s['invested'] - 1) * 100:+,.1f}%", help=tip
                )
        with cols[4].container(border=True, key="kpi_4"):
            st.metric(
                "Chance of loss",
                f"{s['prob_loss']:.1%}",
                help="Share of windows that ended below the money you put in.",
            )
    parts = [
        f"<b>Worst:</b> {s['worst_window']}",
        f"<b>Best:</b> {s['best_window']}",
        f"<b>Latest:</b> {s['latest_window']} → {money(s['latest'])}",
        f"<b>Invested:</b> {money(s['invested'])}",
    ]
    st.markdown(
        f'<div class="summary-strip">{" &nbsp;•&nbsp; ".join(parts)}</div>',
        unsafe_allow_html=True,
    )

    view = st.segmented_control(
        "Chart view",
        ["By start date", "Best / worst paths", "Distribution"],
        key="roll_view",
        default="By start date",
    ) or "By start date"
    if view == "Best / worst paths":
        p = res.extra["paths"].reset_index(names="Month")
        long = p.melt("Month", var_name="Series", value_name="Value")
        order = ["Best", "Median", "Worst", "Invested"]
        ends = long[long["Month"] == long["Month"].max()].assign(
            Label=lambda d: d["Value"].map(money)
        )
        legend_names = {r.Series: f"{r.Series} {r.Label}" for r in ends.itertuples()}
        long["Series"] = long["Series"].map(legend_names)
        ends["Series"] = ends["Series"].map(legend_names)
        order = [legend_names[o] for o in order]
        base = alt.Chart(long).encode(
            x=alt.X("Month:Q", title="Months invested"),
            y=alt.Y("Value:Q", title=f"Value ({unit_label})", axis=alt.Axis(format="~s")),
            color=alt.Color(
                "Series:N",
                scale=alt.Scale(domain=order, range=["#10B981", BLUE, CORAL, "#94A3B8"]),
                legend=alt.Legend(orient="bottom", title=None),
            ),
        )
        lines = base.mark_line(strokeWidth=2.5).encode(
            strokeDash=alt.StrokeDash(
                "Series:N",
                legend=None,
                scale=alt.Scale(domain=order, range=[[1, 0], [1, 0], [1, 0], [5, 4]]),
            ),
            tooltip=[
                alt.Tooltip("Month:Q"),
                alt.Tooltip("Series:N"),
                alt.Tooltip("Value:Q", format=",.0f"),
            ],
        )
        dots = (
            alt.Chart(ends)
            .mark_point(filled=True, size=70)
            .encode(x="Month:Q", y="Value:Q", color=alt.Color("Series:N", legend=None,
                    scale=alt.Scale(domain=order, range=["#10B981", BLUE, CORAL, "#94A3B8"])))
        )
        chart = alt.layer(lines, dots).properties(height=330)
    elif view == "Distribution":
        df = win.reset_index(names="Start")
        chart = (
            alt.Chart(df)
            .mark_bar(color=BLUE, opacity=0.85)
            .encode(
                x=alt.X("Gain %:Q", bin=alt.Bin(maxbins=30), title="Total gain over the window (%)"),
                y=alt.Y("count():Q", title=f"Number of {dur_txt} windows"),
                tooltip=[alt.Tooltip("count():Q", title="Windows")],
            )
            .properties(height=330)
        )
    else:
        df = win.reset_index(names="Start")
        line = (
            alt.Chart(df)
            .mark_area(
                opacity=0.25, color=BLUE, line={"color": BLUE, "strokeWidth": 2}
            )
            .encode(
                x=alt.X("Start:T", title="Window start", axis=alt.Axis(format="%Y")),
                y=alt.Y("Gain %:Q", title="Total gain over the window (%)"),
                tooltip=[
                    alt.Tooltip("Window:N"),
                    alt.Tooltip("Gain %:Q", format="+.1f"),
                    alt.Tooltip("Final value:Q", format=",.0f"),
                ],
            )
        )
        zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(
            color=CORAL, strokeDash=[4, 4]
        ).encode(y="y:Q")
        chart = alt.layer(line, zero).properties(height=330)
    st.altair_chart(chart, width="stretch")
    st.caption(
        {
            "By start date": "Each point is one possible start month. Where the area dips below "
            "the red line, that start date lost money by the end of the period.",
            "Best / worst paths": "Value of the best, median and worst windows month by month, "
            "against the money you put in.",
            "Distribution": (
                "How many windows ended with each total gain. Middle 80% of windows gained "
                f"{win['Gain %'].quantile(0.1):,.0f}% to {win['Gain %'].quantile(0.9):,.0f}% "
                f"(worst {win['Gain %'].min():,.0f}%, best {win['Gain %'].max():,.0f}%). "
                "This is a spread of what history did, not a probability of future returns."
            ),
        }[view]
    )


if res.mode == "rolling":
    tab_o, tab_w, tab_n = st.tabs(
        ["Overview", "Cases & windows", f"Data notes ({len(res.notes)})"]
    )
    with tab_o:
        render_rolling()
    with tab_w:
        st.dataframe(
            res.assets.assign(**{"Final value": res.assets["Final value"].round(0)}),
            hide_index=True,
            width="stretch",
            column_config={
                "Final value": st.column_config.NumberColumn(
                    f"Final value ({cur})" if cur else "Final value", format="localized"
                ),
                "Gain %": st.column_config.NumberColumn(format="%.1f"),
                "Ann. return %": st.column_config.NumberColumn(format="%.1f"),
                "Max drawdown %": st.column_config.NumberColumn(format="%.1f"),
            },
        )
        st.download_button(
            "Download all windows (CSV)",
            res.timeline.to_csv().encode(),
            "windows.csv",
            "text/csv",
        )
    with tab_n:
        for n in res.notes:
            st.markdown(f"- {n}")
        st.caption("Past performance does not guarantee future results.")
    st.stop()


if ss.get("cmp"):
    tab_c, tab_h, tab_n = st.tabs(
        ["Compare", "Holdings", f"Data notes ({sum(len(r.notes) for _, _, r in ss['cmp'])})"]
    )
    with tab_c:
        render_compare(ss["cmp"])
        wide = pd.concat(
            [
                r.timeline[["Portfolio" if is_bt else "Median"]].rename(
                    columns={"Portfolio" if is_bt else "Median": f"Portfolio {n}"}
                )
                for n, _, r in ss["cmp"]
            ],
            axis=1,
        )
        st.download_button(
            "Download comparison (CSV)", wide.to_csv().encode(), "comparison.csv", "text/csv"
        )
        st.caption("The page URL holds all portfolios: copy it to share this comparison.")
    with tab_h:
        for n, a, r in ss["cmp"]:
            st.markdown(f"**{short_label(n, a, limit=6)}**")
            st.dataframe(r.assets, hide_index=True, width="stretch")
    with tab_n:
        any_note = False
        for n, _, r in ss["cmp"]:
            for note in r.notes:
                any_note = True
                st.markdown(f"- **Portfolio {n}:** {note}")
        if not any_note:
            st.write("No proxy or currency adjustments were needed.")
    st.stop()


tab_overview, tab_holdings, tab_notes = st.tabs(
    [
        "Overview",
        "Scenarios" if is_fixed else "Holdings",
        f"Notes ({len(res.notes)})" if is_fixed else f"Data notes ({len(res.notes)})",
    ]
)

with tab_overview:
    st.subheader(
        f"{'Backtest' if is_bt else 'Forecast'}: {res.period} "
        f"({months // 12}y {months % 12}m)"
    )
    with st.container(key="kpis"):
        cols = st.columns(4 if (is_bt or is_fixed) else 5)

        def kpi(col, label, value, delta=None, help=None):
            with col.container(border=True, key=f"kpi_{cols.index(col)}"):
                st.metric(label, value, delta, help=help)

        kpi(cols[0], "Invested", money(s["invested"]))
        if is_fixed:
            for i, (name, key) in enumerate(
                (("Low", "p10"), ("Mid", "median"), ("High", "p90")), start=1
            ):
                rate = float(res.assets.loc[res.assets["Scenario"] == name, "Annual return %"].iloc[0])
                kpi(
                    cols[i],
                    f"{name} case ({rate:g}%/yr)",
                    money(s[key]),
                    f"{(s[key] / s['invested'] - 1) * 100:+,.1f}%",
                )
        else:
            kpi(
                cols[1],
                "Final value" if is_bt else "Median final value",
                money(s["median"]),
                f"{s['gain_pct']:+,.1f}%",
            )
            kpi(
                cols[2],
                "Annualized return",
                f"{s['ann_pct']:,.1f}%",
                help="Money-weighted, so contributions are accounted for.",
            )
            kpi(
                cols[3],
                "Max drawdown",
                f"{s['max_dd_pct']:,.1f}%",
                help=s.get("max_dd_period") and f"Peak to trough: {s['max_dd_period']}",
            )
            if not is_bt:
                kpi(cols[4], "Chance of loss", f"{s['prob_loss']:.1%}")

    net_gain = s["median"] - s["invested"]
    dip_extra = s.get("dip_extra", 0.0)
    added_cash = max(0.0, s["invested"] - float(ss["amount"]) - dip_extra)
    breakdown_parts = [
        f"<b>{'Net gain' if is_bt else ('Mid-case net gain' if is_fixed else 'Median net gain')}:</b> {net_gain:+,.0f} {cur or ''}".strip(),
        f"<b>Starting cash:</b> {money(float(ss['amount']))}",
    ]
    if added_cash > 0:
        breakdown_parts.append(f"<b>Recurring additions:</b> {money(added_cash)}")
    if "dip_extra" in s:
        breakdown_parts.append(
            f"<b>Dip top-ups:</b> {s['dip_events']:.0f}× = {money(dip_extra)}"
        )
    if s.get("max_dd_period"):
        breakdown_parts.append(f"<b>Worst drop:</b> {s['max_dd_period']}")
    st.markdown(
        f'<div class="summary-strip">{" &nbsp;•&nbsp; ".join(breakdown_parts)}</div>',
        unsafe_allow_html=True,
    )

    if "base_median" in s:
        diff = s["median"] - s["base_median"]
        extra_in = s["invested"] - s["base_invested"]
        with st.container(border=True, key="dipcmp"):
            h = st.columns([1.1, 1, 1, 1, 1])
            h[0].markdown("**Dip buying: with vs. without**")
            h[1].metric("Invested", money(s["invested"]), f"{extra_in:+,.0f} vs without")
            h[2].metric(
                "Final value", money(s["median"]), f"{diff:+,.0f} vs {money(s['base_median'])}"
            )
            h[3].metric(
                "Total return",
                f"{s['gain_pct']:+,.1f}%",
                f"{s['gain_pct'] - s['base_gain_pct']:+,.2f} pts vs {s['base_gain_pct']:+,.1f}%",
            )
            h[4].metric(
                "Annualized",
                f"{s['ann_pct']:,.1f}%",
                f"{s['ann_pct'] - s['base_ann_pct']:+,.2f} pts vs {s['base_ann_pct']:,.1f}%",
            )
        st.info(
            f"Dip buying put in {money(extra_in)} more and ended {money(diff)} higher, "
            f"so the extra money earned {money(diff - extra_in)} "
            f"({((diff / extra_in - 1) * 100 if extra_in else 0):+,.0f}% return on the dip money "
            f"vs {s['base_gain_pct']:+,.1f}% on your regular investing). "
            "The return % barely moves because the same dollars compound at a similar "
            "rate; the benefit shows up in dollars.",
            icon="💡",
        )

    if is_fixed:
        st.caption(
            f"Assumes a steady return each year: {money(s['p10'])} (low) to "
            f"{money(s['p90'])} (high). Tickers are not used in this mode."
        )
    elif not is_bt:
        st.caption(
            f"Likely range: {money(s['p10'])} (pessimistic, P10) to "
            f"{money(s['p90'])} (optimistic, P90). The shaded band on the chart shows it."
        )

    dd_chart = make_drawdown_chart() if is_bt else None
    if dd_chart is not None:
        view_pick = st.segmented_control(
            "Chart view",
            ["Value", "Drawdown %"],
            key="chart_view",
        )
    else:
        view_pick = "Value"

    if view_pick == "Drawdown %" and dd_chart is not None:
        st.altair_chart(dd_chart, width="stretch")
    else:
        st.altair_chart(make_value_chart(), width="stretch")

    st.caption(
        f"{money(s['invested'])} invested "
        f"{'grew to' if is_bt else 'is projected to reach'} "
        f"{money(s['median'])} "
        f"({s['gain_pct']:+.1f}%, {s['ann_pct']:.1f}% a year"
        f"{'' if is_bt else ', ' + ('mid case' if is_fixed else 'median')})."
    )
    st.download_button(
        "Download timeline (CSV)",
        res.timeline.to_csv().encode(),
        "timeline.csv",
        "text/csv",
    )
    st.caption(
        "The page URL now holds this scenario: copy it to share these exact settings."
    )

with tab_holdings:
    cfg = {
        "Annual return %": st.column_config.NumberColumn(format="%.1f"),
        "Weight %": st.column_config.ProgressColumn(
            "Weight %", min_value=0, max_value=100, format="%.0f"
        ),
        "Gain %": st.column_config.NumberColumn(format="%.1f"),
        "Ann. return %": st.column_config.NumberColumn(format="%.1f"),
        "Max drawdown %": st.column_config.NumberColumn(format="%.1f"),
    }
    money_cols = [
        c
        for c in ("Final value", "Pessimistic (P10)", "Optimistic (P90)")
        if c in res.assets
    ]
    table_df = res.assets.copy()
    for c in money_cols:
        table_df[c] = table_df[c].round(0)
        cfg[c] = st.column_config.NumberColumn(
            f"{c} ({cur})" if cur else c, format="localized"
        )
    st.dataframe(table_df, hide_index=True, width="stretch", column_config=cfg)
    st.download_button(
        "Download holdings (CSV)",
        res.assets.to_csv(index=False).encode(),
        "holdings.csv",
        "text/csv",
    )

with tab_notes:
    if res.notes:
        for n in res.notes:
            st.markdown(f"- {n}")
    else:
        st.write("No proxy or currency adjustments were needed.")
    st.caption(
        "Backtests replay real history; forecasts either bootstrap past returns or "
        "use the steady return you chose. Not financial advice and no guarantee of "
        "future results."
    )