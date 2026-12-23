# -*- coding: utf-8 -*-
"""계산 엔진 검사. 실행: python tests/test_model.py  (실패가 있으면 종료코드 1)

A. 실제 사업의 공개 수치 재현   B. 코드와 따로 손으로 푼 값   C. 언제나 성립해야 하는 관계   D. 잘못된 입력
"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import future as fu, inputs, model as m  # noqa: E402

FAIL = []


def ok(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  {detail}" if detail else ""))
    if not cond:
        FAIL.append(name)


def near(name, got, want, tol=1e-9):
    ok(name, abs(got - want) <= tol, f"계산 {got:.6g} / 기준 {want:.6g}")


def raises(name, fn, exc):
    try:
        fn()
        ok(name, False, "예외가 나지 않음")
    except exc as ex:
        ok(name, True, str(ex)[:70])


D = inputs.default_project()
P, H, C = D["p"], D["h"], D["c"]
CASES = inputs.CASES

print("== A. 실제 사업 수치")
for c in CASES["ratio"]:
    near(f"비례율 {c['name']}", round((c["revenue"] - c["cost"]) / c["prior"] * 100, 2), c["reported"], 0.02)
for c in CASES["contribution"]:
    near(f"분담금 {c['name']}", m.contribution(c["value"], c["price"], c["ratio"] / 100), c["reported"], c["tol"])
c = CASES["public"]
r = m.public_required(c["site"], c["far_plan"], c["far_legal"], c["far_extra"])
for k in ("legal", "extra", "total"):
    near(f"은마 공공주택 의무면적 {k}", r[k], c[k], 0.02)
c = CASES["build_cost"]
q = m.with_(P, gfa_total=c["gfa"], build_cost=c["unit"])
near("목동4 총공사비(억원)", m.run(q)["cost"]["공사비"], c["reported"], 0.5)

for c in CASES["cost_cases"]:
    if c["items"]:
        near(f"사업비 내역 합 = 총액 {c['name']}", c["build"] + sum(c["items"].values()), c["total"], 0.01)
g = [x["gfa"] / (x["site"] * x["far"] / 100) for x in CASES["gfa_cases"]]
near("총연면적 비율 기본값 = 3곳 평균", round(sum(g) / 3, 2), P["gfa_ratio"], 1e-9)

# 참고 대조(합격 기준 아님): 면적 x 단가만으로 은마 총수입·공사비를 어림하면 고시와 얼마나 다른가
e = CASES["eunma_forward"]
area = e["site"] * e["far"] / 100
rev = (area - e["public_m2"]) / m.PY * e["price"] * 1e-4 + e["public_m2"] * e["public_cost_m2"] * 1e-4
bc = e["units"] * e["gfa_per_unit_ref"] / m.PY * e["build_cost"] * 1e-4
print(f"INFO 은마 총수입 어림 {rev:,.0f}억 / 고시 {e['revenue']:,}억 = {rev / e['revenue'] * 100 - 100:+.1f}%"
      f" | 공사비 어림 {bc:,.0f}억은 고시 총지출 {e['cost']:,}억의 {bc / e['cost'] * 100:.0f}%")
u = CASES["eunma_prior"]
apt = sum(a * b for a, b in zip(u["units"], u["values"]))
print(f"INFO 은마 아파트 종전자산 {apt:,.0f}억 / 총액 {u['total']:,}억 -> 상가 등 {u['total'] - apt:,.0f}억")

print("== B. 손계산")
# 금리 0, 부대비 0인 작은 사업: 기존 10세대x10억, 신축 20세대(조합원 10, 일반 10), 공급 33.058㎡(10평)
T0 = m.with_(P, site_area=1000, far_plan=300, far_legal=300, far_extra=0, member_ratio=100, gfa_ratio=1.0,
             build_cost=1000, infra_pct=0, admin_pct=0, other_pct=0, tax_pct=0, contingency_pct=0, cashout_pct=0,
             loan_rate=0, move_rate=0, prep_m=12, move_m=12, build_m=24, settle_m=6,
             existing=[{"name": "a", "area": 80, "units": 10, "value": 10.0}],
             new=[{"name": "b", "area": 25, "supply": 33.058, "total": 20, "member": 10, "rent": 0, "sale": 0,
                   "price": 12000}])
R0 = m.run(T0)
near("수입 = 20세대 x 12억", R0["revenue_total"], 240)
near("공사비 = 200평 x 1,000만원", R0["cost_total"], 20)
near("비례율 = (240-20)/100", R0["ratio"], 2.2)
near("분담금 = 12 - 10x2.2", m.matrix(T0, R0)[0][0], -10)
# 현금청산 20%: 종전 80, 청산비 20, 조합원 8 -> (240-20-20)/80 = 2.5
Q = m.with_(T0, cashout_pct=20, new=[dict(T0["new"][0], member=8)])
near("현금청산 20% 비례율", m.run(Q)["ratio"], 2.5)
# 이주비 이자: 10세대 x min(40% x max(10, 12), 6)=4.8억 x 6%/12 x 36개월 = 8.64억
Q = m.with_(T0, move_rate=6)
near("이주비 이자 총액", m.run(Q)["cost"]["이주비 이자"], 8.64)
near("이주비 이자 반영 비례율", m.run(Q)["ratio"], (240 - 20 - 8.64) / 100)
near("개인 부담이면 비례율 불변", m.run(m.with_(Q, move_interest_by="개인"))["ratio"], 2.2)
# 사업비 대출: 조합원 10세대만, 수입은 준공월 한 번. 월 1억 x 24회, 월리 1% 연금식
Q = m.with_(T0, loan_rate=12, build_cost=1200, gfa_total=661.16, pay_member=[0, 0, 100],
            new=[dict(T0["new"][0], total=10, member=10)])
debt = (1.01 ** 23 - 1) / .01
near("사업비 대출이자(복리 연금식)", m.run(Q)["cost"]["사업비 대출이자"], debt * 1.01 - 23, 1e-6)
near("최대 대출잔액", m.run(Q)["peak_loan"], debt, 1e-6)
# 공사비 상승: 착공 24개월 뒤, 연 10% -> 20 x 1.21
near("착공 때까지 공사비 상승", m.run(m.with_(T0, cost_escalation=10))["cost"]["공사비"], 24.2)
# 세금 10% -> 20 x 0.1 = 2억, 비례율 (240-22)/100
near("세금 반영 비례율", m.run(m.with_(T0, tax_pct=10))["ratio"], 2.18)
# 공사비 20억이 총사업비의 절반이라면 총사업비 40억 -> (240-40)/100
near("공사비 비중 50%일 때 비례율", m.ratio_at_share(R0, .5), 2.0)
# 재건축부담금 (제12조): 1인당 평균이익 -> 부담금
for x, want in ((0.8, 0), (1.0, .02), (1.3, .05), (1.8, .15), (2.0, .21), (2.3, .30), (2.8, .50), (3.8, 1.0)):
    near(f"재건축부담금 {x}억", m.rechobi_charge(x), want)
for y, want in ((5.9, 0), (6, .1), (7, .2), (8.5, .3), (9, .4), (10, .5), (15, .6), (20, .7)):
    near(f"장기보유 감경 {y}년", m.rechobi_relief(y, True), want)
near("1주택이 아니면 감경 없음", m.rechobi_relief(20, False), 0)
# 초과이익: 종료 = 12억x10 + 일반 120 = 240, 개시 5억x10, 상승률 0, 개발비용 20 -> 170/10 = 17억
rc = m.rechobi(m.with_(T0, rc_start_value=5, rc_normal=0, rc_elapsed=2), R0)
near("1인당 초과이익", rc["excess"], 17)
near("1인당 부담금 = 0.5 + 14.2x50%", rc["charge"], 7.6)
near("부과기간 = 2년 + 48개월", rc["years"], 6)
near("부과기간 상한 10년", m.rechobi(m.with_(T0, rc_elapsed=9), R0)["years"], 10)
# 내 세대: 상승률·할인율 0, 대출 없음, 월세 100만원
h0 = dict(H, old=0, new=0, value=10.0, market_now=11.0, market_new=14.0, growth=0, disc=0, rent=100, moving=500,
          use_loan=False, one_home=False)
hh = m.household(m.with_(T0, rechobi_on=False), R0, h0)
near("내 환급금", hh["contrib"], -10)
near("필요현금 = -10 + 월세 36개월 + 이사 2회", hh["cash_need"], -10 + .36 + .1)
near("매도 대비 = 14 + 10 - 0.1 + 절약 월세 12개월 - 11", hh["npv"], 14 + 10 - .1 + .12 - 11)
near("신축 손익분기 시세", hh["breakeven_new"], 14 - 13.02)
near("IRR 1년 10%", m.irr([-100.0] + [0.0] * 11 + [110.0]), 10, 1e-6)
ok("이익이 없으면 IRR 없음", m.irr([-1.0, -1.0]) is None)
# 유지: 자산 11억, 에너지 80㎡x100kWhx100원, 수선 80㎡x100원x12, 10년, 할인 0
c0 = dict(C, infl=0, life_new=1e12, horizon=10, kwh_m2=100, kwh_price=100, repair_old=100)
cmp0 = m.compare(m.with_(T0, rechobi_on=False), R0, h0, c0)
near("유지 순가치", cmp0["유지"]["순가치"], 11 - .08 - .0096)
near("유지 운영탄소", cmp0["유지"]["운영탄소"], 80 * 100 * 10 * (.296 * .4173 + .704 * .202) / 1000, 1e-9)

# 재건축: 신축 시세가 3억 비싸고 월세 100만원/11억 -> 준공(48개월) 뒤 72개월 동안 100만원 x 3/11
near("재건축 거주가치 차이", cmp0["재건축"]["거주가치 차이"], .01 * 3 / 11 * 72, 1e-6)
near("재건축 기간 말 자산", cmp0["재건축"]["자산가치"], 14, 1e-6)
near("재건축 이자·월세·이사(대출 없음)", cmp0["재건축"]["이자·월세·이사"], .36 + .1)

# 30년 뒤. 다시 재건축: 20세대가 공사비 20억을 나눠 냄 -> 1억씩. 새 집 14억, 헌 집은 준공 34년째 11 + 3 x (1-34/50) = 11.96억
c1 = dict(C, infl=0, cost_growth=0, gen_years=30, far_future=0, life_new=50)
T1 = m.with_(T0, public_cost_m2=0)
a1 = fu.one(T1, h0, c1, "다시")
near("다시 재건축 시작 = 준공 4년 + 30년", a1["시작"], 34)
near("다시 재건축 분담금 = 20억 / 20세대", a1["분담금"], 1)
near("다시 재건축 오르는 집값", a1["오르는 집값"], 2.04)
near("다시 재건축 남는 값 = 2.04 - 1 - 월세 0.36 - 이사 0.1", a1["남는 값"], .58)
# 용적률 2배: 20세대 증가, 절반은 공공(인수가 0으로 둠), 10세대 x 12억 분양, 공사비 40억 -> (40-120)/20 = -4억
near("용적률이 2배면 분담금", fu.one(T1, h0, dict(c1, far_future=2 * m.far_check(T1)["far_used"]), "다시")["분담금"], -4)
# 미루기: 공사비 20억 x 1.05^30, 비례율 (240-공사비)/100, 분담금 12 - 10 x 비례율. 물가 2%로 되돌림
w = 12 - 10 * (240 - 20 * 1.05 ** 30) / 100
near("30년 미룰 때 분담금", fu.one(T1, h0, dict(c1, cost_growth=5, infl=2), "미루기")["분담금"], w / 1.02 ** 30, 1e-9)
near("집값만 3% 오르면 오르는 집값", fu.one(T1, h0, c1, "미루기", growth=3)["오르는 집값"], 3 * 1.03 ** 30, 1e-9)
ok("판정", [fu.verdict(*x)[0] for x in ((1, [1, 1]), (1, [1, -1]), (-1, [1, -1]), (-1, [-1, -1]))]
   == ["가치 있음", "조건부로 있음", "지금 가정으로는 없음", "가치 없음"])

print("== C. 언제나 성립하는 관계")
random.seed(7)
bad = {"잔액0": 0, "분담금합": 0, "연도합": 0, "금융비": 0, "수렴": 0}
for i in range(400):
    q = m.with_(P, build_cost=random.uniform(500, 1500), loan_rate=random.uniform(0, 12),
                member_ratio=random.uniform(60, 110), cashout_pct=random.uniform(0, 20),
                prep_m=random.randint(0, 60), move_m=random.randint(1, 30), build_m=random.randint(1, 60),
                settle_m=random.randint(1, 24), move_interest_by=random.choice(["조합", "개인"]),
                pay_member=random.choice([[10, 60, 30], [0, 0, 100], [20, 0, 80]]),
                shop_value=random.uniform(0, 500), shop_member_rev=random.uniform(0, 500),
                shop_general_rev=random.uniform(0, 300), gen_mult=random.uniform(.4, 1.6))
    try:
        r = m.run(q)
    except m.ModelError:
        bad["수렴"] += 1
        continue
    s = r["revenue_total"]
    bad["잔액0"] += abs(r["balance"][-1]) > 1e-6 * s
    # 조합원 전체의 분담금 합 = 조합원 분양수입 - 종전자산 x 비례율
    tot = sum(t["member"] * m.unit_price(q, t, True) for t in q["new"]) + q["shop_member_rev"] - r["prior"] * r["ratio"]
    bad["분담금합"] += abs(tot - sum(r["flows"]["조합원 분담금(순)"])) > 1e-6 * s
    y = m.yearly(q, r)
    bad["연도합"] += abs(sum(x["공사비"] for x in y) + r["cost"]["공사비"]) > 1e-6 * s or \
        abs(sum(x["순현금흐름"] for x in y)) > 1e-6 * s
    bad["금융비"] += r["cost"]["사업비 대출이자"] < 0
for k, v in bad.items():
    ok(f"무작위 400건 {k}", v == 0, f"위반 {v}건")
R = m.run(P)
near("자기 비중을 되넣으면 비례율이 그대로", m.ratio_at_share(R, R["cost"]["공사비"] / R["cost_total"]), R["ratio"], 1e-12)
ratio = lambda q: m.run(q)["ratio"]
ok("공사비가 오르면 비례율이 내려간다", ratio(m.with_(P, build_cost=1000)) < R["ratio"])
ok("일반분양가가 오르면 비례율이 오른다", ratio(m.with_(P, gen_mult=1.1)) > R["ratio"])
ok("금리가 오르면 비례율이 내려간다", ratio(m.with_(P, loan_rate=8)) < R["ratio"])
ok("사업이 늦어지면 비례율이 내려간다", ratio(m.delayed(P, 2, 5)) < R["ratio"])
near("지연 0년은 기준과 같다", ratio(m.delayed(P, 0, 5)), R["ratio"])
Q = m.with_(P, cost_escalation=5)
near("지연 중 상승률이 같으면 공사비는 상승률 한 번만 반영", m.run(m.delayed(Q, 2, 5))["cost"]["공사비"],
     m.run(Q)["cost"]["공사비"] * 1.05 ** 2, 1e-6)
b = m.breakeven_general(P, 1.0, ratio)
near("비례율 100% 일반분양가 배율을 되넣으면 100%", ratio(m.with_(P, gen_mult=b)), 1.0, 1e-6)
HH = m.household(P, R, H)
near("손익분기 신축 시세를 되넣으면 손익 0", m.household(P, R, dict(H, market_new=HH["breakeven_new"]))["npv"], 0, 1e-9)
K = m.compare(P, R, H, C)
near("유지 대비 유지는 0", K["유지"]["유지 대비"], 0)
f = m.far_check(P)
ok("예시 단지가 용적률·공공주택 조건을 지킨다",
   f["far_used"] <= f["far_allowed"] and f["public_given"] >= f["public_required"], str({k: round(v, 1) for k, v in f.items()}))
ok("예시 단지 경고 없음", not R["warnings"], str(R["warnings"]))
now, wait = fu.one(P, H, C, "지금"), fu.one(P, H, C, "미루기")
near("지금 재건축의 분담금 = 내 세대 분담금", now["분담금"], HH["contrib"])
near("집값·공사비·물가가 같이 오르면 미뤄도 남는 값이 같다", wait["남는 값"], now["남는 값"], 1e-9)
S2 = fu.second_project(P, H, dict(C, far_future=360))
near("다시 재건축 사업의 용적률 = 입력한 허용 용적률", m.far_check(S2)["far_used"], 360, 1e-6)
ok("다시 재건축 사업이 용적률·공공주택·세대수 점검을 통과한다", m.check(S2) == ([], []), str(m.check(S2)))
r2 = m.run(fu.second_project(P, H, C))
near("새로 팔 집이 없으면 조합원 순납부 합 = 총사업비", r2["net_member"], r2["cost_total"], 1e-6)
x = fu.needed_far(P, H, C)
near("필요 용적률을 되넣으면 남는 값 0", fu.one(P, H, dict(C, far_future=x), "다시")["남는 값"], 0, 1e-6)
for k in ("미루기", "다시"):
    x = fu.needed_growth(P, H, C, k)
    near(f"필요 집값 상승률을 되넣으면 남는 값 0 ({k})", fu.one(P, H, C, k, growth=x)["남는 값"], 0, 1e-6)
near("이득 곡선의 30년 값 = 세 가지 선택 비교", dict(fu.lasting(P, R, H, C))[C["horizon"]], K["재건축"]["유지 대비"])
zero = m.with_(P, new=[dict(P["new"][0], total=0, member=0, rent=0), P["new"][1]])
ok("세대수가 0인 평형이 있어도 내 평형을 찾는다", fu.one(zero, H, C, "다시")["오르는 집값"] > 0)

old = m.with_(P)
fu.scenarios(P, H, C)
m.tornado(P, ratio)
m.delayed(P, 1, 5)
ok("민감도 계산이 원래 입력을 바꾸지 않는다", old == P)

print("== D. 잘못된 입력")
raises("조합원이 총세대보다 많음", lambda: m.run(m.with_(P, new=[dict(P["new"][0], member=9999)])), m.ModelError)
raises("빈 표", lambda: m.run(m.with_(P, existing=[])), m.ModelError)
raises("납부 비율 합 90%", lambda: m.run(m.with_(P, pay_member=[10, 50, 30])), m.ModelError)
raises("공사기간 0", lambda: m.run(m.with_(P, build_m=0)), m.ModelError)
raises("분석기간이 재건축보다 짧음", lambda: m.compare(P, R, H, dict(C, horizon=5)), m.ModelError)
ok("용적률 초과 경고", any("넘습니다" in w for w in m.check(m.with_(P, far_legal=250))[1]))
ok("공공주택 부족 경고", any("의무" in w for w in m.check(m.with_(P, public_ratio_legal=80))[1]))
ok("저장→불러오기 동일", inputs.loads(inputs.dumps(D)) == D)
for bad_text in ("{", "[]", '{"p": 3}', '{"p": {"build_cost": "abc"}}', '{"p": {"new": 5}}', '{"p": {"build_cost": NaN}}',
                 '{"p": {"new": [{"name": "a", "total": "x"}]}}', '{"p": {}, "h": []}'):
    raises(f"잘못된 파일 {bad_text[:28]}", lambda t=bad_text: inputs.loads(t), ValueError)

print("\n결과:", "모두 통과" if not FAIL else f"실패 {len(FAIL)}건: {FAIL}")
sys.exit(1 if FAIL else 0)
