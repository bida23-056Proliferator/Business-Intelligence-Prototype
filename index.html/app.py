"""Alpha Pack Business Intelligence — educational, synthetic data prototype."""

from datetime import date
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from data_model import build_model, calculate_kpis, SNAPSHOT_DATE

st.set_page_config(page_title="Alpha Pack BI", page_icon="📊", layout="wide",
                   initial_sidebar_state="expanded")

TEAL = "#0D9488"
NAVY = "#0F172A"
PRODUCT_COLORS = {"Starter": TEAL, "Boost": "#3B82F6", "Advance": "#64748B", "Premium": "#D97706"}
RISK_COLORS = {"Low": TEAL, "Medium": "#D97706", "High": "#DC2626"}
AGE_ORDER = ["1–7 days", "8–14 days", "15–30 days", "31+ days"]
PAGES = ["Executive Overview", "Collections Management", "Portfolio Risk Analysis"]
TARGETS = {"on_time_rate": (75, "higher"), "collection_rate": (85, "higher"), "par7": (10, "lower")}

st.markdown("""
<style>
.stApp {background: #F1F5F9;}
.block-container {padding: 1.6rem 2rem 2rem; max-width: 1600px;}
[data-testid="stSidebar"] {background: #0F172A;}
[data-testid="stSidebar"] p, [data-testid="stSidebar"] span,
[data-testid="stSidebar"] label, [data-testid="stSidebar"] h2 {color: #E2E8F0 !important;}
[data-testid="stSidebar"] [role="radiogroup"] label {padding: 10px 6px;}
[data-testid="stMetric"] {background: #FFFFFF; border: 1px solid #E2E8F0;
    border-radius: 10px; padding: 13px 14px; min-height: 110px;}
[data-testid="stMetricValue"] {font-size: 1.55rem; font-weight: 700; color: #0F172A;}
[data-testid="stVerticalBlockBorderWrapper"] {background: white; border-radius: 10px;}
div[data-testid="stMarkdownContainer"] h1 {font-size: 1.9rem; color: #0F172A;}
div[data-testid="stMarkdownContainer"] h3 {font-size: 1.05rem; color: #0F172A;}
</style>
""", unsafe_allow_html=True)


def bwp(value):
    return f"P{float(value):,.0f}" if pd.notna(value) else "N/A"


def pct(value):
    return f"{value:.1f}%" if pd.notna(value) else "N/A"


def executive_summary(kpis):
    on_time = kpis["on_time_rate"]
    par7 = kpis["par7"]
    settlement_target = TARGETS["on_time_rate"][0]
    risk_limit = TARGETS["par7"][0]

    if on_time is None:
        settlement = "No selected loans have reached their due date."
    else:
        status = "meets" if on_time >= settlement_target else "falls below"
        settlement = f"On-time settlement of {pct(on_time)} {status} the {settlement_target}% demo target."

    if par7 is None:
        exposure = "The selected loans have no outstanding principal."
    else:
        status = "above" if par7 > risk_limit else "within"
        exposure = (f"{pct(par7)} of outstanding principal is on loans more than seven days overdue, "
                    f"{status} the {risk_limit}% demo limit.")

    if par7 is not None and par7 > risk_limit:
        st.warning(f"**Repayment risk needs review.** {settlement} {exposure} "
                   "Open **Collections Management** and sort the worklist by remaining balance "
                   "to find the largest overdue balances.")
    elif on_time is not None and on_time < settlement_target:
        st.warning(f"**Late settlement needs review.** {settlement} {exposure} "
                   "See **Repayment performance** below for the share paid late or still overdue.")
    else:
        st.info(f"**Repayment summary.** {settlement} {exposure}")


def target_delta(value, key):
    if value is None:
        return None
    target, _ = TARGETS[key]
    return f"{value-target:+.1f} pp vs target"


def style(fig, height=285):
    fig.update_layout(
        template="plotly_white", height=height, margin=dict(l=10, r=12, t=12, b=12),
        font=dict(family="Inter, Arial, sans-serif", size=12, color=NAVY),
        paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF",
        legend=dict(orientation="h", x=0, y=-0.18),
        hoverlabel=dict(bgcolor="#FFFFFF", font_color=NAVY)
    )
    return fig


def chart(fig, height=285):
    st.plotly_chart(style(fig, height), width="stretch", config={"displayModeBar": False}, theme=None)


def metrics(items):
    cols = st.columns(len(items), gap="small")
    for col, item in zip(cols, items):
        col.metric(**item)


def grouped_kpis(frame, column):
    return pd.DataFrame([{column: value, **calculate_kpis(group)}
                         for value, group in frame.groupby(column, sort=False, observed=True)])


@st.cache_data(show_spinner=False)
def get_model(as_of):
    portfolio, payments, _ = build_model(as_of)
    return portfolio, payments


# Shared navigation and filters
with st.sidebar:
    st.markdown("""
    <div style="display:flex;gap:12px;align-items:center;margin:12px 0 26px">
      <div style="background:#0D9488;color:white;font-size:18px;font-weight:800;
                  padding:9px;border-radius:9px">AP</div>
      <div><div style="color:white;font-weight:800;letter-spacing:1px">ALPHA PACK</div>
      <div style="color:#94A3B8;font-size:10px;letter-spacing:1px">BUSINESS INTELLIGENCE</div></div>
    </div>
    """, unsafe_allow_html=True)
    st.caption("MANAGEMENT DASHBOARDS")
    page = st.radio("Choose dashboard", PAGES, label_visibility="collapsed")
    st.divider()
    st.caption("INTERNAL ANALYTICS · EDUCATIONAL DEMO")
    st.markdown("50,000 simulated loans from 2024–2026. No real customer records.")

subtitles = {
    PAGES[0]: "Monitor portfolio performance, capital exposure and repayment results.",
    PAGES[1]: "Track overdue balances and prioritise a manual collections review.",
    PAGES[2]: "Investigate portfolio risk and model recovery assumptions."
}
st.title(page)
st.caption(subtitles[page])

with st.container(border=True):
    a, b, c, d, e = st.columns([1.3, 1.2, 1.2, 1, 1])
    as_of = a.date_input("Reporting snapshot", value=SNAPSHOT_DATE.date(),
                        min_value=date(2024, 1, 1), max_value=SNAPSHOT_DATE.date())
    product = b.selectbox("Loan product", ["All products", "Starter", "Boost", "Advance", "Premium"])
    segment = c.selectbox("Customer segment", ["All segments", "Student", "Employed"])
    year = d.selectbox("Origination year", ["All years", 2024, 2025, 2026])
    term = e.selectbox("Term (days)", ["All terms", 7, 14, 28])

with st.spinner("Preparing the analytical portfolio…"):
    portfolio, _ = get_model(as_of)

df = portfolio.copy()
if product != "All products":
    df = df[df["product"] == product]
if segment != "All segments":
    df = df[df["segment"] == segment]
if year != "All years":
    df = df[df.year == year]
if term != "All terms":
    df = df[df.term_days == term]

st.caption(f"SYNTHETIC DEMONSTRATION DATA · {len(df):,} selected loans · Balance snapshot {as_of:%d %b %Y}")
if df.empty:
    st.warning("No loans match these filters. Select a different reporting date, year, product, segment or term.")
    st.stop()

k = calculate_kpis(df)

# Page 1 — Executive overview
if page == PAGES[0]:
    metrics([
        dict(label="Loans issued", value=f"{k['total_loans']:,}"),
        dict(label="Capital disbursed", value=bwp(k["capital_disbursed_bwp"])),
        dict(label="Outstanding principal", value=bwp(k["principal_outstanding_bwp"])),
        dict(label="On-time settlement", value=pct(k["on_time_rate"]), delta=target_delta(k["on_time_rate"], "on_time_rate"), help="Fully settled by due date ÷ matured loans. Target ≥75% (illustrative)."),
        dict(label="Portfolio at risk (PAR7)", value=pct(k["par7"]), delta=target_delta(k["par7"], "par7"), delta_color="inverse", help="Principal outstanding on loans >7 days past due ÷ all outstanding principal. Target ≤10% (illustrative).")
    ])
    executive_summary(k)
    left, right = st.columns([1.9, 1], gap="small")
    with left:
        with st.container(border=True):
            st.subheader("Monthly lending performance")
            st.caption("Principal disbursed by origination month (BWP)")
            monthly = df.groupby("year_month", as_index=False).principal_bwp.sum().sort_values("year_month")
            fig = go.Figure(go.Scatter(x=monthly.year_month, y=monthly.principal_bwp, mode="lines", fill="tozeroy",
                                      line=dict(color=TEAL, width=3), fillcolor="rgba(13,148,136,0.12)",
                                      hovertemplate="%{x}<br>P%{y:,.0f}<extra></extra>"))
            fig.update_yaxes(tickprefix="P", tickformat="~s", rangemode="tozero")
            fig.update_xaxes(nticks=9)
            chart(fig, 290)
    with right:
        with st.container(border=True):
            st.subheader("Principal by product")
            st.caption("Outstanding principal distribution")
            by_product = df.groupby("product", as_index=False).principal_outstanding_bwp.sum()
            by_product = by_product[by_product.principal_outstanding_bwp > 0]
            if by_product.empty:
                st.info("No outstanding principal in this selection.")
            else:
                fig = px.pie(by_product, names="product", values="principal_outstanding_bwp", hole=.62,
                             color="product", color_discrete_map=PRODUCT_COLORS)
                fig.update_traces(textinfo="percent", hovertemplate="%{label}<br>P%{value:,.0f}<extra></extra>")
                chart(fig, 290)
    left, right = st.columns([1, 1.7], gap="small")
    with left:
        with st.container(border=True):
            st.subheader("Repayment performance")
            st.caption("Status of loans that have reached their due date")
            matured = df[df.matured]
            if len(matured):
                statuses = matured.status.value_counts().reindex(["Paid on time", "Paid late", "Overdue", "Current"], fill_value=0)
                labels = ["Paid on time", "Paid late", "Overdue", "Due today / unsettled"]
                for label, count in zip(labels, statuses):
                    share = count / len(matured)
                    st.progress(float(share), text=f"{label} · {share:.1%}")
            else:
                st.info("No loans have matured in this selection.")
    with right:
        with st.container(border=True):
            st.subheader("KPI targets")
            st.caption("Provisional demonstration benchmarks, not actual business targets")
            rows = []
            for label, key in [("On-time settlement", "on_time_rate"), ("Collection rate", "collection_rate"), ("PAR7", "par7")]:
                target, direction = TARGETS[key]
                value = k[key]
                meets = value is not None and (value >= target if direction == "higher" else value <= target)
                rows.append({"KPI": label, "Actual": pct(value), "Target": f"{'≥' if direction == 'higher' else '≤'}{target}%", "Status": "N/A" if value is None else ("On track" if meets else "Review needed")})
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
            st.caption("Collection rate uses receipts from matured loans, divided by their contractual amounts.")

# Page 2 — Collections management
elif page == PAGES[1]:
    overdue = df[df.overdue].copy()
    metrics([
        dict(label="Overdue contractual balance", value=bwp(k["overdue_contractual_bwp"])),
        dict(label="Overdue loans", value=f"{k['overdue_loans']:,}"),
        dict(label="Collection rate", value=pct(k["collection_rate"]), delta=target_delta(k["collection_rate"], "collection_rate")),
        dict(label="Median decision time", value=f"{k['median_decision_hours']:.1f} h", help="Illustrative target ≤8 hours.")
    ])
    left, right = st.columns([1.5, 1], gap="small")
    with left:
        with st.container(border=True):
            st.subheader("Arrears ageing")
            st.caption("Unpaid contractual balance by days past due")
            age = overdue.groupby("arrears_bucket").remaining_due_bwp.sum().reindex(AGE_ORDER, fill_value=0).reset_index()
            fig = px.bar(age, x="arrears_bucket", y="remaining_due_bwp", color="arrears_bucket",
                         color_discrete_sequence=["#5EEAD4", "#0D9488", "#D97706", "#DC2626"],
                         labels={"arrears_bucket": "Days past due", "remaining_due_bwp": "Balance (BWP)"})
            fig.update_traces(hovertemplate="%{x}<br>P%{y:,.0f}<extra></extra>")
            fig.update_layout(showlegend=False)
            fig.update_yaxes(tickprefix="P", tickformat="~s")
            chart(fig)
    with right:
        with st.container(border=True):
            st.subheader("Balance by customer segment")
            st.caption("Where overdue contractual balances are concentrated")
            segment_data = overdue.groupby("segment", as_index=False).remaining_due_bwp.sum()
            if segment_data.empty:
                st.info("No overdue balances in this selection.")
            else:
                fig = px.bar(segment_data, y="segment", x="remaining_due_bwp", orientation="h", color_discrete_sequence=[TEAL],
                             labels={"segment": "Customer segment", "remaining_due_bwp": "Balance (BWP)"})
                fig.update_xaxes(tickprefix="P", tickformat="~s")
                chart(fig)
    with st.container(border=True):
        st.subheader("Collections worklist")
        st.caption("Sort and filter fictional loan references for human review. No customer contact data is included.")
        a, b, c = st.columns(3)
        bucket = a.selectbox("Age filter", ["All overdue"] + AGE_ORDER)
        risk = b.selectbox("Risk filter", ["All risk bands", "Low", "Medium", "High"])
        search = c.text_input("Search loan ID", placeholder="e.g. APL-000001")
        work = overdue
        if bucket != "All overdue":
            work = work[work.arrears_bucket == bucket]
        if risk != "All risk bands":
            work = work[work.risk_band == risk]
        if search.strip():
            work = work[work.loan_id.str.contains(search.strip(), case=False, regex=False)]
        queue = work.sort_values(["days_past_due", "remaining_due_bwp"], ascending=False)[
            ["loan_id", "product", "segment", "due_date", "remaining_due_bwp", "days_past_due", "risk_band"]]
        st.caption(f"{len(queue):,} matching loans · {bwp(queue.remaining_due_bwp.sum())} overdue")
        st.dataframe(queue, hide_index=True, width="stretch", column_config={
            "loan_id": "Loan ID", "product": "Product", "segment": "Segment",
            "due_date": st.column_config.DateColumn("Due date", format="DD MMM YYYY"),
            "remaining_due_bwp": st.column_config.NumberColumn("Remaining balance (BWP)", format="%.2f"),
            "days_past_due": "Days overdue", "risk_band": "Risk band"
        })
        st.download_button("Download filtered worklist", queue.to_csv(index=False), file_name="alpha_pack_worklist.csv", mime="text/csv")

# Page 3 — Portfolio risk analysis
else:
    metrics([
        dict(label="Portfolio at risk (PAR7)", value=pct(k["par7"]), delta=target_delta(k["par7"], "par7"), delta_color="inverse"),
        dict(label="Portfolio at risk (PAR30)", value=pct(k["par30"])),
        dict(label="PAR7 principal exposure", value=bwp(k["par7_bwp"])),
        dict(label="High-risk overdue loans", value=f"{k['high_risk_overdue']:,}")
    ])
    left, right = st.columns(2, gap="small")
    with left:
        with st.container(border=True):
            st.subheader("Performance by risk category")
            st.caption("PAR7 inside each fictional risk band")
            groups = grouped_kpis(df, "risk_band")
            fig = px.bar(groups, x="risk_band", y="par7", color="risk_band", color_discrete_map=RISK_COLORS,
                         category_orders={"risk_band": ["Low", "Medium", "High"]}, text_auto=".1f",
                         labels={"risk_band": "Risk category", "par7": "PAR7 (%)"})
            fig.update_layout(showlegend=False)
            fig.update_yaxes(range=[0, 100], ticksuffix="%")
            chart(fig, 270)
    with right:
        with st.container(border=True):
            st.subheader("Exposure by loan product")
            st.caption("Principal at risk for more than seven days (BWP)")
            groups = grouped_kpis(df, "product").sort_values("par7_bwp")
            fig = px.bar(groups, y="product", x="par7_bwp", orientation="h", color="product", color_discrete_map=PRODUCT_COLORS,
                         labels={"product": "Product", "par7_bwp": "PAR7 principal (BWP)"})
            fig.update_layout(showlegend=False)
            fig.update_xaxes(tickprefix="P", tickformat="~s")
            chart(fig, 270)
    left, right = st.columns(2, gap="small")
    with left:
        with st.container(border=True):
            st.subheader("Customer segment comparison")
            segments = grouped_kpis(df, "segment")
            table = pd.DataFrame({"Segment": segments.segment, "Loans": segments.total_loans,
                                  "Outstanding": segments.principal_outstanding_bwp.map(bwp),
                                  "PAR7": segments.par7.map(pct), "On time": segments.on_time_rate.map(pct)})
            st.dataframe(table, width="stretch", hide_index=True)
            st.subheader("Repayment by term")
            terms = grouped_kpis(df, "term_days").sort_values("term_days")
            terms["Term"] = terms.term_days.astype(str) + " days"
            fig = px.bar(terms, x="Term", y="on_time_rate", color_discrete_sequence=[TEAL], text_auto=".1f",
                         labels={"on_time_rate": "On-time settlement (%)"})
            fig.update_yaxes(range=[0, 100], ticksuffix="%")
            chart(fig, 210)
    with right:
        with st.container(border=True):
            st.subheader("What-if recovery simulator")
            st.caption("Assess a hypothetical recovery from existing PAR7 principal exposure.")
            recovery = st.slider("Assumed additional recovery rate", 0, 50, 25, step=5, format="%d%%")
            recovered = k["par7_bwp"] * recovery / 100
            remaining = k["par7_bwp"] - recovered
            new_outstanding = k["principal_outstanding_bwp"] - recovered
            scenario_par = 100 * remaining / new_outstanding if new_outstanding > 0 else None
            a, b = st.columns(2)
            a.metric("Potential cash recovery", bwp(recovered))
            b.metric("Remaining PAR7 exposure", bwp(remaining))
            st.metric("Scenario PAR7", pct(scenario_par))
            st.caption("Assumes the recovered amount reduces affected overdue principal and total outstanding principal equally. Other balances remain constant. This is scenario arithmetic, not a forecast.")

with st.expander("Data source, KPI definitions and limitations"):
    st.markdown("""
    **Data:** Self-generated synthetic loan and payment files; fixed NumPy seed 3009; 2024–2026. Generated for educational use. No external dataset or real borrower information.

    - **Capital disbursed:** sum of principal issued to the selected loan population.
    - **Outstanding principal:** principal minus payments allocated to principal first, with a zero floor. This allocation is a simulation assumption.
    - **On-time settlement:** fully settled by original due date / matured loans.
    - **Collection rate:** receipts on matured loans / contractual amounts for matured loans.
    - **PAR7 / PAR30:** outstanding principal on loans more than 7 / 30 days past due divided by total outstanding principal.
    - **Overdue contractual balance:** unpaid principal and illustrative charges on loans past due.

    Historical write-offs, verified cash reconciliation and actual operational risk scores are not modelled. The simulated risk categories and targets must not be interpreted as observed business performance.
    """)
    report_path = Path(__file__).parent / "docs" / "data_quality_report.csv"
    if report_path.exists():
        st.dataframe(pd.read_csv(report_path), hide_index=True, width="stretch")
