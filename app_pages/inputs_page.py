# -*- coding: utf-8 -*-
import pandas as pd
import streamlit as st

from core import inputs, model as m, ui

ss = st.session_state
p = ss.proj["p"]
st.markdown("지금 화면의 숫자는 **가상의 예시 단지**입니다. 내 단지의 값으로 바꾸면 모든 화면이 함께 바뀝니다. "
            "입력칸의 물음표에 값의 출처가 있고, **예시값**으로 적힌 것은 꼭 바꿔 주세요.")

# 편집 중에는 표의 바탕 자료를 바꾸지 않는다(바꾸면 입력이 사라짐). 다른 화면에서 돌아왔을 때만 최신 값으로 새로 연다.
if ss.last_page != "" or "base_tables" not in ss:
    ss.base_tables = {k: pd.DataFrame(p[k], columns=list(c)) for k, c in
                      (("existing", inputs.EXISTING_COLS), ("new", inputs.NEW_COLS))}
    ss.table_ver = ss.get("table_ver", 0) + 1

num = st.column_config.NumberColumn
st.subheader("기존 평형")
old = st.data_editor(ss.base_tables["existing"], key=f"ex_{ss.table_ver}", num_rows="dynamic", hide_index=True,
                     alt="기존 평형별 세대수와 종전평가액", column_config={
    "name": st.column_config.TextColumn("이름", required=True),
    "area": num("전용면적 ㎡", min_value=1.0, format="%.1f", required=True),
    "units": num("세대수", min_value=1, step=1, required=True),
    "value": num("종전평가액 억원/세대", min_value=0.01, format="%.2f", required=True)})
st.subheader("신축 평형")
new = st.data_editor(ss.base_tables["new"], key=f"nw_{ss.table_ver}", num_rows="dynamic", hide_index=True,
                     alt="신축 평형별 세대수와 분양가", column_config={
    "name": st.column_config.TextColumn("이름", required=True),
    "area": num("전용 ㎡", width=80, min_value=1.0, format="%.1f", required=True),
    "supply": num("공급 ㎡", width=80, min_value=1.0, format="%.1f", required=True),
    "total": num("총세대", width=80, min_value=0, step=1, required=True),
    "member": num("조합원", width=80, min_value=0, step=1, required=True, default=0),
    "rent": num("공공임대", width=80, min_value=0, step=1, required=True, default=0),
    "sale": num("공공분양", width=80, min_value=0, step=1, required=True, default=0),
    "price": num("분양가 만원/3.3㎡", width=140, min_value=1.0, format="%.0f", required=True)})
p["existing"] = inputs.clean_rows(old.to_dict("records"), inputs.EXISTING_COLS)
p["new"] = inputs.clean_rows(new.to_dict("records"), inputs.NEW_COLS)
for k, tbl in (("old", "existing"), ("new", "new")):
    ss.proj["h"][k] = max(0, min(ss.proj["h"][k], len(p[tbl]) - 1))
st.caption("일반분양 세대수 = 총세대 − 조합원 − 공공임대 − 공공분양. 분양가는 일반분양 기준이고, 조합원 분양가는 수입 탭의 비율로 정합니다.")
checks = st.container()

groups = {}
for k, d in inputs.DEFAULTS["params"].items():
    groups.setdefault(d["group"], []).append(k)
for tab, (g, keys) in zip(st.tabs(list(groups)), groups.items()):
    with tab:
        cols = st.columns(3)
        for i, k in enumerate(keys):
            with cols[i % 3]:
                ui.field("p", k)
        if g == "일정·금융":
            a, b = st.columns(2)
            with a:
                ui.pay_field("pay_general", "일반분양")
            with b:
                ui.pay_field("pay_member", "조합원 분담금")

with checks:
    err, warn = m.check(p)
    for x in err:
        st.error(x, icon=":material/error:")
    for x in warn:
        st.warning(x, icon=":material/warning:")
    if not err:
        f = m.far_check(p)
        with st.container(horizontal=True):
            st.metric("일반분양", f"{sum(m.general_units(t) for t in p['new']):,.0f}세대", border=True)
            st.metric("계획 용적률", f"{f['far_used']:.1f}%", border=True, help=f"허용 {f['far_allowed']:g}%")
            st.metric("공공주택", f"{f['public_given']:,.0f}㎡", border=True, help=f"의무 {f['public_required']:,.0f}㎡")
            st.metric("총연면적", f"{m.gross_area(p):,.0f}㎡", border=True, help="공사비를 매기는 면적(지하 포함)")
