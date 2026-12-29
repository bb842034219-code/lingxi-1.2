from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import cv2
from PIL import Image


@dataclass
class OCRLine:
    text: str
    box: list[list[float]]
    score: float

    @property
    def x(self) -> float:
        return min(point[0] for point in self.box)

    @property
    def y(self) -> float:
        return min(point[1] for point in self.box)

    @property
    def height(self) -> float:
        return max(point[1] for point in self.box) - min(point[1] for point in self.box)


class OfflineOCREngine:
    """RapidOCR/ONNX Runtime based offline recognizer."""

    def __init__(self) -> None:
        self._engine: Any = None

    def _load(self) -> None:
        if self._engine is None:
            try:
                from rapidocr import RapidOCR
            except ImportError as exc:
                raise RuntimeError(
                    "未安装离线 OCR 引擎。请先运行项目目录中的 install.bat。"
                ) from exc
            self._engine = RapidOCR()

    def recognize(self, image: Image.Image) -> list[OCRLine]:
        self._load()
        pil_image = image.convert("RGB")
        try:
            result = self._engine(pil_image)
        except Exception as exc:
            raise RuntimeError(f"离线 OCR 识别失败：{exc}") from exc
        lines: list[OCRLine] = []
        if result is None:
            return lines
        # RapidOCR >= 3.10 returns a RapidOCROutput dataclass with boxes/txts/scores.
        boxes = getattr(result, "boxes", None)
        texts = getattr(result, "txts", None)
        scores = getattr(result, "scores", None)
        if boxes is not None and texts is not None and scores is not None:
            for box, text, score in zip(boxes, texts, scores):
                try:
                    points = [[float(p[0]), float(p[1])] for p in box]
                    if str(text).strip():
                        lines.append(OCRLine(text=str(text).strip(), box=points, score=float(score)))
                except (TypeError, ValueError, IndexError):
                    continue
        else:
            # Compatibility path for older RapidOCR return values.
            legacy_items = result[0] if isinstance(result, tuple) else result
            for item in legacy_items or []:
                try:
                    box, text, score = item[0], str(item[1]), float(item[2])
                    points = [[float(p[0]), float(p[1])] for p in box]
                    if text.strip():
                        lines.append(OCRLine(text=text.strip(), box=points, score=score))
                except (TypeError, ValueError, IndexError):
                    continue
        lines.sort(key=lambda line: (round(line.y / 8), line.x))
        return lines


def lines_to_text(lines: list[OCRLine]) -> str:
    """Reconstruct reading order using a conservative line grouping heuristic."""
    if not lines:
        return ""
    sorted_lines = sorted(lines, key=lambda line: (line.y, line.x))
    groups: list[list[OCRLine]] = []
    for line in sorted_lines:
        center = line.y + max(line.height, 1) / 2
        placed = False
        for group in groups:
            group_center = sum(item.y + max(item.height, 1) / 2 for item in group) / len(group)
            typical_height = max(8.0, sum(max(item.height, 1) for item in group) / len(group))
            if abs(center - group_center) <= typical_height * 0.65:
                group.append(line)
                placed = True
                break
        if not placed:
            groups.append([line])
    groups.sort(key=lambda group: min(line.y for line in group))
    return "\n".join("  ".join(item.text for item in sorted(group, key=lambda item: item.x)) for group in groups)


def extract_table(lines: list[OCRLine]) -> list[list[str]]:
    """Estimate a rectangular table using OCR row bands and aligned left edges.

    This is a lightweight heuristic, not a table-structure recognition model.
    Empty cells are preserved when column positions can be inferred.
    """
    if not lines:
        return []
    sorted_lines = sorted(lines, key=lambda line: (line.y, line.x))
    heights = sorted(max(line.height, 1.0) for line in sorted_lines)
    median_h = heights[len(heights) // 2]
    row_tolerance = max(8.0, median_h * 0.75)
    rows: list[list[OCRLine]] = []
    for line in sorted_lines:
        center_y = line.y + max(line.height, 1.0) / 2
        if rows:
            last_center = sum(item.y + max(item.height, 1.0) / 2 for item in rows[-1]) / len(rows[-1])
            if abs(center_y - last_center) <= row_tolerance:
                rows[-1].append(line)
                continue
        rows.append([line])

    # Cluster cell left edges into candidate columns. A tighter threshold avoids
    # merging neighboring columns while tolerating small detection jitter.
    x_threshold = max(8.0, min(24.0, median_h * 0.65))
    x_positions = sorted(line.x for row in rows for line in row)
    clusters: list[list[float]] = []
    for x in x_positions:
        if clusters and abs(x - (sum(clusters[-1]) / len(clusters[-1]))) <= x_threshold:
            clusters[-1].append(x)
        else:
            clusters.append([x])
    centers = [sum(cluster) / len(cluster) for cluster in clusters]
    output: list[list[str]] = []
    for row in rows:
        cells = [""] * len(centers)
        for line in sorted(row, key=lambda item: item.x):
            column = min(range(len(centers)), key=lambda idx: abs(line.x - centers[idx]))
            value = line.text.strip()
            cells[column] = f"{cells[column]} {value}".strip() if cells[column] else value
        while cells and not cells[-1]:
            cells.pop()
        output.append(cells)
    return output


class TesseractOCREngine:
    """Optional offline Tesseract adapter. Requires a separately installed Tesseract binary."""

    def __init__(self, command: str = "", language: str = "chi_sim+eng") -> None:
        self.command = command.strip()
        self.language = language.strip() or "chi_sim+eng"

    def recognize(self, image: Image.Image) -> list[OCRLine]:
        try:
            import pytesseract
            from pytesseract import Output
        except ImportError as exc:
            raise RuntimeError("未安装 pytesseract。请安装项目依赖后重试。") from exc
        if self.command:
            pytesseract.pytesseract.tesseract_cmd = self.command
        try:
            data = pytesseract.image_to_data(
                image.convert("RGB"), lang=self.language,
                config="--psm 6", output_type=Output.DICT,
            )
        except Exception as exc:
            raise RuntimeError(
                "Tesseract 离线引擎不可用。请安装 Tesseract OCR，并在设置中填写 tesseract.exe 路径；"
                f"同时安装 chi_sim / eng 语言数据。详细信息：{exc}"
            ) from exc
        lines: list[OCRLine] = []
        count = len(data.get("text", []))
        for i in range(count):
            text = str(data["text"][i]).strip()
            try:
                score = float(data.get("conf", [0] * count)[i]) / 100.0
                left = float(data["left"][i]); top = float(data["top"][i])
                width = float(data["width"][i]); height = float(data["height"][i])
            except (TypeError, ValueError, IndexError):
                continue
            if text and width > 0 and height > 0 and score >= 0:
                box = [[left, top], [left + width, top], [left + width, top + height], [left, top + height]]
                lines.append(OCRLine(text=text, box=box, score=score))
        lines.sort(key=lambda line: (round(line.y / 8), line.x))
        return lines


def create_ocr_engine(engine_name: str = "rapidocr", config: dict | None = None):
    """Create one reusable local OCR backend (important for batch/PDF throughput)."""
    config = config or {}
    if engine_name == "tesseract":
        settings = config.get("tesseract", {})
        return TesseractOCREngine(settings.get("cmd", ""), settings.get("lang", "chi_sim+eng"))
    return OfflineOCREngine()


def recognize_with_engine(image: Image.Image, engine_name: str = "rapidocr", config: dict | None = None) -> list[OCRLine]:
    """Convenience wrapper for one-off recognition tasks."""
    return create_ocr_engine(engine_name, config).recognize(image)
