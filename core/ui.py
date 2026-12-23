# -*- coding: utf-8 -*-
"""화면 공통 함수: 숫자 표기, 입력 위젯, 차트 색."""
import altair as alt
import pandas as pd
import streamlit as st

from core import inputs, model as m

LIGHT = {"series": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"], "pos": "#257de0", "neg": "#ec4647",
         "mid": "#efefef", "ink": "#666666", "surface": "#ffffff"}
DARK = {"series": ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b"], "pos": "#338ced", "neg": "#eb6263",
        "mid": "#383838", "ink": "#9c9c9c", "surface": "#191919"}


def colors():
    return DARK if st.context.theme.type == "dark" else LIGHT


def eok(x, digits=2):
    """억원 표기. 1조가 넘으면 조 단위로."""
    if abs(x) >= 10000:
        return f"{x / 10000:,.2f}조원"
    if abs(x) >= 100:
        return f"{x:,.0f}억원"
    s = f"{x:,.{digits}f}억원"
    return s.replace("-", "", 1) if float(f"{x:.{digits}f}") == 0 else s


def burden(x):
    """분담금 표기: + 부담, - 환급."""
    return f"{eok(x)} 부담" if x >= 0.005 else f"{eok(-x)} 환급" if x <= -0.005 else "0억원"


def field(part, k, **kw):
    """defaults.json의 이름·출처로 입력칸을 만들고 값을 프로젝트에 저장한다."""
    group = {"p": "params", "h": "household", "c": "compare"}[part]
    d = inputs.DEFAULTS[group][k]
    store = st.session_state.proj[part]
    key = f"{part}_{k}_{st.session_state.rev}"
    help_ = f"**{d['kind']}** · {d['source']}" if d["source"] else None
    base = d["v"]
    if isinstance(base, bool):
        v = st.toggle(d["label"], value=store[k], key=key, help=help_)
    elif isinstance(base, str):
        opt = ["조합", "개인"]
        v = st.segmented_control(d["label"], opt, default=store[k], key=key, help=help_, required=True)
    elif k.endswith("_m") or k in ("rm_prep", "rm_build", "horizon", "gen_years"):
        v = st.number_input(d["label"], value=int(store[k]), min_value=0, max_value=kw.pop("max_value", 240), step=1,
                            key=key, help=help_, **kw)
    else:
        kw.setdefault("min_value", 0.0)
        v = st.number_input(d["label"], value=float(store[k]), key=key, help=help_, format="%g", **kw)
    if v is not None:
        store[k] = v
    return store[k]


def pay_field(k, label):
    d = inputs.DEFAULTS["pay"][k]
    store = st.session_state.proj["p"]
    st.markdown(f"**{label} 납부 비율**", help=f"**{d['kind']}** · {d['source']}")
    cols = st.columns(3)
    store[k] = [cols[i].number_input(n, value=float(store[k][i]), min_value=0.0, max_value=100.0, format="%g",
                                     key=f"{k}_{i}_{st.session_state.rev}")
                for i, n in enumerate(("계약금 %", "중도금 %", "잔금 %"))]


def result():
    """현재 입력의 계산 결과. 입력이 틀리면 이유를 보여 주고 화면을 멈춘다."""
    try:
        return m.run(st.session_state.proj["p"])
    except m.ModelError as ex:
        st.error(f"계산할 수 없습니다. {ex}", icon=":material/error:")
        st.page_link("app_pages/inputs_page.py", label="단지 입력에서 고치기", icon=":material/edit:")
        st.stop()


def warnings(res):
    for w in res["warnings"]:
        st.warning(w, icon=":material/warning:")


def bars(items, title, alt_text, color=None):
    """가로 막대(크기 비교). items: {이름: 억원}"""
    c = colors()
    df = pd.DataFrame({"항목": list(items), "금액": list(items.values())})
    df["표기"] = df["금액"].map(eok)
    base = alt.Chart(df).encode(y=alt.Y("항목:N", sort=None, title=None, axis=alt.Axis(labelLimit=180)))
    bar = base.mark_bar(size=18, cornerRadiusEnd=4, color=color or c["series"][0]).encode(
        x=alt.X("금액:Q", title=title, axis=alt.Axis(tickCount=4),
                scale=alt.Scale(domain=[min(0, df["금액"].min()), max(df["금액"].max(), 1) * 1.35], nice=False)),
        tooltip=["항목", "표기"])
    text = base.mark_text(align="left", dx=6, color=c["ink"]).encode(x="금액:Q", text="표기")
    st.altair_chart((bar + text).properties(height=34 * len(df) + 50), alt=alt_text)
