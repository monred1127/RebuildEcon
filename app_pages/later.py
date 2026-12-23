# -*- coding: utf-8 -*-
import altair as alt
import pandas as pd
import streamlit as st

from core import future as f, model as m, ui

ss = st.session_state
p, h, k = ss.proj["p"], ss.proj["h"], ss.proj["c"]
res = ui.result()
ui.warnings(res)
c = ui.colors()
top = st.container()

st.subheader("조건 바꿔 보기")
cols = st.columns(3)
with cols[0]:
    ui.field("c", "gen_years", max_value=60)
    ui.field("h", "growth")
with cols[1]:
    ui.field("c", "far_future", max_value=1000.0)
    ui.field("c", "cost_growth")
with cols[2]:
    ui.field("c", "infl")
    ui.field("c", "life_new", min_value=1.0)

with top:
    n = int(k["gen_years"])
    try:
        now, wait, again = (f.one(p, h, k, x) for x in f.CASES)
        sc = f.scenarios(p, h, k)
        last = f.lasting(p, res, h, k)
    except m.ModelError as ex:
        st.error(str(ex), icon=":material/error:")
        st.stop()
    v_wait, n_wait = f.verdict(wait["남는 값"], [x[3]["미루기"] for x in sc[1:]])
    v_again, n_again = f.verdict(again["남는 값"], [x[3]["다시"] for x in sc[1:]])
    total = len(sc) - 1
    kept = dict(last).get(n)

    st.markdown(f"'{n}년 후에도 재건축의 가치가 있을까'는 세 가지 질문으로 나뉩니다. 내 세대 하나 기준이며, 금액은 오늘 물가입니다.")
    with st.container(horizontal=True):
        st.metric(f"지금 재건축한 이득이 {n}년 뒤에도 남나", "계산 안 됨" if kept is None else f"{kept:+.2f}억원",
                  "사업이 끝나기 전" if kept is None else "그대로 살 때보다 유리" if kept >= 0 else "그대로 살 때보다 불리",
                  delta_color="off", delta_arrow="off", border=True,
                  help="재건축하지 않고 계속 사는 것과의 차이. '재건축·리모델링·유지' 화면과 같은 계산으로, 할인율을 적용한 오늘 가치입니다.")
        st.metric(f"{n}년 미뤘다가 재건축하면", f"{wait['남는 값']:+.2f}억원", v_wait, delta_color="off", delta_arrow="off",
                  border=True, help="오르는 집값 − 드는 돈")
        st.metric(f"새 아파트를 준공 {n}년 뒤 또 재건축하면", f"{again['남는 값']:+.2f}억원", v_again, delta_color="off",
                  delta_arrow="off", border=True, help="오르는 집값 − 드는 돈")
    grow = again["일반분양"] >= 0.5
    st.markdown(
        f"**또 재건축할 때가 다른 이유는 용적률입니다.** 이번에는 전체의 {now['일반분양 비중'] * 100:.0f}%인 "
        f"{now['일반분양']:,.0f}세대를 일반분양해 공사비를 나눠 내지만, 다음에는 이미 {again['용적률 전']:.0f}%까지 지어 놓아 "
        + (f"일반분양이 {again['일반분양']:,.0f}세대({again['일반분양 비중'] * 100:.0f}%)입니다. " if grow else "새로 팔 집이 없습니다. ")
        + f"그래서 분담금이 {ui.eok(now['분담금'])}에서 {ui.eok(again['분담금'])}으로 바뀝니다.")

    st.subheader("세 경우를 같은 잣대로")
    rows = [("사업 시작", "지금", f"{n}년 뒤", f"{again['시작']:.0f}년 뒤"),
            ("짓고 난 용적률", *(f"{x['용적률']:.0f}%" for x in (now, wait, again))),
            ("일반분양", *(f"{x['일반분양']:,.0f}세대" for x in (now, wait, again))),
            ("비례율", *(f"{x['비례율']:.1f}%" for x in (now, wait, again))),
            ("오르는 집값", *(f"{x['오르는 집값']:+.2f}억" for x in (now, wait, again))),
            ("분담금", *(f"{-x['분담금']:+.2f}억" for x in (now, wait, again))),
            ("이자·월세·이사", *(f"{-x['부대']:+.2f}억" for x in (now, wait, again))),
            ("남는 값", *(f"{x['남는 값']:+.2f}억" for x in (now, wait, again)))]
    st.dataframe(pd.DataFrame(rows, columns=["항목", "지금 재건축", "미뤘다가", "또 재건축"]), hide_index=True,
                 alt="세 경우의 비교")
    st.caption("남는 값 = 오르는 집값 − 분담금 − 이자·월세·이사비. 30년 뒤 제도를 알 수 없어 재건축부담금은 세 경우 모두 뺐고, "
               "할인하지 않아 '내 세대' 화면의 손익과는 값이 다릅니다.")

    st.subheader("앞날이 달라지면")
    st.markdown(f"다른 네 가지 앞날 가운데 남는 값이 0 이상인 경우는 **미뤘다가 재건축 {n_wait}/{total}**, "
                f"**또 재건축 {n_again}/{total}**입니다. 각 앞날의 확률은 알 수 없습니다.")
    st.dataframe(pd.DataFrame([(a, v["미루기"], v["다시"], g, cg) for a, g, cg, v in sc],
                              columns=["앞날", "미뤘다가", "또 재건축", "집값 %/년", "공사비 %/년"]),
                 hide_index=True, alt="집값과 공사비 상승률에 따른 남는 값", column_config={
                     "집값 %/년": st.column_config.NumberColumn(format="%.2f"),
                     "공사비 %/년": st.column_config.NumberColumn(format="%.2f"),
                     "미뤘다가": st.column_config.NumberColumn("미뤘다가(억원)", format="%+.2f"),
                     "또 재건축": st.column_config.NumberColumn("또 재건축(억원)", format="%+.2f")})
    st.caption("과거 추세: 서울 아파트값 [1987~2025년 연평균 6.17%](https://www.hankyung.com/article/2026021337946), 건설공사비지수 "
               "[2000~2020년 연평균 약 4%](https://www.khan.co.kr/article/202410060600021). 두 기간이 다르고, 과거가 되풀이된다는 "
               "뜻은 아닙니다. 상승률의 작은 차이도 수십 년 쌓이면 결과를 뒤집습니다.")

    st.subheader("또 재건축하려면 필요한 조건")
    far, gr = f.needed_far(p, h, k), f.needed_growth(p, h, k, "다시")
    with st.container(horizontal=True):
        st.metric("허용 용적률", "1,000%로도 부족" if far is None else f"{far:,.0f}%",
                  f"지금 짓는 용적률 {again['용적률 전']:.0f}%", delta_color="off", delta_arrow="off", border=True,
                  help="다른 조건이 지금 입력값과 같을 때 남는 값이 0이 되는 용적률")
        st.metric("집값 상승률", "연 15%로도 부족" if gr is None else "연 0%로도 충분" if gr == 0 else f"연 {gr:.1f}%",
                  f"공사비가 연 {k['cost_growth']:g}% 오를 때", delta_color="off", delta_arrow="off", border=True,
                  help="허용 용적률과 공사비 상승률이 지금 입력값과 같을 때 남는 값이 0이 되는 집값 상승률")
    st.caption("둘 중 하나만 충족하면 되는 조건입니다. 서울시는 2024년 고밀 단지에 법적상한의 "
               "[최대 120%](https://m.go.seoul.co.kr/news/2024/03/28/20240328008003)까지 허용하는 방안을 발표했습니다. "
               "제3종일반주거지역이라면 약 360%입니다.")

    st.subheader("지금 재건축한 이득은 언제까지 가나")
    neg = next((y for y, v in last if v < 0), None)
    if neg is None:
        st.markdown(f"{last[-1][0]}년까지 봐도 재건축이 그대로 사는 것보다 유리합니다.")
    elif neg == last[0][0]:
        st.markdown("재건축이 끝나는 때부터 그대로 사는 것보다 불리합니다.")
    else:
        st.markdown(f"재건축이 그대로 사는 것보다 유리한 기간은 지금부터 **{neg - 1}년까지**입니다. "
                    "새 집의 시세 차이가 해마다 줄어든다고 봤기 때문입니다.")
    d = pd.DataFrame(last, columns=["년", "이득"])
    d["표기"] = d["이득"].map(lambda x: f"{x:+.2f}억원")
    x = alt.X("년:Q", title="지금부터 몇 년", scale=alt.Scale(domain=[last[0][0], last[-1][0]], nice=False),
              axis=alt.Axis(grid=False, format="d"))
    line = alt.Chart(d).mark_line(strokeWidth=2, color=c["series"][0]).encode(x=x, y=alt.Y("이득:Q", title="유지 대비(억원, 오늘 가치)"))
    near = alt.selection_point(nearest=True, on="pointerover", fields=["년"], empty=False)
    dot = alt.Chart(d).mark_point(size=90, filled=True, color=c["series"][0]).encode(
        x=x, y="이득:Q", tooltip=["년", "표기"], opacity=alt.condition(near, alt.value(1), alt.value(0))).add_params(near)
    zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=c["ink"], strokeDash=[6, 4]).encode(y="y:Q")
    layers = line + zero + dot
    if kept is not None:
        mark = d[d["년"] == n]
        layers += alt.Chart(mark).mark_point(size=90, filled=True, color=c["series"][0], stroke=c["surface"], strokeWidth=2,
                                             opacity=1).encode(x=x, y="이득:Q")
        layers += alt.Chart(mark).mark_text(dy=-16 if kept >= 0 else 18, align="left" if kept >= 0 else "right",
                                                  color=c["ink"]).encode(
            x=x, y="이득:Q", text=alt.value(f"{n}년 {kept:+.2f}억원"))
    st.altair_chart(layers.properties(height=280), alt="분석기간별 재건축의 유지 대비 이득")

    with st.expander("이 판단의 한계", icon=":material/info:"):
        st.markdown(f"""
- **30년 뒤의 규제·집값·공사비는 예측이 아니라 가정입니다.** 결론보다 어떤 조건에서 뒤집히는지를 봐 주세요.
- 새 집의 시세 차이는 {k['life_new']:g}년 동안 고르게 사라진다고 봤습니다. 실제로는 재건축 기대나 위치에 따라 달라집니다.
- 지금 집의 시세에는 재건축 기대가 들어 있을 수 있습니다. 용적률을 다 쓴 새 아파트는 그 기대가 작아, 30년 뒤 값이 이 계산보다 낮을 수 있습니다.
- '미뤘다가 재건축'에는 그동안의 수선비, 안전 문제, 불편이 들어 있지 않습니다.
- 또 재건축할 때는 모든 세대가 같은 평형을 돌려받고, 공공임대도 같은 조건으로 참여한다고 봤습니다.
- 수요도 바뀝니다. 서울 가구 수는 2022년 408.1만에서 [2038년 427.6만으로 정점](https://v.daum.net/v/06o6CBwM7D)을 찍고 2052년 396.8만으로 줄어들
  전망입니다(통계청, 2024년 발표). 이 전망을 집값에 자동으로 반영하지는 않으니 상승률을 낮춰 확인해 보세요.
""")
