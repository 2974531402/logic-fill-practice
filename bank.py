# -*- coding: utf-8 -*-
"""联网下载并解析 ERRRC/xingcezhenti 行测真题（言语理解·逻辑填空）。

数据源: https://github.com/ERRRC/xingcezhenti （公开仓库，2016-2026 国考+省考行测真题）
仅拉取「03-言语理解与表达」目录的 Markdown 原文，解析出其中的「逻辑填空」题。
依赖：仅 Python 标准库（urllib / json / re / os）。
"""
import json
import os
import re
import urllib.parse
import urllib.request

MODULE_DIR = "03-言语理解与表达"
API_LIST = ("https://api.github.com/repos/ERRRC/xingcezhenti/contents/"
            + urllib.parse.quote(MODULE_DIR) + "?ref=main")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) logic-fill-practice/1.0"


def _get(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def download_bank(target_dir, progress_cb=None):
    """下载言语理解模块所有 md 到 target_dir，返回 (成功数, 总数)。

    progress_cb(done, total, name, ok) 在每下载一个文件后回调（在工作线程中触发）。
    """
    os.makedirs(target_dir, exist_ok=True)
    items = json.loads(_get(API_LIST))
    files = [it for it in items if it.get("type") == "file" and it["name"].endswith(".md")]
    total, ok = len(files), 0
    for i, it in enumerate(files):
        name = re.sub(r'[\\/:*?"<>|]', "_", it["name"])
        try:
            data = _get(it["download_url"]).decode("utf-8")
            with open(os.path.join(target_dir, name), "w", encoding="utf-8") as f:
                f.write(data)
            ok += 1
        except Exception:
            pass  # 单个文件失败跳过，不影响整体
        if progress_cb:
            progress_cb(i + 1, total, it["name"], ok)
    return ok, total


_RE_TITLE = re.compile(r"^##\s*第\s*\d+\s*题", re.M)
_RE_OPT = re.compile(r"^-\s*\*\*([A-D])\*\*\.?\s*(.*)$", re.M)
_RE_ANS = re.compile(r"\*\*答案\*\*[:：]\s*([A-D])")
_RE_SUB = re.compile(r"<sub>(.*?)</sub>")


def _clean_stem(raw):
    """清洗题干：去掉提问句、把横线（连续空格）替换为醒目的全角下划线。"""
    lines = []
    for ln in raw.splitlines():
        s = ln.strip()
        if not s:
            continue
        if "最恰当" in s and len(s) <= 25:  # 提问句（如“填入画横线部分最恰当的一项是”）
            continue
        lines.append(s)
    text = "\n".join(lines)
    text = re.sub(r"[ \u3000\u00a0]{2,}", "＿＿＿", text)  # 横线（含不换行空格）
    return text.strip()


def parse_block(block):
    """解析单个题目块，仅保留逻辑填空题。返回 dict 或 None。"""
    m = _RE_SUB.search(block)
    if not m or "逻辑填空" not in m.group(1):
        return None
    am = _RE_ANS.search(block)
    if not am:
        return None
    answer = ord(am.group(1)) - ord("A")
    opts = []
    for om in _RE_OPT.finditer(block):
        opts.append(re.sub(r"✅", "", om.group(2)).strip())
    if len(opts) != 4:
        return None
    body = block[block.find("\n", m.end()) + 1:]
    fo = _RE_OPT.search(body)
    stem = _clean_stem(body[:fo.start()] if fo else body)
    if not stem:
        return None
    expl = ""
    em = re.search(r"\*\*官方解析\*\*\s*", block)
    if em:
        expl = block[em.end():]
        expl = re.sub(r"【文段出处】[^\n]*", "", expl)
        expl = re.sub(r"---\s*$", "", expl.strip()).strip()
    return {"stem": stem, "options": opts, "answer": answer, "explanation": expl}


def parse_md(text):
    """解析一个 md 文件，返回该文件内的逻辑填空题目列表。

    每道题除题干/选项/答案/解析外，还会写入结构化元信息：
        region  地区（如「国考」「河北」）
        year    年份（如「2025」）
        module  模块（如「言语理解与表达」）
    """
    meta = {}
    fm = re.match(r"^---\n(.*?)\n---", text, re.S)
    if fm:
        for ln in fm.group(1).splitlines():
            km = re.match(r'^(.*?)[:：]\s*"(.*)"\s*$', ln.strip())
            if km:
                meta[km.group(1).strip()] = km.group(2).strip()
    parts = [v for v in (meta.get("年份"), meta.get("地区")) if v]
    tag = " · ".join(parts)

    titles = list(_RE_TITLE.finditer(text))
    qs = []
    for i, tm in enumerate(titles):
        end = titles[i + 1].start() if i + 1 < len(titles) else len(text)
        q = parse_block(text[tm.start():end])
        if q:
            q["meta"] = tag
            q["region"] = meta.get("地区", "")
            q["year"] = meta.get("年份", "")
            q["module"] = meta.get("模块", "")
            qs.append(q)
    return qs


# 命中即视为「国考」（国家公务员考试）的地区关键词
_GK_KEYWORDS = ("国考", "国家", "中央", "联考")


def is_guokao(region):
    """判断地区是否属于国考（国家公务员考试）。"""
    r = (region or "").strip()
    return any(k in r for k in _GK_KEYWORDS)


def region_category(region):
    """返回地区所属大类：'国考' 或 '省考'（各省市）。"""
    return "国考" if is_guokao(region) else "省考"


def load_bank_questions(cache_file):
    """读取缓存的题库 JSON，返回列表；不存在或损坏返回 None。"""
    if os.path.exists(cache_file):
        try:
            with open(cache_file, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None
    return None


def build_and_cache(bank_dir, cache_file):
    """扫描 bank_dir 下所有 md，解析并写入 cache_file，返回题目列表。"""
    qs = []
    for name in sorted(os.listdir(bank_dir)):
        if not name.endswith(".md"):
            continue
        with open(os.path.join(bank_dir, name), encoding="utf-8") as f:
            qs.extend(parse_md(f.read()))
    with open(cache_file, "w", encoding="utf-8") as f:
        json.dump(qs, f, ensure_ascii=False)
    return qs


def update_bank(bank_dir, cache_file, progress_cb=None):
    """下载并解析缓存，返回 (题目列表, 下载成功数, 文件总数)。"""
    ok, total = download_bank(bank_dir, progress_cb)
    qs = build_and_cache(bank_dir, cache_file)
    return qs, ok, total


def main():
    base = os.path.dirname(os.path.abspath(__file__))
    qs, ok, total = update_bank(
        os.path.join(base, "bank"), os.path.join(base, "bank.json"),
        progress_cb=lambda i, t, n, o: print(f"[{i}/{t}] {n}", flush=True))
    print(f"下载 {ok}/{total} 个文件，共解析出 {len(qs)} 道逻辑填空题")


if __name__ == "__main__":
    main()

