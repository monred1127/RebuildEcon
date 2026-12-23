# -*- coding: utf-8 -*-
import pandas as pd
import streamlit as st

from core import inputs, model as m

C = inputs.CASES
st.markdown("계산식이 실제 사업의 공개 수치를 다시 만들어 내는지 확인한 결과입니다. 아래 값은 화면을 열 때마다 새로 계산합니다.")
st.subheader("실제 사업과 맞춰 보기")
rows = []
for x in C["ratio"]:
    v = (x["revenue"] - x["cost"]) / x["prior"] * 100
    rows.append((f"비례율 · {x['name']}", f"{v:.2f}%", f"{x['reported']:.2f}%", abs(v - x["reported"]) < .03, x["source"]))
for x in C["contribution"]:
    v = m.contribution(x["value"], x["price"], x["ratio"] / 100)
    rows.append((f"분담금 · {x['name']}", f"{v:.2f}억", f"{x['reported']:.2f}억", abs(v - x["reported"]) < x["tol"], x["source"]))
x = C["public"]
v = m.public_required(x["site"], x["far_plan"], x["far_legal"], x["far_extra"])["total"]
rows.append((x["name"], f"{v:,.2f}㎡", f"{x['total']:,.2f}㎡", abs(v - x["total"]) < .05, x["source"]))
x = C["build_cost"]
v = x["gfa"] / m.PY * x["unit"] * 1e-4
rows.append((x["name"], f"{v:,.1f}억", f"{x['reported']:,.1f}억", abs(v - x["reported"]) < .5, x["source"]))
df = pd.DataFrame(rows, columns=["항목", "이 프로그램", "공개 수치", "일치", "출처"])
st.dataframe(df, hide_index=True, alt="실제 사업 수치와 비교")
st.markdown("이 표는 **계산식이 맞는지**를 보여 줍니다. 총수입·총사업비·평가액은 공개된 값을 그대로 넣었기 때문에, "
            "그 값들을 미리 맞힐 수 있다는 뜻은 아닙니다.")

st.subheader("맞지 않았던 것")
e = C["eunma_forward"]
area = e["site"] * e["far"] / 100
rev = (area - e["public_m2"]) / m.PY * e["price"] * 1e-4 + e["public_m2"] * e["public_cost_m2"] * 1e-4
bc = e["units"] * e["gfa_per_unit_ref"] / m.PY * e["build_cost"] * 1e-4
st.markdown(f"""
- 은마의 총수입을 면적 × 분양가로만 어림하면 {rev:,.0f}억원으로, 고시된 {e['revenue']:,}억원보다 **{100 - rev / e['revenue'] * 100:.0f}% 적습니다.**
  상가 수입과 대형 평형의 높은 단가가 빠진 탓으로 보이지만 내역이 공개되지 않아 확인하지 못했습니다.
- 은마의 총지출 {e['cost']:,}억원 가운데 공사비로 설명되는 금액은 약 {bc:,.0f}억원(**{bc / e['cost'] * 100:.0f}%**)입니다.
  여의도 대교도 46%입니다. 두 곳 모두 나머지 내역이 공개되지 않아 이유를 확인하지 못했습니다.
""")

st.subheader("실제 사업비 내역")
own = m.run(inputs.default_project()["p"])
share = own["cost"]["공사비"] / own["cost_total"] * 100
cc = C["cost_cases"]
re_ = [x["build"] / x["total"] * 100 for x in cc if x["type"] == "재건축"]
st.markdown(f"공사비가 총사업비에서 차지하는 비중은 재건축 {len(re_)}곳에서 **{min(re_):.0f}~{max(re_):.0f}%** 였고, "
            f"이 프로그램의 예시 단지는 **{share:.0f}%** 입니다. 범위 안에 있지만, 여의도 대교나 은마와 같은 비용 구조라면 "
            "**사업비가 실제보다 작게** 나올 수 있습니다. 항목 이름과 범위는 사례마다 조금씩 다릅니다.")
st.dataframe(pd.DataFrame([{"사례": x["name"], "종류": x["type"], "비중": x["build"] / x["total"] * 100,
                            "공사비 대비 다른 항목": " · ".join(f"{k} {v / x['build'] * 100:.1f}%" for k, v in x["items"].items())
                            if x["items"] else "공개되지 않음", "공사비": x["build"],
                            "총사업비": x["total"], "단계": x["stage"], "참고": x["note"], "출처": x["source"]} for x in cc]),
             hide_index=True, alt="실제 사업의 사업비 내역", column_config={
                 "공사비": st.column_config.NumberColumn("공사비(억원)", format="%,.0f"),
                 "총사업비": st.column_config.NumberColumn("총사업비(억원)", format="%,.0f"),
                 "비중": st.column_config.NumberColumn("공사비 비중", format="%.0f%%")})

st.subheader("기본값과 출처")
kinds = {"1차": "법령·고시·논문 원문", "2차": "언론 보도나 요약 자료", "역산": "출처가 있는 값으로 계산", "예시값": "출처 없음"}
st.caption(" · ".join(f"{k}: {v}" for k, v in kinds.items()))
src = []
for part, group in (("p", "params"), ("h", "household"), ("c", "compare")):
    for k, d in inputs.DEFAULTS[group].items():
        if d["source"] or d["kind"] != "예시값":
            src.append((d["kind"], d["label"], str(d["v"]), d["source"]))
for k, label in (("pay_general", "일반분양 납부 비율"), ("pay_member", "조합원 납부 비율")):
    d = inputs.DEFAULTS["pay"][k]
    src.append((d["kind"], label, "/".join(map(str, d["v"])), d["source"]))
s = pd.DataFrame(src, columns=["근거", "항목", "기본값", "출처"])
pick = st.pills("근거로 고르기", list(kinds), selection_mode="multi", key="ev_kind")
st.dataframe(s[s["근거"].isin(pick)] if pick else s, hide_index=True, alt="기본값과 출처 목록")

st.subheader("넣지 않은 것")
st.markdown("""
- 개인의 양도소득세, 취득세, 보유세, 부가가치세(전용 85㎡ 초과 분양분)
- 공공분양 주택의 토지 대금, 상가 조합원의 개별 분담금
- 미분양, 시공사와의 공사비 분쟁, 분양가상한제 심사로 낮아지는 분양가
- 재건축부담금의 실제 부과에 쓰는 공시가격과 지역별 상승률

이 결과는 의사결정을 돕는 어림 계산입니다. 투자 권유나 감정평가가 아니며, 확정 금액은 관리처분계획에서 정해집니다.
""")
