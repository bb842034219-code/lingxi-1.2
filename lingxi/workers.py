from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PIL import Image

from .ocr_engine import recognize_with_engine, lines_to_text
from .documents import recognize_image_batch, recognize_pdf_document
from .providers import OpenAICompatibleVisionProvider, OpenAICompatibleTextProvider, LibreTranslateProvider


class OfflineOCRWorker(QThread):
    completed = Signal(object, str)
    failed = Signal(str)

    def __init__(self, image: Image.Image, config: dict | None = None):
        super().__init__()
        self.image = image.copy()
        self.config = config or {}

    def run(self):
        try:
            engine_name = self.config.get("ocr_engine", "rapidocr")
            lines = recognize_with_engine(self.image, engine_name, self.config)
            self.completed.emit(lines, lines_to_text(lines))
        except Exception as exc:
            self.failed.emit(str(exc))


class BatchOCRWorker(QThread):
    completed = Signal(object)
    failed = Signal(str)
    progress = Signal(int, int, str)

    def __init__(self, paths: list[str], config: dict):
        super().__init__()
        self.paths = list(paths)
        self.config = config

    def run(self):
        try:
            results = recognize_image_batch(self.paths, self.config, self.progress.emit)
            self.completed.emit(results)
        except Exception as exc:
            self.failed.emit(f"批量识别失败：{exc}")


class PDFOCRWorker(QThread):
    completed = Signal(object)
    failed = Signal(str)
    progress = Signal(int, int)

    def __init__(self, path: str, config: dict, max_pages: int = 200, dpi: int = 180):
        super().__init__()
        self.path = path
        self.config = config
        self.max_pages = max_pages
        self.dpi = dpi

    def run(self):
        try:
            results = recognize_pdf_document(
                self.path, self.config, max_pages=self.max_pages, dpi=self.dpi,
                progress=self.progress.emit,
            )
            self.completed.emit(results)
        except Exception as exc:
            self.failed.emit(f"PDF 识别失败：{exc}")


class OnlineOCRWorker(QThread):
    completed = Signal(str)
    failed = Signal(str)

    def __init__(self, image: Image.Image, config: dict):
        super().__init__()
        self.image = image.copy()
        self.config = config

    def run(self):
        try:
            cfg = self.config.get("online_ocr", {})
            provider = OpenAICompatibleVisionProvider(cfg.get("endpoint", ""), cfg.get("api_key", ""), cfg.get("model", ""))
            self.completed.emit(provider.recognize(self.image))
        except Exception as exc:
            self.failed.emit(str(exc))


class FormulaWorker(QThread):
    completed = Signal(str)
    failed = Signal(str)

    def __init__(self, image: Image.Image, config: dict):
        super().__init__()
        self.image = image.copy()
        self.config = config

    def run(self):
        try:
            cfg = self.config.get("online_ocr", {})
            provider = OpenAICompatibleVisionProvider(cfg.get("endpoint", ""), cfg.get("api_key", ""), cfg.get("model", ""))
            self.completed.emit(provider.recognize_formula(self.image))
        except Exception as exc:
            self.failed.emit(str(exc))


class TranslationWorker(QThread):
    completed = Signal(str)
    failed = Signal(str)

    def __init__(self, text: str, config: dict):
        super().__init__()
        self.text = text
        self.config = config

    def run(self):
        try:
            cfg = self.config.get("translation", {})
            provider = LibreTranslateProvider(cfg.get("endpoint", ""), cfg.get("api_key", ""))
            result = provider.translate(self.text, cfg.get("source", "auto"), cfg.get("target", "zh"))
            self.completed.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


class ProofreadWorker(QThread):
    completed = Signal(str)
    failed = Signal(str)

    def __init__(self, text: str, config: dict):
        super().__init__()
        self.text = text
        self.config = config

    def run(self):
        try:
            cfg = self.config.get("online_ocr", {})
            provider = OpenAICompatibleTextProvider(cfg.get("endpoint", ""), cfg.get("api_key", ""), cfg.get("model", ""))
            self.completed.emit(provider.proofread(self.text))
        except Exception as exc:
            self.failed.emit(str(exc))


class UpdateCheckWorker(QThread):
    completed = Signal(object)
    failed = Signal(str)

    def __init__(self, repository: str, current_version: str):
        super().__init__()
        self.repository = repository.strip().strip("/")
        self.current_version = current_version

    def run(self):
        try:
            from .updater import check_github_release
            self.completed.emit(check_github_release(self.repository, self.current_version))
        except Exception as exc:
            self.failed.emit(str(exc))


class DownloadUpdateWorker(QThread):
    completed = Signal(str)
    failed = Signal(str)
    progress = Signal(int)

    def __init__(self, url: str, target_directory: str):
        super().__init__()
        self.url = url
        self.target_directory = Path(target_directory)

    def run(self):
        try:
            import urllib.request
            from urllib.parse import urlparse
            parsed = urlparse(self.url)
            if parsed.scheme != "https" or parsed.hostname not in {
                "github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com"
            }:
                raise RuntimeError("更新下载地址不是受信任的 GitHub HTTPS 地址，已取消下载。")
            self.target_directory.mkdir(parents=True, exist_ok=True)
            filename = Path(parsed.path).name or "LingxiOCR-Update.exe"
            if not filename.lower().endswith(".exe"):
                filename = "LingxiOCR-Update.exe"
            destination = self.target_directory / filename
            temporary = destination.with_suffix(destination.suffix + ".download")
            request = urllib.request.Request(self.url, headers={"User-Agent": "LingxiOCR-Updater"})
            with urllib.request.urlopen(request, timeout=45) as response:
                final_url = urlparse(response.geturl())
                if final_url.scheme != "https" or final_url.hostname not in {
                    "github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com"
                }:
                    raise RuntimeError("更新下载发生了非受信任的重定向，已取消下载。")
                stream_context = temporary.open("wb")
                with stream_context as stream:
                    total = int(response.headers.get("Content-Length") or 0)
                    if total > 700 * 1024 * 1024:
                        raise RuntimeError("更新文件超过 700 MB 安全上限。")
                    downloaded = 0
                    while True:
                        chunk = response.read(1024 * 1024)
                        if not chunk:
                            break
                        downloaded += len(chunk)
                        if downloaded > 700 * 1024 * 1024:
                            raise RuntimeError("更新文件超过 700 MB 安全上限。")
                        stream.write(chunk)
                        if total:
                            self.progress.emit(min(100, int(downloaded * 100 / total)))
            if not temporary.exists() or temporary.stat().st_size < 1024 * 1024:
                raise RuntimeError("更新安装包下载不完整或文件异常。")
            with temporary.open("rb") as downloaded_file:
                if downloaded_file.read(2) != b"MZ":
                    raise RuntimeError("下载文件不是有效的 Windows 可执行文件（PE/MZ 签名缺失）。")
            temporary.replace(destination)
            self.completed.emit(str(destination))
        except Exception as exc:
            try:
                if "temporary" in locals() and temporary.exists():
                    temporary.unlink()
            except OSError:
                pass
            self.failed.emit(f"下载更新失败：{exc}")
