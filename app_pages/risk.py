# -*- coding: utf-8 -*-
import altair as alt
import pandas as pd
import streamlit as st

from core import model as m, ui

ss = st.session_state
p, h = ss.proj["p"], ss.proj["h"]
res = ui.result()
ui.warnings(res)
c = ui.colors()


def f_ratio(q):
    return m.run(q)["ratio"] * 100


def f_mine(q, r=None):
    r = r or m.run(q)
    return m.contribution(h["value"], m.unit_price(q, q["new"][h["new"]], True), r["ratio"])


view = st.segmented_control("무엇을 볼까요?", ["비례율(%)", "내 분담금(억원)"], default="비례율(%)", required=True,
                            key="risk_view")
is_ratio = view.startswith("비례율")
metric, now = (f_ratio, res["ratio"] * 100) if is_ratio else (f_mine, f_mine(p, res))
fmt = (lambda v: f"{v:.1f}%") if is_ratio else (lambda v: f"{v:+.2f}")

st.subheader("공사비와 일반분양가가 함께 바뀌면")
st.markdown("조합원 분양가는 그대로 두고 **일반분양가만** 바꾼 결과입니다. 가운데가 지금 입력값이에요.")
steps = [-20, -10, 0, 10, 20]


def step(s):
    return "지금" if s == 0 else f"{s:+d}%"


rows = []
for cost in steps:
    for price in steps:
        q = m.with_(p, build_cost=p["build_cost"] * (1 + cost / 100), gen_mult=1 + price / 100)
        rows.append((step(cost), step(price), metric(q)))
df = pd.DataFrame(rows, columns=["공사비", "일반분양가", "값"])
df["표기"] = df["값"].map(fmt)
mid = 100 if is_ratio else 0
span = max(0.01, (df["값"] - mid).abs().max())
rng = [c["neg"], c["mid"], c["pos"]] if is_ratio else [c["pos"], c["mid"], c["neg"]]
lab = [step(s) for s in steps]
base = alt.Chart(df).encode(x=alt.X("일반분양가:N", sort=lab, axis=alt.Axis(labelAngle=0)), y=alt.Y("공사비:N", sort=lab))
rect = base.mark_rect(stroke=c["surface"], strokeWidth=2, opacity=.75).encode(
    color=alt.Color("값:Q", scale=alt.Scale(domain=[mid - span, mid, mid + span], range=rng), legend=None),
    tooltip=["공사비", "일반분양가", "표기"])
ink = "#efefef" if c is ui.DARK else "#191919"
st.altair_chart((rect + base.mark_text(fontSize=14, color=ink).encode(text="표기")).properties(height=300),
                alt=f"공사비와 일반분양가에 따른 {view}")
st.caption("파란색은 조합원에게 유리한 쪽, 붉은색은 불리한 쪽입니다. " + ("기준은 100%." if is_ratio else "기준은 0원."))

st.subheader("무엇이 결과를 가장 많이 흔드나")
t = pd.DataFrame(m.tornado(p, metric))
t["작을 때"], t["클 때"] = t["low"].map(fmt), t["high"].map(fmt)
names = list(t["name"])
long = pd.concat([pd.DataFrame({"변수": t["name"], "방향": n, "시작": now, "끝": t[k], "표기": t[k].map(fmt)})
                  for n, k in (("값이 작아질 때", "low"), ("값이 커질 때", "high"))])
bar = alt.Chart(long).mark_bar(size=18, cornerRadius=3).encode(
    y=alt.Y("변수:N", sort=names, title=None, axis=alt.Axis(labelLimit=200)),
    x=alt.X("시작:Q", title=view, scale=alt.Scale(zero=False)), x2="끝:Q",
    color=alt.Color("방향:N", scale=alt.Scale(domain=["값이 작아질 때", "값이 커질 때"], range=c["series"][:2]),
                    legend=alt.Legend(orient="top", title=None)), tooltip=["변수", "방향", "표기"])
rule = alt.Chart(pd.DataFrame({"x": [now]})).mark_rule(color=c["ink"], strokeDash=[6, 4], strokeWidth=1.5).encode(x="x:Q")
st.altair_chart((bar + rule).properties(height=260), alt=f"변수별 {view} 변화 폭")
st.caption(f"점선은 지금 값({fmt(now)})입니다. 흔드는 폭은 비교를 위한 가정이며 실제로 그만큼 변할 확률을 뜻하지 않습니다.")
with st.expander("표로 보기", icon=":material/table:"):
    st.dataframe(t[["name", "작을 때", "클 때"]].rename(columns={"name": "변수"}), hide_index=True, alt="변수별 결과 표")

st.subheader("본전이 되는 일반분양가")
gen = sum(m.general_units(x) * x["supply"] for x in p["new"])
avg = sum(m.general_units(x) * x["supply"] * x["price"] for x in p["new"]) / gen if gen > 0 else 0
if gen <= 0:
    st.info("일반분양 세대가 없어 계산하지 않습니다.", icon=":material/info:")
else:
    with st.container(horizontal=True):
        for name, target, fn in (("비례율 100%", 100, f_ratio), ("내 분담금 0원", 0, f_mine)):
            k = m.breakeven_general(p, target, fn)
            st.metric(f"{name}이 되는 일반분양가", "범위 밖" if k is None else f"{avg * k:,.0f}만원/3.3㎡",
                      None if k is None else f"지금보다 {k * 100 - 100:+.1f}%", delta_color="off", delta_arrow="off",
                      border=True, help="지금의 0.2~5배 사이에 답이 없으면 '범위 밖'으로 표시합니다.")

st.subheader("사업이 늦어지면")
growth = st.slider("늦어지는 동안 공사비 상승률(%/년)", 0.0, 10.0, 5.1, 0.1, key="risk_growth",
                   help="5.1%는 건설공사비지수(2020년 100 → 2026년 7월 138.59)의 연평균입니다. 분양가는 그대로 둡니다.")
d = []
for y in (0, 1, 2, 3):
    q = m.delayed(p, y, growth)
    r = m.run(q)
    d.append({"지연": "예정대로" if y == 0 else f"{y}년 지연", "비례율 %": r["ratio"] * 100,
              "내 분담금 억원": f_mine(q, r), "총사업비 억원": r["cost_total"],
              "대출이자 억원": r["cost"]["사업비 대출이자"]})
st.dataframe(pd.DataFrame(d), hide_index=True, alt="사업 지연에 따른 비례율과 분담금", column_config={
    "비례율 %": st.column_config.NumberColumn(format="%.1f"), "내 분담금 억원": st.column_config.NumberColumn(format="%+.2f"),
    "총사업비 억원": st.column_config.NumberColumn(format="%,.0f"), "대출이자 억원": st.column_config.NumberColumn(format="%,.0f")})
