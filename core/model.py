# -*- coding: utf-8 -*-
"""재건축 경제성 계산 엔진 (화면과 분리된 순수 파이썬).

단위: 금액은 모두 '억원', 면적은 ㎡, 기간은 개월. 만원/3.3㎡ 입력만 함수 안에서 억원으로 바꾼다.

기본 산식(도시정비사업 통용):
  비례율   = (총수입 - 총사업비) / 종전자산 총액
  권리가액 = 종전평가액 x 비례율
  분담금   = 조합원분양가 - 권리가액   (+ 부담, - 환급)

금융비는 조합 월별 현금흐름에서 나오고, 금융비가 다시 총사업비 -> 비례율 -> 분담금 납부액을 바꾸므로
고정점 반복으로 푼다. 제대로 풀리면 사업이 끝날 때 조합 현금 잔액이 0이 된다(테스트로 확인).
"""
from __future__ import annotations

import math

PY = 3.3058           # 1평 = 3.3058㎡
MANWON = 1e-4         # 만원 -> 억원
MID_PAYMENTS = 6      # 중도금 횟수


class ModelError(ValueError):
    """입력이 서로 맞지 않아 계산할 수 없을 때."""


# ---------------------------------------------------------------- 세대·면적
def general_units(t):
    """일반분양 세대수 = 총세대 - 조합원 - 공공임대 - 공공분양."""
    return t["total"] - t["member"] - t["rent"] - t["sale"]


def participating(p):
    """분양신청 조합원 수(현금청산 제외)."""
    return sum(e["units"] for e in p["existing"]) * (1 - p["cashout_pct"] / 100)


def unit_price(p, t, member=False):
    """세대당 분양가(억원) = 공급면적/3.3058 x 만원/3.3㎡."""
    price = t["supply"] / PY * t["price"] * MANWON
    if member:
        return price * p["member_ratio"] / 100 * p.get("mem_mult", 1.0)
    return price * p.get("gen_mult", 1.0)


def public_required(site, far_plan, far_legal, far_extra=0.0, r_legal=0.5, r_extra=0.6):
    """의무 공공주택 연면적(㎡).

    법적상한 이하 구간: (법적상한 - 정비계획) x 50%, 초과 구간: (추가완화 - 법적상한) x 60%.
    비율은 은마 고시(강남구 고시 제2026-80호)의 산출근거와 같은 방식이다.
    """
    a = max(0.0, far_legal - far_plan) / 100 * r_legal * site
    b = max(0.0, far_extra - far_legal) / 100 * r_extra * site if far_extra > 0 else 0.0
    return {"legal": a, "extra": b, "total": a + b}


def far_check(p):
    ground = sum(t["supply"] * t["total"] for t in p["new"])
    allowed = max(p["far_legal"], p["far_extra"])
    req = public_required(p["site_area"], p["far_plan"], p["far_legal"], p["far_extra"],
                          p["public_ratio_legal"] / 100, p["public_ratio_extra"] / 100)
    given = sum(t["supply"] * (t["rent"] + t["sale"]) for t in p["new"])
    return {"ground": ground, "far_used": ground / p["site_area"] * 100, "far_allowed": allowed,
            "public_required": req["total"], "public_given": given}


def gross_area(p):
    """공사비를 매기는 총연면적(지하 포함, ㎡)."""
    if p["gfa_total"] > 0:
        return p["gfa_total"]
    return sum(t["supply"] * t["total"] for t in p["new"]) * p["gfa_ratio"]


# ---------------------------------------------------------------- 입력 점검
def check(p):
    """(오류, 경고) 목록. 오류가 있으면 run()이 계산하지 않는다."""
    err, warn = [], []
    if not p["existing"] or not p["new"]:
        return ["기존 평형과 신축 평형이 각각 한 줄 이상 필요합니다."], warn
    for e in p["existing"]:
        if e["units"] <= 0 or e["value"] <= 0:
            err.append(f"기존 평형 '{e['name']}': 세대수와 종전평가액은 0보다 커야 합니다.")
    for t in p["new"]:
        if t["supply"] <= 0 or t["price"] <= 0 or t["total"] < 0:
            err.append(f"신축 평형 '{t['name']}': 공급면적·분양가는 0보다 커야 하고 세대수는 음수일 수 없습니다.")
        if min(t["member"], t["rent"], t["sale"]) < 0:
            err.append(f"신축 평형 '{t['name']}': 세대수가 음수입니다.")
        if general_units(t) < 0:
            err.append(f"신축 평형 '{t['name']}': 조합원·공공 세대가 총세대보다 {-general_units(t):,.0f}세대 많습니다.")
    if p["site_area"] <= 0:
        err.append("대지면적은 0보다 커야 합니다.")
    if min(p["move_m"], p["build_m"], p["settle_m"]) < 1 or p["prep_m"] < 0:
        err.append("이주·공사·정산 기간은 1개월 이상이어야 합니다.")
    if not 0 <= p["cashout_pct"] < 100:
        err.append("현금청산 비율은 0% 이상 100% 미만이어야 합니다.")
    for k, n in (("pay_general", "일반분양"), ("pay_member", "조합원 분담금")):
        if abs(sum(p[k]) - 100) > 1e-6 or min(p[k]) < 0:
            err.append(f"{n} 납부 비율(계약금·중도금·잔금)의 합이 100%가 아닙니다.")
    if err:
        return err, warn
    f = far_check(p)
    if f["far_used"] > f["far_allowed"] + 0.05:
        warn.append(f"신축 평형표의 용적률 {f['far_used']:.1f}%가 허용 {f['far_allowed']:.1f}%를 넘습니다. "
                    "세대수나 면적을 줄여야 합니다.")
    elif f["far_used"] < f["far_allowed"] * 0.95:
        warn.append(f"신축 평형표의 용적률이 {f['far_used']:.1f}%로 허용 {f['far_allowed']:.1f}%보다 낮습니다. "
                    "더 지을 여지가 있거나 세대수가 빠졌을 수 있습니다.")
    if f["public_given"] < f["public_required"] * 0.999:
        warn.append(f"공공주택 면적 {f['public_given']:,.0f}㎡가 의무 {f['public_required']:,.0f}㎡보다 적습니다.")
    m, n = sum(t["member"] for t in p["new"]), participating(p)
    if abs(m - n) > 0.5:
        warn.append(f"조합원 배정 {m:,.0f}세대와 분양신청 조합원 {n:,.0f}명이 다릅니다(1+1 분양이 아니면 맞춰 주세요).")
    return err, warn


# ---------------------------------------------------------------- 월별 배분
def _spread(arr, amount, a, b):
    for i in range(a, b):
        arr[i] += amount / (b - a)


def _installments(arr, amount, pay, start, end):
    """계약금(착공월)·중도금 6회(공사 중 등간격)·잔금(준공월)."""
    arr[start] += amount * pay[0] / 100
    n = end - start
    for k in range(1, MID_PAYMENTS + 1):
        arr[start + min(n - 1, int(n * k / (MID_PAYMENTS + 1)))] += amount * pay[1] / 100 / MID_PAYMENTS
    arr[end - 1] += amount * pay[2] / 100


def move_loan(p, before, after):
    """이주비 대출 한도(억원) = min(LTV x max(종전, 종후), 1인당 한도)."""
    return min(p["move_ltv"] / 100 * max(before, after), p["move_cap"])


# ---------------------------------------------------------------- 단지 사업성
def run(p):
    err, warn = check(p)
    if err:
        raise ModelError(" / ".join(err))
    prep, move, build, settle = (int(p[k]) for k in ("prep_m", "move_m", "build_m", "settle_m"))
    start, end = prep + move, prep + move + build        # 착공월, 준공월+1
    T = end + settle
    stay = 1 - p["cashout_pct"] / 100

    # 수입
    rev = {"조합원분양": 0.0, "일반분양": 0.0, "공공주택 인수": 0.0,
           "상가": p["shop_member_rev"] + p["shop_general_rev"]}
    for t in p["new"]:
        rev["조합원분양"] += t["member"] * unit_price(p, t, True)
        rev["일반분양"] += general_units(t) * unit_price(p, t)
        rev["공공주택 인수"] += t["supply"] * p["public_cost_m2"] * MANWON * (
            t["rent"] * p["rent_buy_pct"] + t["sale"] * p["sale_buy_pct"]) / 100
    revenue = sum(rev.values())

    # 종전자산(현금청산 제외)과 비용(금융비 제외)
    prior = sum(e["units"] * e["value"] for e in p["existing"]) * stay + p["shop_value"]
    cashout = sum(e["units"] * e["value"] for e in p["existing"]) * (1 - stay)
    gfa = gross_area(p)
    esc = (1 + p["cost_escalation"] / 100) ** (start / 12)
    build_cost = gfa / PY * p["build_cost"] * MANWON * esc
    cost = {"공사비": build_cost,
            "기반시설": build_cost * p["infra_pct"] / 100,
            "관리·부대": build_cost * p["admin_pct"] / 100 * p.get("admin_mult", 1.0),
            "기타 사업비": build_cost * p["other_pct"] / 100,
            "세금": build_cost * p["tax_pct"] / 100,
            "현금청산": cashout,
            "추가 입력 비용": p["extra_cost"]}
    cost["예비비"] = sum(cost.values()) * p["contingency_pct"] / 100

    n_part = participating(p)
    m_units = sum(t["member"] for t in p["new"])
    avg_after = rev["조합원분양"] / m_units if m_units else 0.0
    loan_total = sum(e["units"] * stay * move_loan(p, e["value"], avg_after) for e in p["existing"]) \
        * p["move_take_pct"] / 100
    by_union = p["move_interest_by"] == "조합"
    move_interest_total = loan_total * p["move_rate"] / 100 / 12 * (move + build)
    cost["이주비 이자"] = move_interest_total if by_union else 0.0

    # 월별 흐름 중 비례율과 무관한 부분
    names_in = ["일반분양", "공공주택 인수", "상가 일반분양"]
    flows = {k: [0.0] * T for k in names_in + ["조합원 분담금(순)"] + list(cost)}
    _installments(flows["일반분양"], rev["일반분양"], p["pay_general"], start, end)
    _spread(flows["공공주택 인수"], rev["공공주택 인수"], start, end)
    _installments(flows["상가 일반분양"], p["shop_general_rev"], p["pay_general"], start, end)
    for k, (a, b) in {"공사비": (start, end), "기반시설": (start, end), "관리·부대": (0, T),
                      "기타 사업비": (0, T), "세금": (end, T), "현금청산": (prep, prep + 1), "추가 입력 비용": (start, end),
                      "예비비": (start, end), "이주비 이자": (prep, end)}.items():
        _spread(flows[k], -cost[k], a, b)
    base = [sum(flows[k][i] for k in flows) for i in range(T)]

    # 금융비 고정점: 금융비 -> 총사업비 -> 비례율 -> 조합원 순납부액 -> 현금흐름 -> 금융비
    r = p["loan_rate"] / 100 / 12
    base_cost, member_rev = sum(cost.values()), rev["조합원분양"] + p["shop_member_rev"]
    fin, ok = 0.0, False
    for _ in range(500):
        ratio = (revenue - base_cost - fin) / prior
        net = member_rev - prior * ratio
        mem = [0.0] * T
        if net >= 0:
            _installments(mem, net, p["pay_member"], start, end)
        else:
            mem[end - 1] += net                      # 순환급은 준공 때 지급
        bal, balance, interest = 0.0, [], []
        for i in range(T):
            it = -min(bal, 0.0) * r
            bal += base[i] + mem[i] - it
            interest.append(it)
            balance.append(bal)
        new = sum(interest)
        if abs(new - fin) < 1e-10 * max(1.0, abs(fin)):
            ok = True
            break
        fin = new
    if not ok or not math.isfinite(fin):
        raise ModelError("금융비 계산이 수렴하지 않습니다. 사업비 대출 금리와 기간을 확인해 주세요.")
    flows["조합원 분담금(순)"] = mem
    flows["사업비 대출이자"] = [-x for x in interest]
    cost["사업비 대출이자"] = fin
    total_cost = sum(cost.values())
    ratio = (revenue - total_cost) / prior

    return {"revenue": rev, "revenue_total": revenue, "cost": cost, "cost_total": total_cost,
            "prior": prior, "ratio": ratio, "gfa": gfa, "n_part": n_part, "flows": flows,
            "balance": balance, "months": T, "start": start, "end": end, "peak_loan": max(0.0, -min(balance)),
            "net_member": net, "move_loan_total": loan_total, "move_interest_total": move_interest_total,
            "general_units": sum(general_units(t) for t in p["new"]),
            "total_units": sum(t["total"] for t in p["new"]), "far": far_check(p), "warnings": warn}


def yearly(p, res):
    """분석 시점부터 1년 단위로 묶은 현금흐름 표(억원)."""
    prep, start, end, T = int(p["prep_m"]), res["start"], res["end"], res["months"]
    rows = []
    for y in range(math.ceil(T / 12)):
        a, b = y * 12, min(T, y * 12 + 12)
        stages = [n for n, s, e in (("사업준비", 0, prep), ("이주·철거", prep, start), ("공사", start, end),
                                    ("입주·정산", end, T)) if s < b and e > a]
        row = {"연차": y + 1, "단계": "·".join(stages)}
        for k, v in res["flows"].items():
            row[k] = sum(v[a:b])
        row["순현금흐름"] = sum(row[k] for k in res["flows"])
        row["누적 잔액"] = res["balance"][b - 1]
        rows.append(row)
    return rows


def ratio_at_share(res, share):
    """공사비는 그대로 두고, 공사비가 총사업비에서 차지하는 비중이 share(0~1)일 때의 비례율.

    다른 단지의 비용 구조를 빌려 보는 눈금이다. 집값·이주비·청산 규모가 달라 그대로 들어맞지는 않는다."""
    return (res["revenue_total"] - res["cost"]["공사비"] / share) / res["prior"]


# ---------------------------------------------------------------- 평형별 분담금
def contribution(value, member_price, ratio):
    return member_price - value * ratio


def matrix(p, res):
    """기존 평형(행) x 신축 평형(열) 분담금(억원)."""
    return [[contribution(e["value"], unit_price(p, t, True), res["ratio"]) for t in p["new"]]
            for e in p["existing"]]


# ---------------------------------------------------------------- 재건축초과이익 환수
# 재건축초과이익 환수에 관한 법률 제12조(법률 제21065호). 상한(억원), 누진 기초액, 세율
RECHOBI = ((0.8, 0.0, 0.0), (1.3, 0.0, 0.10), (1.8, 0.05, 0.20), (2.3, 0.15, 0.30), (2.8, 0.30, 0.40),
           (math.inf, 0.50, 0.50))


def rechobi_charge(x):
    """1인당 평균이익(억원) -> 1인당 부담금(억원)."""
    low = 0.0
    for up, base, rate in RECHOBI:
        if x <= up:
            return base + max(0.0, x - low) * rate if rate else 0.0
        low = up
    return 0.0


def rechobi_relief(years, one_home):
    """제14조의2: 1세대1주택 보유 6년 이상 10%, 1년마다 10%p, 10년 50, 15년 60, 20년 70%."""
    if not one_home or years < 6:
        return 0.0
    for y, r in ((20, .7), (15, .6), (10, .5), (9, .4), (8, .3), (7, .2)):
        if years >= y:
            return r
    return 0.1


def rechobi(p, res):
    """조합원 1인당 평균 초과이익과 부담금(감경 전). p['rechobi_on']이 False면 0."""
    n = res["n_part"]
    years = min(10.0, p["rc_elapsed"] + res["end"] / 12)
    k = p["rc_recog"] / 100
    end_member = sum(t["member"] * unit_price(p, t) for t in p["new"]) * p["rc_end_mult"] / 100 * k
    end_v = end_member + res["revenue"]["일반분양"] + res["revenue"]["공공주택 인수"]
    start_v = p["rc_start_value"] * n * k
    normal = start_v * ((1 + p["rc_normal"] / 100) ** years - 1)
    dev = res["cost_total"]
    excess = (end_v - start_v - normal - dev) / n
    charge = rechobi_charge(max(0.0, excess)) if p["rechobi_on"] else 0.0
    return {"years": years, "capped": p["rc_elapsed"] + res["end"] / 12 > 10, "end": end_v / n,
            "start": start_v / n, "normal": normal / n, "dev": dev / n, "excess": excess, "charge": charge}


# ---------------------------------------------------------------- 내 세대
def _pv(flow, disc):
    d = (1 + disc / 100) ** (1 / 12)
    return sum(x / d ** i for i, x in enumerate(flow))


def irr(flow):
    """월 현금흐름의 연 환산 내부수익률(%). 부호가 바뀌지 않으면 None."""
    if not (min(flow) < 0 < max(flow)):
        return None
    items = [(i / 12, x) for i, x in enumerate(flow) if x]
    f = lambda a: sum(x / (1 + a) ** y for y, x in items)
    lo, hi = -0.95, 5.0
    f_lo = f(lo)
    if f_lo * f(hi) > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        if mid in (lo, hi):                              # 더 좁힐 수 없을 만큼 수렴
            break
        f_mid = f(mid)
        if f_lo * f_mid <= 0:
            hi = mid
        else:
            lo, f_lo = mid, f_mid
    return (lo + hi) / 2 * 100


def household(p, res, h):
    """한 세대의 분담금·필요현금·지금 매도 대비 손익(억원).

    '지금 매도' 비교: 팔면 현재 시세를 받고 같은 수준의 집에 세를 산다. 계속 보유하면 이주 전까지는 월세를 아끼고,
    이주~준공 동안은 두 경우 모두 월세를 내므로 서로 지워진다. 그래서 이주 중 월세는 '필요현금'에는 넣고
    '매도 대비 손익'에는 넣지 않는다.
    """
    t = p["new"][h["new"]]
    prep, start, end, T = int(p["prep_m"]), res["start"], res["end"], res["months"]
    price = unit_price(p, t, True)
    right = h["value"] * res["ratio"]
    contrib = price - right
    pay = [0.0] * (T + 1)                                # 0 = 현재, i = i개월 뒤
    tmp = [0.0] * T
    if contrib >= 0:
        _installments(tmp, contrib, p["pay_member"], start, end)
    else:
        tmp[end - 1] += contrib
    for i, x in enumerate(tmp):
        pay[i + 1] += x
    loan = move_loan(p, h["value"], price) if h["use_loan"] else 0.0
    own = p["move_interest_by"] != "조합"
    it_m = loan * p["move_rate"] / 100 / 12 if own else 0.0
    interest = [it_m if prep <= i - 1 < end else 0.0 for i in range(T + 1)]
    rent = [h["rent"] * MANWON if prep <= i - 1 < end else 0.0 for i in range(T + 1)]
    moving = [0.0] * (T + 1)
    moving[prep + 1] += h["moving"] * MANWON
    moving[end] += h["moving"] * MANWON
    rc = rechobi(p, res)
    relief = rechobi_relief(h["hold_years"] + end / 12, h["one_home"])
    charge = rc["charge"] * (1 - relief)
    tax = [0.0] * (T + 1)
    tax[T] = charge

    value_end = h["market_new"] * (1 + h["growth"] / 100) ** (end / 12)
    flow = [-pay[i] - interest[i] - moving[i] - tax[i] for i in range(T + 1)]
    for i in range(1, prep + 1):
        flow[i] += h["rent"] * MANWON                    # 이주 전 거주로 아끼는 월세
    flow[prep + 1] += loan
    flow[end] += value_end - loan
    flow[0] -= h["market_now"]
    npv = _pv(flow, h["disc"])
    d_end = (1 + h["disc"] / 100) ** (end / 12) / (1 + h["growth"] / 100) ** (end / 12)
    return {"price": price, "right": right, "contrib": contrib, "loan": loan, "interest": sum(interest),
            "rent": sum(rent), "moving": sum(moving), "rechobi": charge, "relief": relief, "rc": rc,
            "cash_need": contrib + sum(interest) + sum(rent) + sum(moving) + charge,
            "value_end": value_end, "npv": npv, "irr": irr(flow), "flow": flow,
            "breakeven_new": h["market_new"] - npv * d_end, "done_years": end / 12,
            "spend": {"분담금": pay, "이주비 이자": interest, "이주 중 월세": rent, "이사비": moving,
                      "재건축부담금": tax}}


# ---------------------------------------------------------------- 민감도
def with_(p, **kw):
    """일부 값만 바꾼 새 입력. 표와 목록은 원본과 함께 쓰므로 결과를 직접 고치지 말고 새 값을 넘긴다."""
    return {**p, **kw}


def delayed(p, years, growth):
    """착공 전 사업준비가 years년 길어지고 그 기간의 공사비 상승률이 growth%인 경우.

    run()이 착공 때까지 cost_escalation을 다시 곱하므로, 늘어난 기간만큼 그 몫을 나눠 이중 반영을 막는다."""
    T = p["prep_m"] + p["move_m"] + p["build_m"] + p["settle_m"]
    return with_(p, prep_m=int(p["prep_m"] + round(12 * years)),
                 admin_mult=p.get("admin_mult", 1.0) * (1 + 12 * years / T),
                 build_cost=p["build_cost"] * ((1 + growth / 100) / (1 + p["cost_escalation"] / 100)) ** years)


def breakeven_general(p, target, metric):
    """metric(p') = target 이 되는 일반분양가 배율(조합원 분양가는 고정). 0.2~5배 안에 없으면 None."""
    g0 = p.get("gen_mult", 1.0)
    f = lambda m: metric(with_(p, gen_mult=g0 * m)) - target
    lo, hi = 0.2, 5.0
    a, b = f(lo), f(hi)
    if a * b > 0:
        return None
    for _ in range(60):
        mid = (lo + hi) / 2
        c = f(mid)
        if a * c <= 0:
            hi = mid
        else:
            lo, a = mid, c
    return (lo + hi) / 2


def tornado(p, metric):
    """변수별 하한/상한에서의 결과. 폭은 불확실성을 통계로 추정한 값이 아니라 같은 잣대로 흔드는 가정이다."""
    g, c = p.get("gen_mult", 1.0), p["build_cost"]
    cases = [("일반분양가 ±10%", dict(gen_mult=g * .9), dict(gen_mult=g * 1.1)),
             ("공사비 ±10%", dict(build_cost=c * .9), dict(build_cost=c * 1.1)),
             ("단지 종전평가액 ±10%",
              dict(existing=[dict(e, value=e["value"] * .9) for e in p["existing"]]),
              dict(existing=[dict(e, value=e["value"] * 1.1) for e in p["existing"]])),
             ("사업비 대출금리 ±1%p", dict(loan_rate=max(0, p["loan_rate"] - 1)), dict(loan_rate=p["loan_rate"] + 1)),
             ("관리·기타 비율 ±20%", dict(admin_pct=p["admin_pct"] * .8, other_pct=p["other_pct"] * .8),
              dict(admin_pct=p["admin_pct"] * 1.2, other_pct=p["other_pct"] * 1.2)),
             ("공사기간 ±6개월", dict(build_m=max(1, p["build_m"] - 6)), dict(build_m=p["build_m"] + 6))]
    out = [{"name": n, "low": metric(with_(p, **lo)), "high": metric(with_(p, **hi))} for n, lo, hi in cases]
    return sorted(out, key=lambda x: -abs(x["high"] - x["low"]))


# ---------------------------------------------------------------- 재건축·리모델링·유지 비교
def compare(p, res, h, c, hh=None):
    """한 세대 기준 세 가지 선택의 분석기간 순가치(현재가치, 억원)와 탄소(tCO2e).

    순가치 = PV(기간 말 자산가치) + PV(더 좋은 집에 사는 가치) - PV(분담금·공사비·이자·월세·이사·부담금·수선·에너지)
    신축·리모델링이 만든 시세 차이는 각각 수명(life_new, life_rm) 동안 직선으로 사라진다. 사라지는 동안 누리는
    거주가치는 지금 집의 월세/시세 비율을 남은 시세 차이에 곱해 더한다(넣지 않으면 새 집 쪽이 부당하게 불리하다).
    수선비·에너지비·거주가치는 물가상승률 infl로 오른다. hh는 이미 계산한 household() 결과(없으면 계산한다).
    """
    e, t = p["existing"][h["old"]], p["new"][h["new"]]
    N = int(c["horizon"] * 12)
    g, d = (1 + h["growth"] / 100) ** (1 / 12), (1 + h["disc"] / 100) ** (1 / 12)
    w = (1 + c["infl"] / 100) ** (1 / 12)
    pv = lambda f: sum(x / d ** i for i, x in enumerate(f))
    hh = hh or household(p, res, h)
    if N < res["months"]:
        raise ModelError(f"분석기간은 재건축이 끝나는 {res['months'] / 12:.1f}년보다 길어야 합니다.")
    ef = c["elec_share"] * c["ef_elec"] + (1 - c["elec_share"]) * c["ef_gas"]

    def running(done, area_after, factor, repair_after):
        """준공 전은 기존 집, 준공 뒤는 새 집 기준 에너지비·수선비·에너지 탄소."""
        en, rp, co = [0.0] * (N + 1), [0.0] * (N + 1), 0.0
        for i in range(1, N + 1):
            new = i > done
            kwh = (area_after if new else e["area"]) * c["kwh_m2"] * (factor if new else 1.0) / 12
            en[i] = kwh * c["kwh_price"] * 1e-8 * w ** i
            rp[i] = (area_after if new else e["area"]) * (repair_after if new else c["repair_old"]) * 1e-8 * w ** i
            co += kwh * ef / 1000
        return en, rp, co

    def asset(now_new, done, life):
        extra = (now_new - h["market_now"]) * max(0.0, 1 - (N - done) / 12 / life)
        return (h["market_now"] + extra) * g ** N / d ** N

    def living(now_new, done, life):
        """준공 뒤 지금 집보다 비싼 만큼 더 누리는 거주가치의 현재가치."""
        return pv([0.0 if i <= done else h["rent"] * MANWON * (now_new / h["market_now"] - 1)
                   * max(0.0, 1 - (i - done) / 12 / life) * w ** i for i in range(N + 1)])

    out = {}
    # 유지
    en, rp, co = running(N + 1, e["area"], 1.0, c["repair_old"])
    out["유지"] = {"자산가치": h["market_now"] * g ** N / d ** N, "공사·분담금": 0.0, "이자·월세·이사": 0.0,
                 "재건축부담금": 0.0, "수선": pv(rp), "에너지": pv(en), "내재탄소": 0.0, "운영탄소": co,
                 "거주가치 차이": 0.0}
    # 재건축
    en, rp, co = running(res["end"], t["area"], c["f_new"], c["repair_new"])
    s = hh["spend"]
    loan_pv = hh["loan"] / d ** (int(p["prep_m"]) + 1) - hh["loan"] / d ** res["end"]
    gfa_new = res["gfa"] * t["supply"] / sum(x["supply"] * x["total"] for x in p["new"])
    gfa_old = e["area"] * c["gfa_per_area"]
    out["재건축"] = {"자산가치": asset(h["market_new"], res["end"], c["life_new"]), "공사·분담금": pv(s["분담금"]),
                  "이자·월세·이사": pv(s["이주비 이자"]) + pv(s["이주 중 월세"]) + pv(s["이사비"]) - loan_pv,
                  "재건축부담금": pv(s["재건축부담금"]), "수선": pv(rp), "에너지": pv(en),
                  "내재탄소": (gfa_new * c["embodied"] + gfa_old * c["demolition"]) / 1000, "운영탄소": co,
                  "거주가치 차이": living(h["market_new"], res["end"], c["life_new"])}
    # 리모델링
    a, b = int(c["rm_prep"]), int(c["rm_prep"] + c["rm_build"])
    if N < b:
        raise ModelError("분석기간이 리모델링 기간보다 짧습니다.")
    area_rm = e["area"] * (1 + c["rm_area_pct"] / 100)
    gfa_rm = area_rm * c["gfa_per_area"]
    x = c["rm_extra_pct"] / 100
    gross = gfa_rm * (1 + x) / PY * c["rm_cost"] * MANWON * (1 + c["rm_other_pct"] / 100)
    income = x * area_rm * c["supply_per_area"] / PY * t["price"] * p.get("gen_mult", 1.0) * MANWON
    pay = [0.0] * (N + 1)
    tmp = [0.0] * b
    _installments(tmp, gross - income, p["pay_member"], a, b)
    for i, v in enumerate(tmp):
        pay[i + 1] = v
    rent = [h["rent"] * MANWON if a < i <= b else 0.0 for i in range(N + 1)]
    mv = [0.0] * (N + 1)
    mv[a + 1] += h["moving"] * MANWON
    mv[b] += h["moving"] * MANWON
    en, rp, co = running(b, area_rm, c["f_rm"], c["repair_rm"])
    out["리모델링"] = {"자산가치": asset(c["market_rm"], b, c["life_rm"]), "공사·분담금": pv(pay),
                   "이자·월세·이사": pv(rent) + pv(mv), "재건축부담금": 0.0, "수선": pv(rp), "에너지": pv(en),
                   "내재탄소": gfa_rm * (1 + x) * c["embodied"] * c["rm_embodied"] / 1000, "운영탄소": co,
                   "거주가치 차이": living(c["market_rm"], b, c["life_rm"])}
    for v in out.values():
        v["총비용"] = sum(v[k] for k in ("공사·분담금", "이자·월세·이사", "재건축부담금", "수선", "에너지"))
        v["순가치"] = v["자산가치"] + v["거주가치 차이"] - v["총비용"]
        v["탄소 합계"] = v["내재탄소"] + v["운영탄소"]
    for v in out.values():
        v["유지 대비"] = v["순가치"] - out["유지"]["순가치"]
    return {k: out[k] for k in ("재건축", "리모델링", "유지")}
