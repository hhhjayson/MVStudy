"""02 号业务域：案例目录、材料可见范围、案例版本与算法绑定。

对外只导出跨域需要的用例；模型与私有函数留在域内。
"""

from .catalog import list_cases, read_case, read_material
from .errors import CatalogError
from .models import Case, CaseVersion, Material

__all__ = [
    "Case",
    "CaseVersion",
    "CatalogError",
    "Material",
    "list_cases",
    "read_case",
    "read_material",
]
