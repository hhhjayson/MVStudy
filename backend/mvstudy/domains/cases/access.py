"""材料可见范围与功能权限的唯一判定点。

规矩：任何返回材料的地方（列表、详情、材料内容下载）都必须走
``visible_materials()`` 或 ``can_read_material()``，不许在别处再写一遍 if。

可见范围只有两档：``course`` 已登录可读、``staff`` 仅教师与维护者。
答案、参考实现一律按 ``staff`` 建立。未登录（actor 为 None）一律不可读。
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from .errors import CatalogError, forbidden
from .models import Material

# 案例维护能力对应的权限码。种子数据里 teacher 没有这一项，
# 因此判定必须同时接受 role_id == "teacher"，见 can_manage_cases()。
MANAGE_PERMISSION = "case.write"
TEACHER_ROLE = "teacher"


def require(actor: dict[str, Any] | None, permission: str) -> dict[str, Any]:
    """未登录抛 401，缺少功能权限抛 403。

    只用于纯功能权限码（如 ``case.read``）。判断"能否维护案例"请改用
    ``require_case_manager()``——直接传 ``case.write`` 会把教师挡在门外。
    """

    if not actor:
        raise CatalogError("unauthenticated", "请先登录。", 401)
    if permission not in actor.get("permissions", []):
        raise forbidden(f"缺少 {permission} 权限。")
    return actor


def can_manage_cases(actor: dict[str, Any] | None) -> bool:
    """能否新建案例或发布新版本。

    两个条件任一成立即可：持有 ``case.write``，或角色为教师。
    教师这条是兜底——团队已定案不在平台种子里给 teacher 补 ``case.write``。
    """

    if not actor:
        return False
    if MANAGE_PERMISSION in actor.get("permissions", []):
        return True
    return actor.get("role_id") == TEACHER_ROLE


def require_case_manager(actor: dict[str, Any] | None) -> dict[str, Any]:
    """C2 的守卫；不满足 can_manage_cases 时抛 401 / 403。"""

    if not actor:
        raise CatalogError("unauthenticated", "请先登录。", 401)
    if not can_manage_cases(actor):
        raise forbidden("需要案例维护权限。")
    return actor


def can_see_staff_material(actor: dict[str, Any] | None) -> bool:
    """答案、参考实现等 staff 材料是否可见。

    与维护权限同源：持有 ``case.write`` 或角色为教师。
    """

    return can_manage_cases(actor)


def can_read_material(actor: dict[str, Any] | None, material: Material) -> bool:
    """单份材料是否可读。

    未登录一律不可读——即使 ``course`` 也不放行，避免某个调用点漏了登录守卫
    就直接漏出课程材料。``course`` 面向已登录用户，``staff`` 另看
    can_see_staff_material()。
    """

    if not actor:
        return False
    if material.visibility == "course":
        return True
    return can_see_staff_material(actor)


def visible_materials(
    actor: dict[str, Any] | None, materials: Iterable[Material]
) -> list[Material]:
    """按可见范围裁剪材料列表，保持原有顺序。

    列表与详情两条路径共用此函数，保证同一份数据两处结论一致。
    """

    return [material for material in materials if can_read_material(actor, material)]
