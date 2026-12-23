# -*- coding: utf-8 -*-
"""결과를 엑셀로 저장."""
import io

import pandas as pd

from core import future, inputs, model as m


def workbook(project):
    p, h, c = project["p"], project["h"], project["c"]
    res = m.run(p)
    hh = m.household(p, res, h)
    rc = hh["rc"]
    summary = [("단지명", project["name"]), ("비례율 %", res["ratio"] * 100), ("총수입 억원", res["revenue_total"]),
               ("총사업비 억원", res["cost_total"]), ("종전자산 억원", res["prior"]),
               ("최대 사업비 대출 억원", res["peak_loan"]), ("총세대", res["total_units"]),
               ("일반분양 세대", res["general_units"]), ("용적률 %", res["far"]["far_used"]),
               ("1인당 초과이익 억원", rc["excess"]), ("1인당 재건축부담금(감경 전) 억원", rc["charge"]),
               ("내 세대 권리가액 억원", hh["right"]), ("내 세대 분담금 억원(+부담/-환급)", hh["contrib"]),
               ("내 세대 필요현금 억원", hh["cash_need"]), ("지금 매도 대비 손익(현재가치) 억원", hh["npv"])]
    summary += [(f"경고 {i}", w) for i, w in enumerate(res["warnings"], 1)]
    money = [("수입", k, v) for k, v in res["revenue"].items()] + [("사업비", k, v) for k, v in res["cost"].items()]
    mat = pd.DataFrame(m.matrix(p, res), columns=[t["name"] for t in p["new"]])
    mat.insert(0, "기존＼신축", [e["name"] for e in p["existing"]])
    rows = []
    for part, group in (("p", "params"), ("h", "household"), ("c", "compare")):
        for k, d in inputs.DEFAULTS[group].items():
            changed = project[part][k] != d["v"]
            rows.append((d["label"], project[part][k], "사용자 입력" if changed else d["kind"],
                         "" if changed else d["source"]))
    sheets = {"요약": pd.DataFrame(summary, columns=["항목", "값"]),
              "수입과 사업비": pd.DataFrame(money, columns=["구분", "항목", "억원"]),
              "연도별 현금흐름": pd.DataFrame(m.yearly(p, res)), "평형별 분담금": mat,
              "기존 평형": pd.DataFrame(p["existing"]), "신축 평형": pd.DataFrame(p["new"]),
              "입력과 출처": pd.DataFrame(rows, columns=["항목", "값", "근거 구분", "출처"])}
    try:
        cmp_ = pd.DataFrame(m.compare(p, res, h, c)).rename_axis("항목").reset_index()
        sheets["세 가지 선택 비교"] = cmp_
    except m.ModelError:
        pass
    sheets["30년 뒤 가치"] = pd.DataFrame({k: future.one(p, h, c, k) for k in future.CASES}).rename(
        columns={"지금": "지금 재건축", "미루기": f"{c['gen_years']:g}년 미뤘다가", "다시": f"준공 {c['gen_years']:g}년 뒤 또"}
    ).rename_axis("항목(금액은 억원, 오늘 물가)").reset_index()
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        for name, df in sheets.items():
            df.to_excel(w, sheet_name=name, index=False)
            ws = w.sheets[name]
            for col in ws.columns:
                width = max(sum(2 if ord(ch) > 0x2E80 else 1 for ch in str(x.value or "")) for x in col)
                ws.column_dimensions[col[0].column_letter].width = min(60, max(10, width + 2))
                for x in col[1:]:
                    if isinstance(x.value, float):
                        x.number_format = "#,##0.00"
                    elif isinstance(x.value, str) and x.value[:1] in "=+-@":
                        x.data_type = "s"          # 이름에 넣은 글자가 수식으로 실행되지 않게
            ws.freeze_panes = "A2"
    return buf.getvalue()
