# -*- coding: utf-8 -*-
"""재건축 경제성 분석. 실행: streamlit run app.py"""
import json
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from core import export, inputs, model as m  # noqa: E402

st.set_page_config(page_title="재건축 경제성 분석", page_icon=":material/apartment:", layout="wide")
ss = st.session_state
ss.setdefault("proj", inputs.default_project())
ss.setdefault("rev", 0)                 # 파일을 불러오거나 초기화하면 올라가 입력칸을 새로 만든다
ss.setdefault("last_page", None)


@st.cache_data(show_spinner=False, max_entries=8)
def excel(project_json):
    """결과 엑셀. 입력값이 같으면 다시 만들지 않는다."""
    return export.workbook(json.loads(project_json))


def reset():
    ss.proj, ss.rev, ss.last_page = inputs.default_project(), ss.rev + 1, None


def load():
    f = ss.get(f"up_{ss.rev}")
    if f is None:
        return
    try:
        ss.proj = inputs.loads(f.getvalue().decode("utf-8-sig"))
        ss.rev, ss.last_page = ss.rev + 1, None
        ss.load_msg = (True, f"'{ss.proj['name']}' 파일을 불러왔습니다.")
    except (ValueError, UnicodeDecodeError) as ex:
        ss.load_msg = (False, f"불러오지 못했습니다. {ex}")


page = st.navigation([
    st.Page("app_pages/inputs_page.py", title="단지 입력", icon=":material/edit:", default=True),
    st.Page("app_pages/project.py", title="조합 사업성", icon=":material/account_balance:"),
    st.Page("app_pages/home.py", title="내 세대", icon=":material/home:"),
    st.Page("app_pages/risk.py", title="민감도", icon=":material/tune:"),
    st.Page("app_pages/options.py", title="재건축·리모델링·유지", icon=":material/compare_arrows:"),
    st.Page("app_pages/later.py", title="30년 뒤 가치", icon=":material/history:"),
    st.Page("app_pages/evidence.py", title="검증과 출처", icon=":material/fact_check:"),
])

with st.sidebar:
    ss.proj["name"] = st.text_input("단지 이름", value=ss.proj["name"], key=f"name_{ss.rev}", max_chars=60)
    slot = st.container()
    with st.expander("저장·불러오기", icon=":material/save:"):
        files = st.container()
        st.file_uploader("저장한 파일 불러오기", type="json", key=f"up_{ss.rev}", on_change=load)
        st.button("예시 단지로 초기화", on_click=reset, icon=":material/restart_alt:")
    if "load_msg" in ss:
        good, text = ss.pop("load_msg")
        (st.success if good else st.error)(text)

st.title(page.title)
page.run()
ss.last_page = page.url_path

with slot:                              # 입력 화면에서 바꾼 값이 바로 반영되도록 페이지 뒤에 그린다
    try:
        r = m.run(ss.proj["p"])
        hh = m.household(ss.proj["p"], r, ss.proj["h"])
        with st.container(border=True):
            st.metric("비례율", f"{r['ratio'] * 100:.1f}%", help="(총수입 − 총사업비) ÷ 종전자산. 100%보다 낮으면 권리가액이 "
                      "평가액보다 작아져 분담금이 늘어납니다.")
            st.metric("내 분담금" if hh["contrib"] >= 0 else "내 환급금", f"{abs(hh['contrib']):,.2f}억원")
        xls = excel(inputs.dumps(ss.proj))
    except m.ModelError:
        st.error("입력을 확인해 주세요.", icon=":material/error:")
        xls = None
with files:
    safe = "".join(ch for ch in ss.proj["name"] if ch.isalnum() or ch in " _-").strip() or "재건축"
    st.download_button("입력값 저장(JSON)", inputs.dumps(ss.proj), f"{safe}.json", "application/json",
                       icon=":material/download:", on_click="ignore")
    if xls:
        st.download_button("결과 엑셀 저장", xls, f"{safe}_결과.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           icon=":material/table_view:", on_click="ignore")
