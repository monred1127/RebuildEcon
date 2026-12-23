# -*- coding: utf-8 -*-
"""기본값 읽기, 프로젝트 저장/불러오기."""
import copy
import json
import math
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
DEFAULTS = json.loads((DATA / "defaults.json").read_text(encoding="utf-8"))
CASES = json.loads((DATA / "cases.json").read_text(encoding="utf-8"))
VERSION = 1

EXISTING_COLS = {"name": str, "area": float, "units": int, "value": float}
NEW_COLS = {"name": str, "area": float, "supply": float, "total": int, "member": int, "rent": int, "sale": int,
            "price": float}


def default_project():
    p = {k: v["v"] for k, v in DEFAULTS["params"].items()}
    p.update({k: list(v["v"]) for k, v in DEFAULTS["pay"].items()})
    p.update(copy.deepcopy(DEFAULTS["tables"]))
    return {"version": VERSION, "name": "예시 단지", "p": p,
            "h": {k: v["v"] for k, v in DEFAULTS["household"].items()},
            "c": {k: v["v"] for k, v in DEFAULTS["compare"].items()}}


def clean_rows(rows, cols):
    """표에서 빈 줄을 버리고 자료형을 맞춘다. 이름만 있고 숫자가 빈 줄은 0으로 읽혀 점검에서 걸린다."""
    out = []
    for r in rows:
        if all(r.get(c) in (None, "") or r.get(c) != r.get(c) for c in cols):
            continue
        row = {}
        for c, typ in cols.items():
            v = r.get(c)
            blank = v is None or v != v
            row[c] = (str(v) if not blank else "이름 없음") if typ is str else typ(0 if blank else v)
        out.append(row)
    return out


def dumps(project):
    return json.dumps(project, ensure_ascii=False, indent=1)


def loads(text):
    """저장 파일을 읽는다. 모르는 항목은 버리고, 없는 항목은 기본값으로 채우며, 형식이 틀리면 ValueError."""
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as ex:
        raise ValueError("JSON 형식이 아닙니다.") from ex
    if not isinstance(raw, dict) or not isinstance(raw.get("p"), dict):
        raise ValueError("이 프로그램에서 저장한 파일이 아닙니다.")
    out = default_project()
    out["name"] = str(raw.get("name", out["name"]))[:60]
    for part in ("p", "h", "c"):
        got = raw.get(part, {})
        if not isinstance(got, dict):
            raise ValueError(f"'{part}' 항목의 형식이 잘못됐습니다.")
        for k, base in out[part].items():
            if k not in got:
                continue
            v = got[k]
            if part == "p" and k in ("existing", "new"):
                if not isinstance(v, list) or not all(isinstance(r, dict) for r in v):
                    raise ValueError(f"'{k}' 표의 형식이 잘못됐습니다.")
                try:
                    v = clean_rows(v, EXISTING_COLS if k == "existing" else NEW_COLS)
                except (TypeError, ValueError) as ex:
                    raise ValueError(f"'{k}' 표에 숫자가 아닌 값이 있습니다.") from ex
            elif isinstance(base, list):
                if not isinstance(v, list) or len(v) != 3 or not all(_num(x) for x in v):
                    raise ValueError(f"'{k}' 값은 숫자 3개여야 합니다.")
            elif isinstance(base, bool):
                if not isinstance(v, bool):
                    raise ValueError(f"'{k}' 값은 true/false여야 합니다.")
            elif isinstance(base, str):
                if v not in ("조합", "개인"):
                    raise ValueError(f"'{k}' 값을 알 수 없습니다: {v}")
            elif not _num(v):
                raise ValueError(f"'{k}' 값이 숫자가 아닙니다.")
            out[part][k] = v
    for k, tbl in (("old", "existing"), ("new", "new")):
        out["h"][k] = int(max(0, min(out["h"][k], len(out["p"][tbl]) - 1)))
    return out


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
