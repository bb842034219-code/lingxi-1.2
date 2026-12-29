from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .config import app_data_dir


@dataclass
class PluginInfo:
    plugin_id: str
    name: str
    version: str
    description: str
    source: str
    enabled: bool = True


BUILTIN_PLUGINS = [
    ("translation", "截图翻译", "调用用户配置的翻译接口处理选中文本。"),
    ("proofread", "AI 校对", "调用用户配置的 AI 文本模型校对 OCR 结果。"),
    ("table_export", "表格导出", "将 OCR 表格结构导出为 CSV / Excel。"),
    ("formula", "公式工具", "在线数学公式识别及文本到 LaTeX 的近似转换。"),
    ("batch_ocr", "批量识别", "批量处理本地图片文件。"),
    ("pdf_ocr", "PDF 识别", "逐页渲染 PDF 并执行本地 OCR。"),
]


def plugin_directory() -> Path:
    path = app_data_dir() / "plugins"
    path.mkdir(parents=True, exist_ok=True)
    return path


def discover_plugins(config: dict) -> list[PluginInfo]:
    flags = config.get("plugins", {})
    items = [PluginInfo(pid, name, "内置", desc, "系统内置", bool(flags.get(pid, True)))
             for pid, name, desc in BUILTIN_PLUGINS]
    for manifest in plugin_directory().glob("*/plugin.json"):
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                continue
            plugin_id = str(data.get("id", "")).strip()
            name = str(data.get("name", "")).strip()
            if not plugin_id or not name:
                continue
            items.append(PluginInfo(plugin_id, name, str(data.get("version", "0.0.0")),
                                    str(data.get("description", "第三方插件")), str(manifest.parent),
                                    bool(data.get("enabled", False))))
        except (OSError, json.JSONDecodeError, TypeError):
            continue
    return items


def save_plugin_flags(config: dict, flags: dict[str, bool]) -> dict:
    updated = dict(config)
    updated["plugins"] = {**config.get("plugins", {}), **flags}
    return updated
