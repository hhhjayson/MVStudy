"""02 号票开发种子：造一个自制案例（v1），可重复执行。

用法（仓库根、虚拟环境下）：
    python -m mvstudy.domains.cases.seed

为什么自制：课程真实材料没有授权，不能直接抄；这里只造一份
"结构齐全"的样例（讲义 + notebook + 数据 + 习题 + 教师答案），
够把 C1 的五类材料、两档可见范围都跑通。
"""

from __future__ import annotations

import json

from sqlalchemy import select

from mvstudy.db import build_engine, build_session_factory
from mvstudy.domains.platform import User, create_file

from .models import Case, CaseVersion, Material

CASE_ID = "demo-edge"

LECTURE = """# 边缘检测入门

## 为什么需要边缘

灰度突变的地方往往就是物体边界。

## 双阈值怎么选

低阈值负责"连成线"，高阈值负责"起头"。

## 常见错误

低阈值大于高阈值时，结果只剩噪声。
"""

NOTEBOOK = json.dumps(
    {
        "cells": [
            {
                "cell_type": "markdown",
                "metadata": {},
                "source": ["## 第一步：读图\n", "把图片转成灰度图。"],
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "import cv2\n",
                    "gray = cv2.imread('sample.png', 0)\n",
                    "print(gray.shape)",
                ],
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": ["edges = cv2.Canny(gray, 50, 150)\n", "print(edges.sum())"],
            },
        ],
        "metadata": {"kernelspec": {"language": "python", "name": "python3"}},
        "nbformat": 4,
        "nbformat_minor": 5,
    },
    ensure_ascii=False,
)

# 数据材料用 CSV：text/csv 走 parse_material 的文本分支，
# 学生打开详情就能直接看到表格内容，不需要再点一次下载。
DATASET = """图像文件,低阈值,高阈值,边缘像素数
sample-01.png,50,150,18432
sample-02.png,50,200,12077
sample-03.png,80,150,15094
"""

EXERCISE = """1. 把高阈值从 150 调到 200，观察边缘数量变化。
2. 解释为什么低阈值必须小于高阈值。
"""

ANSWER = """参考答案：高阈值升高后，起头点变少，边缘更稀疏。低阈值必须小于高阈值，
否则 Canny 的滞后阈值判定没有"弱边"可供连接。
"""

# (kind, 标题, 内容, media_type, 可见范围)
# 顺序与 models.MATERIAL_KINDS 一致：讲义 → 代码 → 数据 → 习题 → 答案。
MATERIALS = (
    ("lecture", "原理讲义", LECTURE, "text/markdown", "course"),
    ("code", "实验 notebook", NOTEBOOK, "application/x-ipynb+json", "course"),
    ("dataset", "参数对比数据", DATASET, "text/csv", "course"),
    ("exercise", "课后习题", EXERCISE, "text/plain", "course"),
    ("answer", "教师参考答案", ANSWER, "text/plain", "staff"),
)

# 文件名后缀跟着媒体类型走，免得 CSV 落库时挂一个 .txt 的壳。
_EXTENSIONS = {"dataset": ".csv"}


def seed(session) -> str:
    """幂等：案例已存在就跳过。返回 case_id。"""

    existing = session.execute(select(Case).where(Case.case_id == CASE_ID)).scalar_one_or_none()
    if existing is not None:
        return CASE_ID

    maintainer = session.execute(select(User).where(User.login == "t01")).scalar_one_or_none()
    if maintainer is None:
        raise SystemExit(
            "请先执行平台种子：python -m mvstudy.domains.platform.seed"
        )
    actor = {
        "user_id": maintainer.user_id,
        "display_name": maintainer.display_name,
        "role_id": maintainer.role_id,
        "permissions": ["case.read", "case.write"],
        "classes": [],
    }

    # 先落文件（create_file 自己提交），再一次性写"案例 + 版本 + 材料"三张表，
    # 让发布动作是原子的：不会出现 current_version 指向不存在的版本。
    files = [
        create_file(
            session,
            actor,
            name=f"{CASE_ID}-{kind}{_EXTENSIONS.get(kind, '.txt')}",
            media_type=media_type,
            data=body.encode("utf-8"),
        )
        for kind, _title, body, media_type, _visibility in MATERIALS
    ]

    session.add(Case(case_id=CASE_ID, current_version=1))
    session.add(
        CaseVersion(
            case_id=CASE_ID,
            version=1,
            title="边缘检测入门",
            category="边缘检测",
            level="入门",
            description="自制样例：讲义 + notebook + 数据 + 习题 + 教师答案。",
        )
    )
    # cases → case_versions 的外键是 DEFERRABLE INITIALLY DEFERRED，
    # 所以这两行可以在同一事务里先后插入，提交时才校验。
    session.flush()

    for index, ((kind, title, _body, _media_type, visibility), row) in enumerate(
        zip(MATERIALS, files), start=1
    ):
        session.add(
            Material(
                material_id=f"{CASE_ID}-m{index}",
                case_id=CASE_ID,
                version=1,
                kind=kind,
                file_id=row.file_id,
                title=title,
                visibility=visibility,
            )
        )
    session.commit()
    return CASE_ID


def main() -> None:
    session = build_session_factory(build_engine())()
    try:
        case_id = seed(session)
    finally:
        session.close()
    print(f"案例种子就绪：{case_id}")


if __name__ == "__main__":
    main()
