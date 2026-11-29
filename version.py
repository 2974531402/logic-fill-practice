# -*- coding: utf-8 -*-
"""应用元信息与更新检查：名称、版本号、GitHub 更新源。"""
import json
import urllib.request

APP_NAME = "逻辑填空"
APP_VERSION = "1.0.0"
GITHUB_REPO = "2974531402/logic-fill-practice"
API_RELEASES = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
UA = f"{APP_NAME}/{APP_VERSION}"


def repo_url():
    return f"https://github.com/{GITHUB_REPO}"


def _parse(v):
    """把 'v1.2.3' / '1.2.3' 解析成整数列表 [1, 2, 3]。"""
    parts = []
    for p in str(v).lstrip("vV").split("."):
        try:
            parts.append(int(p))
        except ValueError:
            break
    return parts


def is_newer(current, latest):
    """latest 版本是否高于 current。"""
    return _parse(latest) > _parse(current)


def fetch_latest():
    """查询最新 Release，返回其 JSON dict（无 Release / 网络失败时抛异常）。"""
    req = urllib.request.Request(
        API_RELEASES,
        headers={"User-Agent": UA, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def find_exe_asset(release):
    """从 Release 的 assets 里找出安装包（.exe），找不到返回 None。"""
    for a in release.get("assets", []):
        if (a.get("name") or "").lower().endswith(".exe"):
            return a
    return None


def download(url, dest, progress_cb=None):
    """下载文件到 dest；progress_cb(done_bytes, total_bytes) 可选。"""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(65536)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if progress_cb and total:
                progress_cb(done, total)
    return dest
