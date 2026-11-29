from datetime import date

import pandas as pd
import streamlit as st

import forecaster as f

st.set_page_config(page_title="Portfolio Forecaster", layout="wide",
                   initial_sidebar_state="collapsed")
st.title("Stock, ETF & Mutual Fund Portfolio Forecaster")
st.caption("Backtest or forecast portfolios of stocks, ETFs and mutual funds from most world markets.")
st.markdown(
    """<style>
    [data-testid="stMetricValue"] {font-size: 1.8rem;}
    [data-testid="stMetricValue"] > div {overflow: visible; text-overflow: clip; white-space: normal;}
    @media (max-width: 640px) {[data-testid="stMetricValue"] {font-size: 1.4rem;}}
    </style>""",
    unsafe_allow_html=True,
)

today = date.today()
SCENARIOS = {
    "Custom": None,
    "Dot-com bust / lost decade (Jan 2000)": (2000, 1),
    "Global financial crisis (Oct 2007)": (2007, 10),
    "Post-crisis boom (Jan 2010)": (2010, 1),
    "COVID crash (Jan 2020)": (2020, 1),
    "2022 tech rout (Jan 2022)": (2022, 1),
}
MARKETS = {
    "US (no suffix)": "", "India NSE (.NS)": ".NS", "India BSE (.BO)": ".BO",
    "UK London (.L)": ".L", "Canada TSX (.TO)": ".TO", "Germany (.DE)": ".DE",
    "Japan (.T)": ".T", "Australia (.AX)": ".AX", "Hong Kong (.HK)": ".HK",
}
CURRENCIES = ["Native (no conversion)", "USD", "INR", "EUR", "GBP", "CAD", "JPY", "AUD", "HKD"]
SYMBOLS = {"USD": "$", "INR": "₹", "EUR": "€", "GBP": "£", "JPY": "¥", "CAD": "C$",
           "AUD": "A$", "HKD": "HK$"}

# The Run button's callback runs before the script body, so the settings panel can
# collapse in the same pass (keeps the results in view on phones).
clicked = st.session_state.pop("run_clicked", False)
force_open = st.session_state.pop("force_open", False)
expanded = force_open or not clicked


def on_run():
    st.session_state["run_clicked"] = True


with st.expander("⚙️ Settings" if expanded else "⚙️ Settings (tap to edit)", expanded=expanded):
    col1, col2, col3 = st.columns(3)

    with col1:
        st.subheader("1. Portfolio")
        market = st.selectbox("Market for tickers without a suffix", list(MARKETS),
                              help="e.g. India NSE turns ONGC into ONGC.NS. You can also type "
                                   "full Yahoo symbols (ONGC.NS, VOD.L, SAP.DE) to mix markets.")
        table = st.data_editor(
            pd.DataFrame({"Ticker": ["VOO", "BND"], "Weight %": [60.0, 40.0]}),
            num_rows="dynamic", hide_index=True, width="stretch",
            column_config={"Weight %": st.column_config.NumberColumn(
                min_value=0.0, max_value=100.0, step=1.0, format="%.1f")},
        )
        table = table.dropna(subset=["Ticker"])
        total = float(table["Weight %"].fillna(0).sum())
        (st.success if abs(total - 100) < 0.01 else st.warning)(
            f"Total: {total:g}% (must be 100%)")

        st.subheader("2. Duration")
        duration = st.text_input("How long?", "10 years",
                                 help="e.g. 10 years, 18 months, 5 years 6 months, 2y6m")

    with col2:
        st.subheader("3. Money")
        currency_choice = st.selectbox(
            "Currency", CURRENCIES,
            help="Native uses each holding's own currency (fine when all are in one currency). "
                 "Pick a currency to convert mixed-market portfolios; exchange-rate moves are "
                 "included.")
        amount = st.number_input("Initial investment", 1.0, value=10000.0, step=1000.0)
        monthly = st.number_input("Monthly contribution", 0.0, value=0.0, step=100.0)
        biweekly = st.number_input("Biweekly contribution", 0.0, value=0.0, step=50.0,
                                   help="Every 2 weeks (26/year), counted as 26/12 per month")
        rebalance = st.selectbox("Rebalancing", ["annual", "monthly", "none"])

    with col3:
        st.subheader("4. When")
        backtest = st.toggle("Test a historical period", value=True,
                             help="Off = Monte Carlo forecast starting today")
        start = None
        history, sims = 10, 5000
        if backtest:
            scenario = st.selectbox("Quick scenario", list(SCENARIOS))
            preset = SCENARIOS[scenario]
            c1, c2 = st.columns(2)
            year = c1.number_input("Start year", 1950, today.year, preset[0] if preset else 2000,
                                   disabled=bool(preset))
            month = c2.selectbox("Start month", range(1, 13), (preset[1] - 1) if preset else 0,
                                 disabled=bool(preset))
            start = preset or (int(year), int(month))
        else:
            history = st.slider("Years of history to sample", 3, 30, 10)
            sims = st.select_slider("Simulations", [1000, 5000, 10000], 5000)

    st.button("Run", type="primary", on_click=on_run, width="stretch")


@st.cache_data(show_spinner=False)
def compute(assets, months, start, amount, monthly, biweekly, rebalance, history, sims,
            base_currency, suffix):
    return f.run(dict(assets), months, start, amount, monthly, rebalance, history, sims,
                 biweekly=biweekly, base_currency=base_currency, market_suffix=suffix)


def fail(message):
    st.session_state.update(err=message, force_open=True)
    st.rerun()


if clicked:
    try:
        months = f.parse_duration(duration)
        assets = tuple((str(t).strip().upper(), float(w)) for t, w in
                       zip(table["Ticker"], table["Weight %"].fillna(0)))
        with st.spinner("Fetching data and calculating..."):
            res = compute(assets, months, start, amount, monthly, biweekly, rebalance, history,
                          sims, None if currency_choice == CURRENCIES[0] else currency_choice,
                          MARKETS[market])
        st.session_state.update(res=res, months=months, err=None)
    except f.DataError as e:
        fail(str(e))
    except Exception as e:
        fail(f"Something went wrong: {e}")

if st.session_state.get("err"):
    st.error(st.session_state["err"])
    st.stop()

res = st.session_state.get("res")
if res is None:
    st.info("Build your portfolio above, set a duration, and tap Run. "
            "Pick a historical start (e.g. Jan 2000) to see how it would have performed, "
            "or turn that off for a forward-looking forecast.")
    st.stop()
months = st.session_state["months"]

s = res.summary
sym = SYMBOLS.get(res.currency, f"{res.currency} " if res.currency else "")


def money(v):
    return f"{sym}{v:,.0f}"


st.subheader(f"{'Backtest' if res.mode == 'backtest' else 'Forecast'}: {res.period} "
             f"({months // 12}y {months % 12}m)")
cols = st.columns(5)
cols[0].metric("Invested", money(s['invested']))
label = "Final value" if res.mode == "backtest" else "Median final value"
cols[1].metric(label, money(s['median']), f"{s['gain_pct']:,.1f}%")
cols[2].metric("Annualized return", f"{s['ann_pct']:,.1f}%")
cols[3].metric("Max drawdown", f"{s['max_dd_pct']:,.1f}%")
if s.get("max_dd_period"):
    cols[3].caption(f"({s['max_dd_period']})")
if res.mode == "forecast":
    cols[4].metric("Chance of loss", f"{s['prob_loss']:.1%}")
    st.caption(f"Range: {money(s['p10'])} (pessimistic, P10) to {money(s['p90'])} (optimistic, P90)")

st.line_chart(res.timeline, y_label=f"Portfolio value ({res.currency or 'local currency'})")
st.dataframe(res.assets.style.format({c: "{:,.1f}" for c in res.assets.select_dtypes("number").columns}),
             hide_index=True, width="stretch")

for n in res.notes:
    st.info(n)
st.caption("Backtests replay real history; forecasts bootstrap past returns. "
           "Not financial advice and no guarantee of future results.")
