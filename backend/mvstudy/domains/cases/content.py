"""把 Markdown 与 ipynb 变成"可定位、只读"的结构。

两条铁律：

1. 只解析，不执行。这里没有 exec / eval，也不调 nbconvert --execute；
   活动脚本和单元格内容始终是静态文本。
2. 绝不把材料原文当 HTML 交出去。前端按纯文本渲染，否则一个
   ``<script>`` 就能偷走学生 token。

输出的每一个片段都带 locator / index，
供 5 号 RAG 引用、供前端定位到"课堂说的那一节/那个单元格"。
"""

from __future__ import annotations

import json

# 单份材料最多解析这么多章节 / 单元格；超出部分截断并标记，避免恶意大文件拖垮进程。
MAX_CELLS = 500
MAX_SECTIONS = 200

MARKDOWN_TYPE = "text/markdown"
NOTEBOOK_TYPE = "application/x-ipynb+json"


class ContentError(ValueError):
    """解析失败；调用方把它降级成"未提供/无法解析"，不要抛 500。"""


def split_markdown(text: str) -> list[dict]:
    """按标题行切章节；locator 用标题文字，前端与 5 号都靠它定位。

    返回 ``[{"locator": str, "level": int, "text": str}]``。
    第一个标题之前的正文归入 locator 为 ``"开头"``、level 为 0 的一节；
    若开头没有正文，该节不返回。
    """

    sections: list[dict] = []
    current = {"locator": "开头", "level": 0, "lines": []}
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("#"):
            hashes = len(stripped) - len(stripped.lstrip("#"))
            # 只认 1~6 个 #，且后面必须是空格或行尾；`#标签` 与 `#######` 都不算标题。
            if 1 <= hashes <= 6 and stripped[hashes : hashes + 1] in (" ", ""):
                if current["lines"] or current["locator"] == "开头":
                    sections.append(current)
                current = {
                    "locator": stripped[hashes:].strip() or f"第 {len(sections) + 1} 节",
                    "level": hashes,
                    "lines": [],
                }
                continue
        current["lines"].append(line)
    if current["lines"] or not sections:
        sections.append(current)

    result = [
        {
            "locator": item["locator"],
            "level": item["level"],
            "text": "\n".join(item["lines"]).strip(),
        }
        for item in sections
        # 丢弃"开头"那种既无正文也无标题的空壳；有 level 的空章节（标题紧跟标题）保留。
        if "\n".join(item["lines"]).strip() or item["level"]
    ]
    return result[:MAX_SECTIONS]


def parse_notebook(raw: bytes) -> dict:
    """按原顺序输出单元格，只保留源码文本，丢弃 outputs 与活动内容。

    返回 ``{"cells": [...], "language": str, "cell_count": int, "truncated": bool}``；
    每个单元格是 ``{"index", "kind", "source", "has_output"}``，
    ``index`` 从 1 开始，就是它在 notebook 里的原始序号。
    """

    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ContentError("notebook 不是合法的 UTF-8 JSON。") from error
    if not isinstance(payload, dict):
        raise ContentError("notebook 顶层必须是对象。")

    cells = payload.get("cells")
    if not isinstance(cells, list):
        raise ContentError("缺少 cells 数组。")

    parsed: list[dict] = []
    for index, cell in enumerate(cells[:MAX_CELLS], start=1):
        if not isinstance(cell, dict):
            continue
        source = cell.get("source", "")
        if isinstance(source, list):
            source = "".join(str(part) for part in source)
        cell_type = "markdown" if cell.get("cell_type") == "markdown" else "code"
        parsed.append(
            {
                "index": index,
                "kind": cell_type,
                "source": str(source),
                # outputs 一律不返回：里面可能带 HTML/JS，属于"活动内容"。
                "has_output": bool(cell.get("outputs")),
            }
        )

    kernel = payload.get("metadata", {}).get("kernelspec", {})
    if not isinstance(kernel, dict):
        kernel = {}
    return {
        "cells": parsed,
        "language": kernel.get("language", "python"),
        "cell_count": len(parsed),
        "truncated": len(cells) > MAX_CELLS,
    }


def parse_material(raw: bytes | None, kind: str, media_type: str) -> dict:
    """按材料类型分派；解析不出来时降级为 available=False，不要抛 500。

    缺件、编码错误、notebook 损坏都只降级，不向上抛异常——
    一份坏材料不该让整个案例详情返回 500。
    """

    if raw is None:
        return {"available": False, "reason": "未提供"}

    media_type = media_type or ""
    is_notebook = media_type == NOTEBOOK_TYPE or (
        kind == "code" and _looks_like_notebook(raw)
    )
    try:
        if kind == "lecture" or media_type.startswith(MARKDOWN_TYPE):
            return {
                "available": True,
                "format": "markdown",
                "sections": split_markdown(raw.decode("utf-8")),
            }
        if is_notebook:
            return {"available": True, "format": "notebook", **parse_notebook(raw)}
        if media_type.startswith("text/"):
            return {"available": True, "format": "text", "text": raw.decode("utf-8")}
    except (ContentError, UnicodeDecodeError) as error:
        return {"available": False, "reason": f"无法解析：{error}"}

    return {"available": True, "format": "binary"}


def _looks_like_notebook(raw: bytes) -> bool:
    """媒体类型没写对时的兜底：看开头是不是带 cells 的 JSON 对象。"""

    head = raw.lstrip()[:64]
    if not head.startswith(b"{"):
        return False
    try:
        return "cells" in json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return False
