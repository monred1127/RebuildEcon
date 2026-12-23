# -*- coding: utf-8 -*-
"""모든 화면이 오류 없이 열리고, 입력을 바꾸면 결과가 바뀌는지 확인. 실행: python tests/test_app.py"""
import io
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
import openpyxl  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

from core import export, future, inputs, model as m  # noqa: E402

FAIL = []


def ok(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name, detail)
    if not cond:
        FAIL.append(name)


PAGES = ["inputs_page", "project", "home", "risk", "options", "later", "evidence"]
at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
for pg in PAGES:
    at.switch_page(f"app_pages/{pg}.py").run()
    ok(f"화면 {pg}", not at.exception and not at.error, str([e.value for e in at.exception] + [e.value for e in at.error]))

at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
before = at.sidebar.metric[0].value
at.number_input(key="p_build_cost_0").set_value(1200.0).run()
after = at.sidebar.metric[0].value
want = f"{m.run(m.with_(inputs.default_project()['p'], build_cost=1200.0))['ratio'] * 100:.1f}%"
ok("공사비를 바꾸면 비례율이 바로 바뀐다", after == want and before != after, f"{before} -> {after}")
at.switch_page("app_pages/project.py").run()
at.switch_page("app_pages/inputs_page.py").run()
ok("다른 화면에 다녀와도 입력이 남는다", at.number_input(key="p_build_cost_0").value == 1200.0 and at.sidebar.metric[0].value == want)
at.number_input(key="p_build_m_0").set_value(0).run()
ok("공사기간 0이면 오류를 알린다", len(at.error) >= 1 and not at.exception)
at.switch_page("app_pages/project.py").run()
ok("입력이 틀린 채 결과 화면을 열어도 안내만 나온다", len(at.error) >= 1 and not at.exception)
at.sidebar.button[0].click().run()
ok("초기화", at.sidebar.metric[0].value == before and not at.exception)

at.switch_page("app_pages/later.py").run()
d = inputs.default_project()
want = [f"{future.one(d['p'], d['h'], d['c'], k)['남는 값']:+.2f}억원" for k in ("미루기", "다시")]
got = [x.value for x in at.main.metric]
ok("30년 뒤 화면의 값 = 계산 결과", got[1:3] == want, f"{got} / {want}")
at.number_input(key="c_far_future_1").set_value(600.0).run()
ok("허용 용적률을 올리면 또 재건축의 값이 바뀐다", at.main.metric[2].value != want[1] and not at.exception, at.main.metric[2].value)
at.number_input(key="c_gen_years_1").set_value(3).run()
ok("사업이 끝나기 전 연도를 골라도 멈추지 않는다", at.main.metric[0].value == "계산 안 됨" and not at.exception and not at.error)

saved = inputs.default_project()
saved["name"], saved["p"]["build_cost"] = "불러온 단지", 1000.0
saved["p"]["existing"][0]["units"] = 500
want = f"{m.run(saved['p'])['ratio'] * 100:.1f}%"
at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
at.sidebar.file_uploader[0].set_value(("a.json", inputs.dumps(saved).encode("utf-8"), "application/json")).run()
ok("저장 파일을 불러오면 값이 바뀐다", at.sidebar.metric[0].value == want and at.sidebar.text_input[0].value == "불러온 단지"
   and not at.exception, f"{at.sidebar.metric[0].value} / {want}")
at.sidebar.file_uploader[0].set_value(("b.json", b"{bad", "application/json")).run()
ok("깨진 파일은 안내만 하고 값을 지킨다", len(at.sidebar.error) == 1 and at.sidebar.metric[0].value == want and not at.exception)

wb = openpyxl.load_workbook(io.BytesIO(export.workbook(inputs.default_project())))
ok("엑셀 시트", len(wb.sheetnames) == 9, str(wb.sheetnames))
r = m.run(inputs.default_project()["p"])
ok("엑셀 비례율 = 계산 결과", abs(wb["요약"]["B3"].value - r["ratio"] * 100) < 1e-9)
evil = inputs.default_project()
evil["name"] = "=1+1"
wb = openpyxl.load_workbook(io.BytesIO(export.workbook(evil)))
ok("이름이 수식으로 저장되지 않는다", wb["요약"]["B2"].data_type == "s", wb["요약"]["B2"].data_type)
print("\n결과:", "모두 통과" if not FAIL else f"실패 {FAIL}")
sys.exit(1 if FAIL else 0)