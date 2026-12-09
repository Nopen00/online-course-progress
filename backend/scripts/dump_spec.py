"""제출 문서용 메타데이터 추출: API 경로·입력·권한·오류 코드 + 테이블 정의 → docs/제출/spec.json
사용: .venv/Scripts/python scripts/dump_spec.py  (이후 python docs/제출/build_docs.py)"""
import inspect
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.routing import APIRoute  # noqa: E402

from app import models  # noqa: E402, F401
from app.db import Base, RawBase  # noqa: E402
from app.main import app  # noqa: E402
from app.raw_models import RawCourse  # noqa: E402, F401

OUT = Path(__file__).resolve().parents[2] / "docs" / "제출" / "spec.json"
CODE_RE = re.compile(r'AppError\((\d{3}), "([A-Z_]+)"')


def _auth(dependant) -> tuple[str, str | None]:
    """(인증 쪽, 권한 'menu/action')"""
    side, perm = "없음", None
    for d in dependant.dependencies:
        call = d.call
        name = getattr(call, "__qualname__", "")
        if name.startswith("require_permission"):
            nv = inspect.getclosurevars(call).nonlocals
            perm = f"{nv['menu']}/{nv['action']}"  # 인증 쪽은 안쪽 의존성(_current)에서 정해진다
        elif name.startswith("_current"):
            side = "관리자" if inspect.getclosurevars(call).nonlocals["side"] == "admin" else "사용자"
        s, p = _auth(d)
        if s != "없음":
            side = s
        perm = perm or p
    return side, perm


def _codes(fn) -> list[tuple[int, str]]:
    src = inspect.getsource(fn)
    codes = set(CODE_RE.findall(src))
    if "forbidden(" in src:
        codes.add(("403", "FORBIDDEN"))
    # 같은 모듈의 보조 함수(_target, _guard_last_super, _course, _assignee, resolve 등)에서 나는 오류도 포함
    mod = sys.modules[fn.__module__]
    for name, helper in vars(mod).items():
        if callable(helper) and getattr(helper, "__module__", None) == fn.__module__ and re.search(rf"\b{name}\(", src) and helper is not fn:
            try:
                hsrc = inspect.getsource(helper)
            except (OSError, TypeError):
                continue
            codes |= set(CODE_RE.findall(hsrc))
            if "forbidden(" in hsrc:
                codes.add(("403", "FORBIDDEN"))
    return sorted((int(s), c) for s, c in codes)


def _schema(ref_or_schema, comps):
    if "$ref" in ref_or_schema:
        return comps[ref_or_schema["$ref"].split("/")[-1]]
    return ref_or_schema


def _type(p, comps) -> str:
    if "anyOf" in p:
        return " | ".join(_type(x, comps) for x in p["anyOf"] if x.get("type") != "null") + " (null 허용)"
    if "$ref" in p:
        return p["$ref"].split("/")[-1]
    t = p.get("type", "")
    if "enum" in p:
        return f"{t} ({' / '.join(map(str, p['enum']))})"
    if t == "array":
        return f"array[{_type(p.get('items', {}), comps)}]"
    if p.get("format") == "binary":
        return "file"
    return t


def _limits(p) -> str:
    parts = []
    for k, label in (("minLength", "최소 길이"), ("maxLength", "최대 길이"), ("minimum", "최소"), ("maximum", "최대")):
        if k in p:
            parts.append(f"{label} {p[k]}")
    if "default" in p and p["default"] is not None:
        parts.append(f"기본 {p['default']}")
    return ", ".join(parts)


def _routes(routes, prefix=""):
    # FastAPI 0.16x는 include_router를 _IncludedRouter로 감싸 두므로 펼친다.
    for r in routes:
        if isinstance(r, APIRoute):
            yield prefix + r.path, r
        elif hasattr(r, "original_router"):
            yield from _routes(r.original_router.routes, prefix + r.include_context.prefix)


def api_spec():
    oa = app.openapi()
    comps = oa.get("components", {}).get("schemas", {})
    out = []
    for path, r in _routes(app.routes):
        op = oa["paths"][path]["post"]
        fields = []
        body = op.get("requestBody", {}).get("content", {})
        if body:
            ctype, media = next(iter(body.items()))
            sch = _schema(media["schema"], comps)
            req = set(sch.get("required", []))
            for name, p in sch.get("properties", {}).items():
                fields.append({"name": name, "type": _type(p, comps), "required": name in req, "limits": _limits(p)})
        else:
            ctype = None
        side, perm = _auth(r.dependant)
        out.append({"path": path, "tag": (r.tags or ["공통"])[0], "status": r.status_code or 200, "content_type": ctype,
                    "fields": fields, "auth": side, "permission": perm, "errors": _codes(r.endpoint)})
    return out


def table_spec():
    tables = []
    for db, meta in (("edu_app", Base.metadata), ("edu_raw", RawBase.metadata)):
        for t in meta.sorted_tables:
            uniques = {c.name for con in t.constraints if con.__class__.__name__ == "UniqueConstraint" for c in con.columns if len(con.columns) == 1}
            multi = [[c.name for c in con.columns] for con in t.constraints if con.__class__.__name__ == "UniqueConstraint" and len(con.columns) > 1]
            cols = [{"name": c.name, "type": str(c.type), "nullable": c.nullable, "pk": c.primary_key,
                     "fk": ", ".join(f"{fk.column.table.name}.{fk.column.name}" for fk in c.foreign_keys),
                     "unique": c.unique or c.name in uniques, "index": bool(c.index)} for c in t.columns]
            tables.append({"db": db, "name": t.name, "columns": cols, "unique_together": multi})
    return tables


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"apis": api_spec(), "tables": table_spec()}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"저장: {OUT}")
