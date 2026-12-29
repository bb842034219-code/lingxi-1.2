from __future__ import annotations

from pathlib import Path
from typing import Callable, Any
import math

from PIL import Image

from .ocr_engine import create_ocr_engine, lines_to_text

ProgressCallback = Callable[..., None]
MAX_BATCH_FILES = 250
MAX_IMAGE_BYTES = 100 * 1024 * 1024
MAX_IMAGE_PIXELS = 100_000_000
MAX_PDF_RENDER_PIXELS = 35_000_000


def _check_image_size(path: str) -> None:
    file_size = Path(path).stat().st_size
    if file_size > MAX_IMAGE_BYTES:
        raise RuntimeError(f"图片文件超过 100 MB：{Path(path).name}")
    with Image.open(path) as source:
        width, height = source.size
        if width <= 0 or height <= 0 or width * height > MAX_IMAGE_PIXELS:
            raise RuntimeError(f"图片尺寸超过安全上限（100 MP）：{Path(path).name}")
        source.verify()


def recognize_image_batch(
    paths: list[str], config: dict, progress: ProgressCallback | None = None
) -> list[dict[str, Any]]:
    """Recognize a batch with one engine; report individual file errors and continue."""
    if not paths:
        return []
    if len(paths) > MAX_BATCH_FILES:
        raise RuntimeError(f"一次最多选择 {MAX_BATCH_FILES} 张图片，请分批处理。")
    engine = create_ocr_engine(config.get("ocr_engine", "rapidocr"), config)
    results: list[dict[str, Any]] = []
    total = len(paths)
    kept_first_boxes = False
    for index, path in enumerate(paths, 1):
        try:
            _check_image_size(path)
            with Image.open(path) as source:
                image = source.convert("RGB")
            lines = engine.recognize(image)
            results.append({
                "source": path,
                "text": lines_to_text(lines),
                # Keep only the first successful image's boxes to bound memory.
                "lines": lines if not kept_first_boxes else [],
                "error": "",
            })
            kept_first_boxes = True
        except Exception as exc:
            results.append({"source": path, "text": "", "lines": [], "error": str(exc)})
        finally:
            if progress:
                progress(index, total, Path(path).name)
    return results


def _pdf_render_matrix(fitz, page, dpi: int):
    """Render a page at the requested DPI, capped to avoid huge temporary bitmaps."""
    scale = max(36, min(int(dpi), 300)) / 72.0
    width = max(1.0, float(page.rect.width) * scale)
    height = max(1.0, float(page.rect.height) * scale)
    pixels = width * height
    if pixels > MAX_PDF_RENDER_PIXELS:
        scale *= math.sqrt(MAX_PDF_RENDER_PIXELS / pixels)
    return fitz.Matrix(scale, scale)


def recognize_pdf_document(
    path: str,
    config: dict,
    max_pages: int = 200,
    dpi: int = 180,
    progress: ProgressCallback | None = None,
) -> list[dict[str, Any]]:
    """Extract native PDF text first and OCR image-only pages with bounded rendering."""
    try:
        import fitz
    except ImportError as exc:
        raise RuntimeError("缺少 PDF 处理组件 PyMuPDF。请重新安装灵犀 OCR 依赖。") from exc

    results: list[dict[str, Any]] = []
    with fitz.open(path) as document:
        if document.needs_pass:
            raise RuntimeError("该 PDF 已加密或需要密码。请先解除密码保护后再识别。")
        page_count = len(document)
        if page_count == 0:
            return []
        if page_count > max_pages:
            raise RuntimeError(f"PDF 共 {page_count} 页，当前安全上限为 {max_pages} 页。请拆分文件后识别。")
        engine = None
        for index, page in enumerate(document, 1):
            image = None
            try:
                native_text = (page.get_text("text") or "").strip()
                lines = []
                if native_text:
                    text = native_text
                    page_engine = "PDF 原生文本"
                    if index == 1:
                        # A failed thumbnail render should not discard valid native PDF text.
                        try:
                            pix = page.get_pixmap(matrix=_pdf_render_matrix(fitz, page, dpi), alpha=False)
                            image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                        except Exception:
                            image = None
                else:
                    if engine is None:
                        engine = create_ocr_engine(config.get("ocr_engine", "rapidocr"), config)
                    pix = page.get_pixmap(matrix=_pdf_render_matrix(fitz, page, dpi), alpha=False)
                    image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                    lines = engine.recognize(image)
                    text = lines_to_text(lines)
                    page_engine = "PDF 离线 OCR"
                results.append({
                    "page": index,
                    "image": image.copy() if index == 1 and image else None,
                    "text": text,
                    "lines": lines if index == 1 else [],
                    "engine": page_engine,
                    "error": "",
                })
            except Exception as exc:
                results.append({
                    "page": index,
                    "image": image.copy() if index == 1 and image else None,
                    "text": "",
                    "lines": [],
                    "engine": "页面处理失败",
                    "error": str(exc),
                })
            finally:
                if progress:
                    progress(index, page_count)
    return results
