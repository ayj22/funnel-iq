"""Streamlit app: `make app`."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import altair as alt  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from agent import board, chat, core, decision, look, ui  # noqa: E402
from agent.common import DataError  # noqa: E402
from agent.notes import NOTES, PROBLEM, tip  # noqa: E402

st.set_page_config(page_title=core.NAME, page_icon="🔻", layout="wide")
ui.load_env()
look.hero("Ecommerce Funnel IQ", "Find the group of shoppers that is stuck, then plan the test that proves the fix.", PROBLEM)
scout = st.container()
frame = ui.data(st.cache_data(core.generate))
weeks = st.sidebar.number_input("Weeks the data covers", 1, 52, 4)
try:
    result = st.cache_data(core.run)(frame, weeks)
except (DataError, ValueError) as exc:
    st.error(str(exc))
    st.stop()

findings = result["findings"]
solved, figures = None, {}
reached = frame["furthest_step"].map({s: i for i, s in enumerate(core.STEPS)})

decide_tab, explore_tab = st.tabs(["Decide", "Explore the data"])
with decide_tab:
    if findings:
        labels = [f"{x['segment']}  ·  {x['step']}" for x in findings]
        subject = st.selectbox("Decide about, largest loss first", range(len(labels)), format_func=labels.__getitem__)
        solved = board.board(decision.build(findings[subject], weeks))
        figures = {"Friction point": labels[subject], "Orders lost per week": f"${findings[subject]['lost_revenue_per_week']:,.0f}",
                   "Continue today": f"{findings[subject]['pass_rate']:.0%}",
                   "Visitors per group": f"{findings[subject]['test_visitors_per_group']:,}"}
    else:
        st.success("No segment falls clearly behind, so there is nothing to decide.")

with explore_tab:
    if findings:
        names = [f"{x['segment']}  ·  {x['step']}" for x in findings]
        choice = findings[names.index(st.radio("Friction point, largest loss first", names, help=tip("Friction point")))]
        inside = pd.Series(True, index=frame.index)
        for key, value in choice["filters"].items():
            inside &= frame[key] == value
        funnel = pd.DataFrame([{"step": step, "group": label, "share": float((reached[mask] >= i).mean())}
                               for label, mask in (("This segment", inside), ("Everyone else", ~inside))
                               for i, step in enumerate(core.STEPS)])
        chart, card = st.columns([3, 2])
        with chart:
            st.altair_chart(alt.Chart(funnel).mark_bar(cornerRadiusEnd=4).encode(
                y=alt.Y("step:N", sort=list(core.STEPS), title=None), yOffset=alt.YOffset("group:N", sort="descending"),
                x=alt.X("share:Q", title="Share of sessions reaching the step", axis=alt.Axis(format="%")),
                color=alt.Color("group:N", title=None, scale=alt.Scale(domain=["This segment", "Everyone else"],
                                                                         range=["#d93a10", "#c9c2be"]),
                                legend=alt.Legend(orient="top")),
                tooltip=["group", "step", alt.Tooltip("share:Q", format=".1%")]).properties(height=330),
                width="stretch")
        with card:
            box = st.container(border=True)
            box.subheader("Experiment card", help=tip("Experiment card"))
            box.metric("Orders lost per week", f"${choice['lost_revenue_per_week']:,.0f}", help=tip("Orders lost per week"))
            a, b = box.columns(2)
            a.metric("Continue today", f"{choice['pass_rate']:.0%}", f"{choice['pass_rate'] - choice['others']:.0%} vs others",
                     help=tip("Continue today"))
            b.metric("Visitors per group", f"{choice['test_visitors_per_group']:,}", help=tip("Visitors per group"))
            box.write(ui.md(f"Split {choice['segment']} visitors in two for {choice['test_weeks']} weeks. Change the "
                            f"{choice['step']} step for one half and compare how many continue."))
            box.caption("A gap shows where to look, not why. The test shows whether a fix works.")
    else:
        st.success("No segment falls clearly behind.")

    st.subheader("Where every segment stands", help=tip("Where every segment stands"))
    cells = []
    for name, values in core.DIMENSIONS.items():
        for value in values:
            mask = frame[name] == value
            for i, step in enumerate(core.STEPS[1:]):
                here, rest = reached[mask & (reached >= i)], reached[~mask & (reached >= i)]
                if len(here) and len(rest):
                    cells.append({"segment": f"{name}: {value}", "step": step,
                                  "gap": float((here > i).mean() - (rest > i).mean())})
    heat = alt.Chart(pd.DataFrame(cells)).encode(
        x=alt.X("step:N", sort=list(core.STEPS), title="Step reached", axis=alt.Axis(labelAngle=0, orient="top")),
        y=alt.Y("segment:N", title=None), tooltip=["segment", "step", alt.Tooltip("gap:Q", format="+.1%")])
    st.altair_chart((heat.mark_rect(stroke="white", strokeWidth=2).encode(
        color=alt.Color("gap:Q", title="Gap to others", scale=alt.Scale(scheme="redblue", domainMid=0),
                        legend=alt.Legend(format="+%")))
        + heat.mark_text().encode(text=alt.Text("gap:Q", format="+.0%"))).properties(height=300), width="stretch")

    st.divider()
    st.subheader("Brief", help=tip("Brief"))
    ui.brief(result)

with scout:
    chat.render(solved, NOTES, figures, PROBLEM, result["facts"], ui.connect())
