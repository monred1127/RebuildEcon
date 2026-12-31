# -*- coding: utf-8 -*-
"""30년 뒤에도 재건축의 가치가 있는가.

세 가지를 같은 잣대로 잰다. 한 세대 기준, 사업을 시작하는 시점의 가격으로 계산한 뒤 오늘 물가로 되돌린 억원이다.
  지금      : 지금 재건축
  미루기    : gen_years년 뒤로 미뤘다가 재건축
  다시      : 지금 재건축한 집을 준공 gen_years년 뒤 다시 재건축

  오르는 집값 = 준공 때 새 집값 - 재건축하지 않았을 때의 그 집값
  드는 돈     = 분담금 + 이주비 이자(개인 부담일 때) + 이주 중 월세 + 이사비
  남는 값     = 오르는 집값 - 드는 돈

재건축부담금은 30년 뒤 제도를 알 수 없어 세 경우 모두 뺀다. 할인도 하지 않는다(세 경우의 기준이 같다).
"""
from __future__ import annotations

from core import model as m

# (이름, 집값 상승률, 공사비 상승률) %/년. 물가 2%일 때 앞의 둘은 '실질 불변'과 '과거 추세'
SCENARIOS = (("집값·공사비 모두 물가만큼", 2.0, 2.0), ("과거 추세 그대로", 6.17, 4.0),
             ("공사비만 과거 추세", 2.0, 4.0), ("집값 정체", 0.0, 2.0))
CASES = ("지금", "미루기", "다시")


def scaled(p, price, cost):
    """모든 집값을 price배, 공사비를 cost배로 바꾼 사업."""
    return m.with_(
        p, existing=[dict(e, value=e["value"] * price) for e in p["existing"]],
        new=[dict(t, price=t["price"] * price) for t in p["new"]],
        build_cost=p["build_cost"] * cost, public_cost_m2=p["public_cost_m2"] * cost, extra_cost=p["extra_cost"] * cost,
        shop_value=p["shop_value"] * price, shop_member_rev=p["shop_member_rev"] * price,
        shop_general_rev=p["shop_general_rev"] * price, move_cap=p["move_cap"] * price)


def second_project(p, h, c):
    """지금 재건축한 단지를 다시 재건축하는 사업(오늘 가격). 모든 세대가 같은 평형을 돌려받는다.

    용적률이 늘어난 만큼만 새 세대가 생기고, 그중 public_ratio_legal%는 공공주택, 나머지가 일반분양이다.
    공공임대·공공분양 세대도 소유자(공공)가 같은 조건으로 참여한다고 본다."""
    used = m.far_check(p)["far_used"]
    allowed = max(used, c["far_future"] or 0)
    k = allowed / used - 1
    pub = p["public_ratio_legal"] / 100
    aged = aged_price(h, c, c["gen_years"]) / h["market_new"]
    new = [dict(t, total=t["total"] * (1 + k), member=t["total"], rent=t["total"] * k * pub, sale=0) for t in p["new"]
           if t["total"] > 0]
    old = [{"name": t["name"], "area": t["area"], "units": t["total"], "value": m.unit_price(p, t) * aged}
           for t in p["new"] if t["total"] > 0]
    shop = p["shop_member_rev"] + p["shop_general_rev"]
    return m.with_(p, existing=old, new=new, far_plan=used, far_legal=allowed, far_extra=0, cashout_pct=0, extra_cost=0,
                   gfa_total=p["gfa_total"] * (1 + k), shop_value=shop * aged, shop_member_rev=shop, shop_general_rev=0)


def aged_price(h, c, age):
    """준공 age년 뒤의 집값(오늘 가격). 신축 프리미엄이 life_new 동안 직선으로 사라진다."""
    return h["market_now"] + (h["market_new"] - h["market_now"]) * max(0.0, 1 - age / c["life_new"])


def _setup(p, h, c, case, end=None):
    """집값·공사비 상승률과 무관한 준비: (시작 시점 년, 사업, 내 세대). end는 지금 사업의 준공월(없으면 계산)."""
    hh = dict(h)
    if case != "다시":
        return (0.0 if case == "지금" else float(c["gen_years"])), p, hh
    years = (m.run(p)["end"] if end is None else end) / 12 + c["gen_years"]
    base = second_project(p, h, c)
    # 세대수가 0인 평형은 빠지므로 내 평형의 순번을 다시 찾는다
    idx = min(sum(t["total"] > 0 for t in p["new"][:h["new"]]), len(base["existing"]) - 1)
    hh.update(old=idx, new=idx, value=base["existing"][idx]["value"])
    return years, base, hh


def one(p, h, c, case, growth=None, cost_growth=None, setup=None):
    """한 경우의 결과(억원, 오늘 물가). 상승률만 바꿔 되풀이할 때는 setup에 _setup() 결과를 넘긴다."""
    g = h["growth"] if growth is None else growth
    cg = c["cost_growth"] if cost_growth is None else cost_growth
    years, base, hh = setup or _setup(p, h, c, case)
    price, cost, w = ((1 + x / 100) ** years for x in (g, cg, c["infl"]))
    q = m.with_(scaled(base, price, cost), rechobi_on=False)
    r = m.run(q)
    hh = dict(hh, value=hh["value"] * price, rent=h["rent"] * w, moving=h["moving"] * w)
    s = m.household(q, r, hh)
    old = aged_price(h, c, c["gen_years"] + r["end"] / 12) if case == "다시" else h["market_now"]
    gain = (h["market_new"] - old) * price
    need = s["cash_need"]
    return {"시작": years, "용적률 전": m.far_check(p)["far_used"] if case == "다시" else None,
            "용적률": r["far"]["far_used"], "총세대": r["total_units"], "일반분양": r["general_units"],
            "일반분양 비중": r["general_units"] / r["total_units"], "비례율": r["ratio"] * 100,
            "분담금": s["contrib"] / w, "부대": (need - s["contrib"]) / w, "드는 돈": need / w, "오르는 집값": gain / w,
            "남는 값": (gain - need) / w}


def scenarios(p, h, c):
    """[(이름, 집값, 공사비, {경우: 남는 값})]. 첫 줄은 지금 입력값."""
    rows = [("지금 입력값", h["growth"], c["cost_growth"])] + list(SCENARIOS)
    ready = {k: _setup(p, h, c, k) for k in ("미루기", "다시")}
    return [(n, g, cg, {k: one(p, h, c, k, g, cg, s)["남는 값"] for k, s in ready.items()}) for n, g, cg in rows]


def verdict(base, others):
    """지금 입력값의 남는 값과 다른 시나리오의 남는 값 -> (판정, 유리한 시나리오 수)."""
    n = sum(x >= 0 for x in others)
    if base >= 0:
        return ("가치 있음" if n == len(others) else "조건부로 있음"), n
    return ("가치 없음" if n == 0 else "지금 가정으로는 없음"), n


def _root(f, lo, hi):
    a, b = f(lo), f(hi)
    if a >= 0:
        return lo
    if b < 0:
        return None
    for _ in range(40):
        mid = (lo + hi) / 2
        if f(mid) >= 0:
            hi = mid
        else:
            lo = mid
    return hi


def needed_far(p, h, c):
    """다시 재건축할 때 남는 값이 0이 되는 허용 용적률(%). 1,000%까지 없으면 None."""
    used, end = m.far_check(p)["far_used"], m.run(p)["end"]

    def left(far):
        cc = dict(c, far_future=far)
        return one(p, h, cc, "다시", setup=_setup(p, h, cc, "다시", end))["남는 값"]

    return _root(left, used, max(1000.0, used * 2))


def needed_growth(p, h, c, case):
    """남는 값이 0이 되는 집값 상승률(%/년). 0~15% 안에 없으면 None."""
    ready = _setup(p, h, c, case)
    return _root(lambda x: one(p, h, c, case, growth=x, setup=ready)["남는 값"], 0.0, 15.0)


def lasting(p, res, h, c, last=60):
    """분석기간을 늘려 가며 본 재건축의 유지 대비 이득 [(연, 억원)]. 오늘 가치이며 '재건축·리모델링·유지'와 같은 계산이다."""
    first, hh = -(-res["months"] // 12), m.household(p, res, h)
    return [(y, m.compare(p, res, h, dict(c, horizon=y), hh)["재건축"]["유지 대비"]) for y in range(first, max(last, first) + 1)]
