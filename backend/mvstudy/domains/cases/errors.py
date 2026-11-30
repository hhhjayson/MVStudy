"""2 号域的统一错误；code 取值与 docs/interfaces.md 保持一致。

全平台错误响应固定是 ``{"error": {"code": "...", "message": "..."}}``，
所以用例里抛异常、路由里映射，两边共用一套。
"""

from __future__ import annotations


class CatalogError(Exception):
    """带 HTTP 语义的业务错误；路由层直接映射成 {"error": {...}}。"""

    def __init__(self, code: str, message: str, status: int) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def invalid(message: str) -> CatalogError:
    return CatalogError("invalid_params", message, 400)


def not_found(message: str = "案例不存在或不在可读范围。") -> CatalogError:
    """越权读与真不存在统一返回 404，不泄露资源是否存在。"""

    return CatalogError("not_found", message, 404)


def forbidden(message: str = "无权执行该操作。") -> CatalogError:
    return CatalogError("forbidden", message, 403)


def invalid_material(message: str) -> CatalogError:
    """材料登记不合法：类型/可见范围不认识，或引用的文件不存在。

    契约 C2 明确用 ``invalid_material``，不要退回泛化的 ``invalid_params``——
    调用方（4 号、前端）要能据此定位是"材料配错了"还是"标题没填"。
    """

    return CatalogError("invalid_material", message, 400)


def unknown_algorithm(message: str) -> CatalogError:
    """算法标识或版本不存在；算法目录未接入时也用它。"""

    return CatalogError("unknown_algorithm", message, 400)
