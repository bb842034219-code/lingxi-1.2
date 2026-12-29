from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass


@dataclass
class ReleaseInfo:
    repository: str
    current_version: str
    latest_version: str
    html_url: str
    release_name: str
    asset_url: str = ""
    asset_name: str = ""
    is_update_available: bool = False


def _version_tuple(value: str) -> tuple[int, ...]:
    numbers = re.findall(r"\d+", value.lstrip("vV"))
    return tuple(int(part) for part in numbers[:4]) or (0,)


def check_github_release(repository: str, current_version: str) -> ReleaseInfo:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise RuntimeError("请先在设置中填写 GitHub 仓库，格式为 owner/repository。")
    url = f"https://api.github.com/repos/{repository}/releases/latest"
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "LingxiOCR-Updater"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"GitHub 更新服务返回 HTTP {exc.code}。请确认仓库公开且已发布 Release。") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"检查更新失败：{exc}") from exc
    latest = str(payload.get("tag_name") or "").lstrip("vV")
    if not latest:
        raise RuntimeError("GitHub Release 没有 tag_name，无法判断版本。")
    assets = payload.get("assets") or []
    preferred_name = "lingxiocr-setup-windows-x64.exe"
    preferred = next((a for a in assets if str(a.get("name", "")).lower() == preferred_name), None)
    if preferred is None:
        preferred = next((a for a in assets if str(a.get("name", "")).lower().endswith(".exe")), None)
    return ReleaseInfo(
        repository=repository, current_version=current_version, latest_version=latest,
        html_url=str(payload.get("html_url", "")), release_name=str(payload.get("name") or latest),
        asset_url=str(preferred.get("browser_download_url", "")) if preferred else "",
        asset_name=str(preferred.get("name", "")) if preferred else "",
        is_update_available=_version_tuple(latest) > _version_tuple(current_version),
    )
