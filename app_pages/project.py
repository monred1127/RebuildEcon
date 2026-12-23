# -*- coding: utf-8 -*-
import altair as alt
import pandas as pd
import streamlit as st

from core import inputs, model as m, ui

p = st.session_state.proj["p"]
res = ui.result()
ui.warnings(res)
c = ui.colors()
ratio = res["ratio"] * 100
with st.container(horizontal=True):
    st.metric("비례율", f"{ratio:.1f}%", border=True, help="(총수입 − 총사업비) ÷ 종전자산")
    st.metric("총수입", ui.eok(res["revenue_total"]), border=True)
    st.metric("총사업비", ui.eok(res["cost_total"]), border=True)
    st.metric("종전자산", ui.eok(res["prior"]), border=True, help="현금청산 세대 제외")
    st.metric("최대 사업비 대출", ui.eok(res["peak_loan"]), border=True, help="조합 현금이 가장 모자라는 때의 대출잔액")
if ratio < 100:
    st.markdown(f"비례율이 100%보다 낮아, 평가액 10억원인 집의 권리가액은 **{ratio / 10:.2f}억원**으로 줄어듭니다.")
else:
    st.markdown(f"비례율이 100% 이상이어서, 평가액 10억원인 집의 권리가액은 **{ratio / 10:.2f}억원**입니다.")

a, b = st.columns(2)
with a:
    st.subheader("수입")
    ui.bars({k: v for k, v in res["revenue"].items() if v}, "억원", "항목별 총수입")
with b:
    st.subheader("사업비")
    ui.bars(dict(sorted(((k, v) for k, v in res["cost"].items() if v), key=lambda x: -x[1])), "억원", "항목별 총사업비")

st.subheader("사업비가 실제 재건축과 같은 비중이라면")
h = st.session_state.proj["h"]
price = m.unit_price(p, p["new"][h["new"]], True)
line_of = lambda name, share, r: {"사례": name, "공사비 비중": share * 100, "총사업비": res["cost"]["공사비"] / share,
                                  "비례율": r * 100, "내 분담금": m.contribution(h["value"], price, r)}
own = res["cost"]["공사비"] / res["cost_total"]
cases = [x for x in inputs.CASES["cost_cases"] if x["type"] == "재건축"]
span = [line_of(x["name"], x["build"] / x["total"], m.ratio_at_share(res, x["build"] / x["total"]))
        for x in cases]
tbl = pd.DataFrame([line_of("지금 입력값", own, res["ratio"])] + span).sort_values("공사비 비중", ascending=False)
lo, hi = min(s["비례율"] for s in span), max(s["비례율"] for s in span)
st.markdown(f"공사비는 그대로 두고 **총사업비에서 공사비가 차지하는 비중만** 실제 재건축 {len(span)}곳에 맞추면 "
            f"비례율은 **{lo:.0f}~{hi:.0f}%** 사이입니다. 공사비 말고 드는 돈이 단지마다 그만큼 크게 다릅니다.")
st.dataframe(tbl, hide_index=True, alt="실제 재건축의 공사비 비중을 적용한 비례율과 분담금", column_config={
    "공사비 비중": st.column_config.NumberColumn(format="%.0f%%"),
    "총사업비": st.column_config.NumberColumn("총사업비(억원)", format="%,.0f"),
    "비례율": st.column_config.NumberColumn(format="%.1f%%"),
    "내 분담금": st.column_config.NumberColumn("내 분담금(억원)", format="%+.2f")})
st.caption("예측 구간이 아니라 비교용 눈금입니다. 비중이 낮은 여의도 대교는 나머지 내역이 공개되지 않아 이유를 알 수 없습니다. "
           "조합의 사업비 내역을 받으면 '단지 입력'의 비율과 추가 비용에 넣어 이 폭을 없앨 수 있습니다.")

st.subheader("연도별 현금흐름")
st.markdown("0보다 위는 들어오는 돈, 아래는 나가는 돈입니다.")
rows = m.yearly(p, res)
GROUP = {"일반분양": "일반·공공·상가 수입", "공공주택 인수": "일반·공공·상가 수입", "상가 일반분양": "일반·공공·상가 수입",
         "조합원 분담금(순)": "조합원 분담금", "공사비": "공사비", "사업비 대출이자": "금융비", "이주비 이자": "금융비"}
order = ["일반·공공·상가 수입", "조합원 분담금", "공사비", "금융비", "그 밖의 사업비"]
long = {}
for r in rows:
    for k in res["flows"]:
        key = (f"{r['연차']}년차", GROUP.get(k, "그 밖의 사업비"))
        long[key] = long.get(key, 0) + r[k]
df = pd.DataFrame([(y, g, v, order.index(g)) for (y, g), v in long.items()], columns=["연차", "구분", "금액", "순서"])
df["표기"] = df["금액"].map(ui.eok)
yrs = [f"{r['연차']}년차" for r in rows]
x = alt.X("연차:N", sort=yrs, title=None, axis=alt.Axis(labelAngle=0))
chart = alt.Chart(df).mark_bar(size=24, stroke=c["surface"], strokeWidth=1).encode(
    x=x, y=alt.Y("금액:Q", title="억원"),
    color=alt.Color("구분:N", scale=alt.Scale(domain=order, range=c["series"]), sort=order,
                    legend=alt.Legend(orient="top", title=None, columns=2, symbolStrokeWidth=0)),
    order="순서:Q", tooltip=["연차", "구분", "표기"])
st.altair_chart(chart.properties(height=320), alt="연도별 조합 수입과 지출")

bal = pd.DataFrame({"연차": yrs, "잔액": [r["누적 잔액"] for r in rows]})
bal["표기"] = bal["잔액"].map(ui.eok)
line = alt.Chart(bal).mark_line(strokeWidth=2, color=c["series"][0], point=alt.OverlayMarkDef(size=70, color=c["series"][0]))
zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=c["ink"]).encode(y="y:Q")
st.markdown("**연말 조합 현금 잔액** (음수는 사업비 대출)")
st.altair_chart((zero + line.encode(x=x, y=alt.Y("잔액:Q", title="억원"), tooltip=["연차", "표기"])).properties(height=200),
                alt="연말 조합 현금 잔액. 사업이 끝나면 0이 된다")
st.caption("비례율·분담금·금융비를 함께 풀었기 때문에 마지막 해의 잔액은 0원입니다.")
with st.expander("연도별 표 보기", icon=":material/table:"):
    t = pd.DataFrame(rows)
    st.dataframe(t, hide_index=True, alt="연도별 현금흐름 표(억원)", column_config={
        k: st.column_config.NumberColumn(format="%,.0f") for k in t.columns if k not in ("연차", "단계")})

st.subheader("평형별 분담금")
st.markdown("행은 지금 집, 열은 신청할 평형입니다. **양수는 더 낼 돈, 음수는 돌려받을 돈**(억원)이에요.")
mat = pd.DataFrame(m.matrix(p, res), index=[e["name"] for e in p["existing"]],
                   columns=[f"{i + 1}. {t['name']}" for i, t in enumerate(p["new"])])
lim = max(0.01, mat.abs().to_numpy().max())


def tint(v):
    rgb = "236,70,71" if v > 0 else "37,125,224"
    return f"background-color: rgba({rgb},{min(1, abs(v) / lim) * .35:.2f})"


st.dataframe(mat.style.map(tint), alt="기존 평형과 신축 평형별 분담금(억원)",
             column_config={k: st.column_config.NumberColumn(format="%+.2f") for k in mat.columns})
st.caption("종전평가액은 표의 평형 평균을 썼습니다. 층·향에 따라 달라지는 내 집 값은 '내 세대'에서 넣으세요.")
