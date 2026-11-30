"""C1 的 HTTP 面（列表、指定版本详情、材料内容）。

路由只做四件事：解析入参、取当前身份、调用用例、映射响应。
授权与可见范围全在 access.py / catalog.py 里，这里不写第二份判定。

当前身份由宿主在 before_request 注入 ``g.current_actor``，结构同 U2 响应；
未登录时它就是 None，catalog 会抛 401。
"""

from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify, request

from .catalog import list_cases, read_case, read_material
from .errors import CatalogError
from .publish import create_case, publish_version

cases_api = Blueprint("cases", __name__, url_prefix="/api")

# 关键词最长 100 字；再长只会拖慢 ilike，没有实际检索价值。
KEYWORD_LIMIT = 100


def _error(code: str, message: str, status: int):
    return jsonify({"error": {"code": code, "message": message}}), status


def _session():
    return current_app.extensions["session_factory"]()


def _actor() -> dict | None:
    actor = getattr(g, "current_actor", None)
    return actor if isinstance(actor, dict) and actor else None


def _query(name: str) -> str | None:
    """取查询参数：空串按"没传"处理，避免 category= 把结果筛成空。"""

    value = request.args.get(name)
    if value is None:
        return None
    value = value.strip()
    return value or None


@cases_api.get("/cases")
def list_cases_view():
    session = _session()
    try:
        items = list_cases(
            session,
            _actor(),
            keyword=(_query("q") or "")[:KEYWORD_LIMIT] or None,
            category=_query("category"),
            level=_query("level"),
        )
    except CatalogError as error:
        return _error(error.code, error.message, error.status)
    finally:
        session.close()
    return jsonify({"items": items}), 200


@cases_api.get("/cases/<case_id>/versions/<int:version>")
def read_case_view(case_id: str, version: int):
    session = _session()
    try:
        payload = read_case(session, _actor(), case_id, version)
    except CatalogError as error:
        return _error(error.code, error.message, error.status)
    finally:
        session.close()
    return jsonify(payload), 200


@cases_api.get("/cases/<case_id>/versions/<int:version>/materials/<material_id>")
def read_material_view(case_id: str, version: int, material_id: str):
    session = _session()
    try:
        payload = read_material(session, _actor(), case_id, version, material_id)
    except CatalogError as error:
        return _error(error.code, error.message, error.status)
    finally:
        session.close()
    return jsonify(payload), 200


@cases_api.post("/cases")
def create_case_view():
    """新建案例：返回 201，body 是 ``{case_id, version: 1}``。"""

    session = _session()
    try:
        payload = create_case(session, _actor(), request.get_json(silent=True))
    except CatalogError as error:
        return _error(error.code, error.message, error.status)
    finally:
        session.close()
    return jsonify(payload), 201


@cases_api.post("/cases/<case_id>/versions")
def publish_version_view(case_id: str):
    """修订：版本号由服务端递增，返回 ``{case_id, version: n+1}``。"""

    session = _session()
    try:
        payload = publish_version(
            session, _actor(), case_id, request.get_json(silent=True)
        )
    except CatalogError as error:
        return _error(error.code, error.message, error.status)
    finally:
        session.close()
    return jsonify(payload), 201
