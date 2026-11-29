# -*- coding: utf-8 -*-
"""错题本持久化：把做错的题保存到本地 JSON 文件（wrong_book.json）。

每条记录与题库题目结构一致（stem / options / answer / explanation / meta）。
仅依赖 Python 标准库，提供 加载 / 保存 / 去重添加 / 删除 的极简封装。
"""
import json
import os


def load(path):
    """读取错题本，返回题目列表；文件不存在或损坏时返回空列表。"""
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                return data
        except Exception:
            pass
    return []


def save(path, items):
    """把错题本写回磁盘（失败时静默忽略，不影响刷题）。"""
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False)
    except Exception:
        pass


def add(items, q):
    """去重添加一道错题；已存在时原样返回，否则返回新增后的新列表。"""
    stem = q.get("stem")
    if any(x.get("stem") == stem for x in items):
        return items
    return items + [dict(q)]


def remove(items, stem):
    """按题干删除错题，返回删除后的新列表。"""
    return [x for x in items if x.get("stem") != stem]
