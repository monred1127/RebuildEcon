# -*- coding: utf-8 -*-
import altair as alt
import pandas as pd
import streamlit as st

from core import inputs, model as m, ui

ss = st.session_state
p, h, k = ss.proj["p"], ss.proj["h"], ss.proj["c"]
res = ui.result()
ui.warnings(res)
c = ui.colors()
top = st.container()

st.subheader("비교 조건")
main = ["horizon", "market_rm", "rm_cost", "rm_area_pct", "rm_extra_pct", "infl"]
cols = st.columns(3)
for i, key in enumerate(main):
    with cols[i % 3]:
        ui.field("c", key, **({"max_value": 60} if key == "horizon" else {"max_value": 15.0} if key == "rm_extra_pct"
                              else {"min_value": 1.0} if key in ("market_rm", "rm_cost") else {}))
with st.expander("수선비·에너지·탄소 가정", icon=":material/settings:"):
    cols = st.columns(3)
    later = ("gen_years", "far_future", "cost_growth")        # '30년 뒤 가치' 화면에서만 쓰는 값
    for i, key in enumerate(x for x in inputs.DEFAULTS["compare"] if x not in main and x not in later):
        with cols[i % 3]:
            ui.field("c", key, **({"min_value": 1.0} if key.startswith("life") else {}))

with top:
    try:
        out = m.compare(p, res, h, k)
    except m.ModelError as ex:
        st.error(str(ex), icon=":material/error:")
        st.stop()
    best = max(out, key=lambda n: out[n]["순가치"])
    second = sorted((v["순가치"] for v in out.values()), reverse=True)[1]
    st.markdown(f"지금 가정으로 {k['horizon']}년을 보면 **{best}** 쪽이 가장 유리합니다. 다음 안과의 차이는 "
                f"**{out[best]['순가치'] - second:.2f}억원**이에요. 모두 내 세대 하나, 오늘 가치 기준입니다.")
    if (out["재건축"]["유지 대비"] >= 0) != (m.household(p, res, h)["npv"] >= 0):
        st.info("'내 세대'의 결론과 방향이 다릅니다. 거기서는 **지금 파는 것**과 비교해 입주 때 집값으로 평가했고, 여기서는 "
                f"**{k['horizon']}년 동안 계속 사는 것**끼리 비교하며 신축 프리미엄이 해마다 줄어든다고 봤기 때문입니다.",
                icon=":material/info:")
    with st.container(horizontal=True):
        for n, v in out.items():
            st.metric(n, f"{v['순가치']:,.2f}억원", None if n == "유지" else f"유지 대비 {v['유지 대비']:+.2f}억원",
                      delta_color="off", delta_arrow="off", border=True,
                      help="기간 말 집값 + 더 좋은 집에 사는 가치 − 모든 비용")
    st.subheader("무엇으로 이루어졌나")
    parts = ["자산가치", "거주가치 차이", "공사·분담금", "이자·월세·이사", "재건축부담금", "수선", "에너지", "순가치"]
    sign = {"자산가치": 1, "거주가치 차이": 1, "순가치": 1}
    tbl = pd.DataFrame({n: [v[x] * sign.get(x, -1) for x in parts] for n, v in out.items()},
                       index=["기간 말 집값", *parts[1:]])
    st.dataframe(tbl, alt="세 가지 선택의 현재가치 구성(억원)",
                 column_config={n: st.column_config.NumberColumn(format="%+.2f") for n in tbl.columns})
    st.caption("오늘 가치로 환산한 억원. 음수는 비용입니다. 리모델링은 재건축과 달리 이주비 대출을 넣지 않았습니다.")

    st.subheader(f"{k['horizon']}년 동안의 탄소")
    df = pd.DataFrame([(n, g, v[g]) for n, v in out.items() for g in ("내재탄소", "운영탄소")], columns=["선택", "구분", "값"])
    df["표기"] = df["값"].map(lambda x: f"{x:,.1f}톤")
    names = list(out)
    bar = alt.Chart(df).mark_bar(size=22, stroke=c["surface"], strokeWidth=2).encode(
        y=alt.Y("선택:N", sort=names, title=None), x=alt.X("값:Q", title="tCO2e (한 세대)"),
        color=alt.Color("구분:N", scale=alt.Scale(domain=["내재탄소", "운영탄소"], range=c["series"][:2]),
                        legend=alt.Legend(orient="top", title=None, symbolStrokeWidth=0)), tooltip=["선택", "구분", "표기"])
    tot = pd.DataFrame({"선택": names, "합": [out[n]["탄소 합계"] for n in names]})
    tot["표기"] = tot["합"].map(lambda x: f"{x:,.0f}톤")
    text = alt.Chart(tot).mark_text(align="left", dx=6, color=c["ink"]).encode(
        y=alt.Y("선택:N", sort=names), x="합:Q", text="표기")
    st.altair_chart((bar + text).properties(height=250), alt="선택별 내재탄소와 운영탄소")
    low = min(out, key=lambda n: out[n]["탄소 합계"])
    st.caption(f"이 가정에서는 {low}의 탄소가 가장 적습니다. 신축·철거·리모델링의 내재탄소 값은 출처 없는 예시값이라 "
               "순위 판단에는 실제 자재 자료가 필요합니다.")
