# -*- coding: utf-8 -*-
import streamlit as st

from core import inputs, model as m, ui

ss = st.session_state
p, h = ss.proj["p"], ss.proj["h"]
res = ui.result()
top = st.container()

st.subheader("내 집 정보")
cols = st.columns(3)
for i, (k, tbl) in enumerate((("old", "existing"), ("new", "new"))):
    with cols[i]:
        n = len(p[tbl])
        h[k] = st.selectbox(inputs.DEFAULTS["household"][k]["label"], range(n), index=min(h[k], n - 1),
                            format_func=lambda j, tbl=tbl: p[tbl][j]["name"], key=f"h_{k}_{ss.rev}")
rest = [k for k in h if k not in ("old", "new", "use_loan", "one_home")]
for i, k in enumerate(rest):
    with cols[(i + 2) % 3]:
        if k in ("market_now", "market_new"):
            ui.field("h", k, min_value=0.01)
        elif k == "growth":
            ui.field("h", k, min_value=-20.0, max_value=20.0)
        else:
            ui.field("h", k)
with st.container(horizontal=True):
    ui.field("h", "use_loan")
    ui.field("h", "one_home")
if abs(h["value"] - p["existing"][h["old"]]["value"]) > 0.3 * p["existing"][h["old"]]["value"]:
    st.warning("내 집 종전평가액이 단지 입력의 평형 평균과 30% 넘게 다릅니다. 평형과 금액을 확인해 주세요.",
               icon=":material/warning:")

x = m.household(p, res, h)
with top:
    ui.warnings(res)
    with st.container(horizontal=True):
        st.metric("분담금" if x["contrib"] >= 0 else "환급금", ui.eok(abs(x["contrib"])), border=True,
                  help="조합원 분양가 − 권리가액")
        st.metric("입주까지 필요한 현금", ui.eok(x["cash_need"]), border=True,
                  help="분담금 + 개인 부담 이자 + 이주 중 월세 + 이사비 + 재건축부담금. 이주비 대출은 갚을 돈이라 뺐습니다.")
        st.metric("지금 파는 것보다", f"{x['npv']:+,.2f}억원", border=True, help="오늘 가치로 환산한 차이. 세금은 넣지 않았습니다.")
        st.metric("연 수익률(IRR)", "계산 불가" if x["irr"] is None else f"{x['irr']:.1f}%", border=True,
                  help="오늘 시세만큼 투자했다고 볼 때의 연 수익률")
    word = "유리" if x["npv"] >= 0 else "불리"
    st.markdown(f"이 가정에서는 지금 파는 것보다 **{abs(x['npv']):.2f}억원 {word}**합니다. 신축 시세(오늘 기준)가 "
                f"**{x['breakeven_new']:.1f}억원**이면 본전이고, 지금 입력값은 {h['market_new']:.1f}억원입니다. "
                f"입주는 약 {x['done_years']:.1f}년 뒤입니다.")

a, b = st.columns(2)
with a:
    st.subheader("분담금 계산")
    st.table({"종전평가액": ui.eok(h["value"]), "× 비례율": f"{res['ratio'] * 100:.2f}%", "= 권리가액": ui.eok(x["right"]),
              "조합원 분양가": ui.eok(x["price"]), "**분양가 − 권리가액**": f"**{ui.burden(x['contrib'])}**"},
             border="horizontal", alt="내 분담금 계산 과정")
with b:
    st.subheader("필요한 현금")
    st.table({"분담금": ui.eok(x["contrib"]), "이주비 이자(개인 부담)": ui.eok(x["interest"]),
              "이주 중 월세": ui.eok(x["rent"]), "이사비(2회)": ui.eok(x["moving"]),
              "재건축부담금": ui.eok(x["rechobi"]), "**합계**": f"**{ui.eok(x['cash_need'])}**"},
             border="horizontal", alt="입주까지 필요한 현금 내역")
    if x["loan"]:
        st.caption(f"이주비 대출 한도는 {ui.eok(x['loan'])}이고 준공 때 갚습니다. 전세보증금으로 쓰면 월세 대신 쓸 수 있어요.")

st.subheader("재건축초과이익 부담금")
rc = x["rc"]
if not p["rechobi_on"]:
    st.info("부담금 적용을 껐습니다(단지 입력 → 재초환).", icon=":material/info:")
st.table({"준공 시점 주택가액": ui.eok(rc["end"]), "− 개시시점 주택가액": ui.eok(rc["start"]),
          f"− 정상 상승분({rc['years']:.1f}년)": ui.eok(rc["normal"]), "− 개발비용": ui.eok(rc["dev"]),
          "= 1인당 초과이익": ui.eok(rc["excess"]), "1인당 부담금": ui.eok(rc["charge"]),
          f"장기보유 감경 {x['relief'] * 100:.0f}%": ui.eok(-rc["charge"] * x["relief"]),
          "**내 부담금**": f"**{ui.eok(x['rechobi'])}**"}, border="horizontal", alt="재건축부담금 계산 과정")
if rc["capped"]:
    st.warning("부과기간은 10년까지입니다. 개시시점 주택가액에는 **준공 10년 전 날짜의 값**을 넣어야 합니다.",
               icon=":material/warning:")
st.caption("현행 법률의 부과율과 감경률을 썼습니다. 개시·준공 시점 가격과 상승률은 가정이어서 실제 고지액과 다를 수 있습니다. "
           "양도세·취득세·보유세는 이 프로그램에 없습니다.")
