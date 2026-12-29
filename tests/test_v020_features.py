from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from openpyxl import load_workbook

from lingxi.exporters import export_table_excel
from lingxi.plugins import save_plugin_flags, discover_plugins
from lingxi.updater import _version_tuple, check_github_release


def test_excel_export_creates_readable_workbook(tmp_path):
    target = tmp_path / "table.xlsx"
    export_table_excel(target, [["名称", "数量"], ["铅笔", "12"]])
    workbook = load_workbook(target, data_only=True)
    sheet = workbook.active
    assert sheet["A1"].value == "名称"
    assert sheet["B2"].value == "12"
    assert sheet.freeze_panes == "A2"


def test_version_comparison_handles_v_prefix_and_patch():
    assert _version_tuple("v0.2.1") > _version_tuple("0.2.0")
    assert _version_tuple("1.0.0") > _version_tuple("0.9.99")
    assert _version_tuple("0.2.0") == _version_tuple("v0.2.0")


def test_github_release_check_selects_exe_asset():
    payload = {
        "tag_name": "v0.3.0",
        "name": "Lingxi OCR 0.3.0",
        "html_url": "https://github.com/acme/lingxi/releases/tag/v0.3.0",
        "assets": [{
            "name": "LingxiOCR-Setup-Windows-x64.exe",
            "browser_download_url": "https://github.com/acme/lingxi/releases/download/v0.3.0/LingxiOCR-Setup-Windows-x64.exe",
        }],
    }

    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return json.dumps(payload).encode("utf-8")

    with patch("urllib.request.urlopen", return_value=Response()):
        result = check_github_release("acme/lingxi", "0.2.0")
    assert result.is_update_available is True
    assert result.asset_name.endswith(".exe")


def test_plugin_toggle_updates_only_selected_flags():
    config = {"plugins": {"translation": True, "pdf_ocr": True}, "theme": "dark"}
    updated = save_plugin_flags(config, {"translation": False})
    assert updated["plugins"]["translation"] is False
    assert updated["plugins"]["pdf_ocr"] is True
    assert updated["theme"] == "dark"


def test_builtin_plugins_are_discoverable(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    plugins = discover_plugins({"plugins": {"translation": False}})
    ids = {plugin.plugin_id for plugin in plugins}
    assert {"translation", "proofread", "table_export", "formula", "batch_ocr", "pdf_ocr"}.issubset(ids)
    assert next(plugin for plugin in plugins if plugin.plugin_id == "translation").enabled is False


def test_batch_recognition_continues_after_corrupt_image(tmp_path, monkeypatch):
    from PIL import Image
    from lingxi.ocr_engine import OCRLine
    from lingxi.documents import recognize_image_batch

    valid = tmp_path / "valid.png"
    corrupt = tmp_path / "corrupt.png"
    Image.new("RGB", (24, 16), "white").save(valid)
    corrupt.write_bytes(b"not an image")

    class FakeEngine:
        def recognize(self, image):
            return [OCRLine("灵犀", [[1, 1], [10, 1], [10, 8], [1, 8]], .99)]

    monkeypatch.setattr("lingxi.documents.create_ocr_engine", lambda *_args: FakeEngine())
    progress = []
    results = recognize_image_batch([str(valid), str(corrupt)], {}, lambda *args: progress.append(args))
    assert results[0]["text"] == "灵犀"
    assert results[0]["error"] == ""
    assert results[1]["text"] == ""
    assert "cannot identify image file" in results[1]["error"].lower()
    assert len(progress) == 2


def test_pdf_native_text_path_does_not_initialize_ocr(tmp_path, monkeypatch):
    import fitz
    from lingxi.documents import recognize_pdf_document

    pdf_path = tmp_path / "native.pdf"
    doc = fitz.open()
    page = doc.new_page(width=300, height=200)
    page.insert_text((30, 50), "Lingxi OCR native PDF text")
    doc.save(pdf_path)
    doc.close()

    def unexpected_engine(*_args):
        raise AssertionError("OCR engine should not be created for native-text PDF")

    monkeypatch.setattr("lingxi.documents.create_ocr_engine", unexpected_engine)
    progress = []
    results = recognize_pdf_document(str(pdf_path), {}, progress=lambda *args: progress.append(args))
    assert len(results) == 1
    assert "Lingxi OCR native PDF text" in results[0]["text"]
    assert results[0]["image"] is not None
    assert results[0]["engine"] == "PDF 原生文本"
    assert progress == [(1, 1)]


def test_pdf_page_limit_is_enforced(tmp_path):
    import fitz
    import pytest
    from lingxi.documents import recognize_pdf_document

    pdf_path = tmp_path / "two-pages.pdf"
    doc = fitz.open()
    doc.new_page(); doc.new_page()
    doc.save(pdf_path)
    doc.close()
    with pytest.raises(RuntimeError, match="安全上限"):
        recognize_pdf_document(str(pdf_path), {}, max_pages=1)


def test_plugin_discovery_ignores_non_object_manifest(tmp_path, monkeypatch):
    from lingxi.plugins import discover_plugins, plugin_directory

    monkeypatch.setenv("APPDATA", str(tmp_path))
    bad_manifest = plugin_directory() / "broken" / "plugin.json"
    bad_manifest.parent.mkdir(parents=True)
    bad_manifest.write_text("[]", encoding="utf-8")
    assert any(item.plugin_id == "translation" for item in discover_plugins({}))


def test_proofread_refuses_silent_text_truncation():
    import pytest
    from lingxi.providers import OpenAICompatibleTextProvider

    provider = OpenAICompatibleTextProvider("https://example.test/v1", "", "model")
    with pytest.raises(RuntimeError, match="20,000"):
        provider.proofread("x" * 20001)


def test_pdf_renderer_caps_raster_pixel_count():
    import fitz
    from lingxi.documents import MAX_PDF_RENDER_PIXELS, _pdf_render_matrix

    document = fitz.open()
    page = document.new_page(width=20000, height=20000)
    matrix = _pdf_render_matrix(fitz, page, 300)
    width = page.rect.width * matrix.a
    height = page.rect.height * matrix.d
    assert width * height <= MAX_PDF_RENDER_PIXELS * 1.01
    document.close()


def test_pdf_scanned_page_uses_offline_engine(tmp_path, monkeypatch):
    import fitz
    from lingxi.documents import recognize_pdf_document
    from lingxi.ocr_engine import OCRLine

    pdf_path = tmp_path / "scan.pdf"
    doc = fitz.open()
    doc.new_page(width=300, height=200)
    doc.save(pdf_path)
    doc.close()

    class FakeEngine:
        def recognize(self, image):
            return [OCRLine("扫描件文字", [[10, 10], [90, 10], [90, 28], [10, 28]], .98)]

    monkeypatch.setattr("lingxi.documents.create_ocr_engine", lambda *_args: FakeEngine())
    results = recognize_pdf_document(str(pdf_path), {})
    assert results[0]["text"] == "扫描件文字"
    assert results[0]["engine"] == "PDF 离线 OCR"
    assert results[0]["image"] is not None


def test_remote_provider_rejects_plain_http_but_allows_loopback(monkeypatch):
    import pytest
    from lingxi.providers import _post_json

    with pytest.raises(RuntimeError, match="HTTPS"):
        _post_json("http://example.com/api", {})

    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return b'{"ok": true}'

    monkeypatch.setattr("urllib.request.urlopen", lambda *_args, **_kwargs: Response())
    assert _post_json("http://127.0.0.1:8080/api", {}) == {"ok": True}
