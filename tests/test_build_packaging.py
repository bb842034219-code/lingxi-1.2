from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_inno_script_uses_portable_language_resource_and_modern_x64_matcher():
    script = (ROOT / "installer.iss").read_text(encoding="utf-8-sig")
    assert 'build_support\\ChineseSimplified.isl' in script
    assert 'ArchitecturesAllowed=x64compatible' in script
    assert 'ArchitecturesInstallIn64BitMode=x64compatible' in script


def test_packaging_script_checks_app_output_and_preserves_compiler_log():
    script = (ROOT / "build_installer.ps1").read_text(encoding="utf-8-sig")
    assert 'dist\\LingxiOCR\\LingxiOCR.exe' in script
    assert 'innosetup-compile.log' in script
    assert 'Get-Content' in script
    assert 'Invoke-WebRequest' in script
    assert 'installer.english-fallback.iss' in script


def test_actions_uploads_compiler_log_even_when_build_fails():
    workflow = (ROOT / ".github" / "workflows" / "build-windows.yml").read_text(encoding="utf-8-sig")
    assert '.\\build_installer.ps1' in workflow
    assert 'if: always()' in workflow
    assert 'installer/innosetup-compile.log' in workflow
    assert 'installer/pyinstaller-build.log' in workflow


def test_app_version_matches_installer_version():
    config = (ROOT / "lingxi" / "config.py").read_text(encoding="utf-8-sig")
    package = (ROOT / "lingxi" / "__init__.py").read_text(encoding="utf-8-sig")
    installer = (ROOT / "installer.iss").read_text(encoding="utf-8-sig")
    assert 'APP_VERSION = "0.2.0"' in config
    assert '__version__ = "0.2.0"' in package
    assert '#define MyAppVersion "0.2.0"' in installer


def test_workflow_uses_node24_actions():
    workflow = (ROOT / ".github" / "workflows" / "build-windows.yml").read_text(encoding="utf-8-sig")
    assert "actions/checkout@v7" in workflow
    assert "actions/setup-python@v7" in workflow
    assert "actions/upload-artifact@v7" in workflow
    assert "Build Lingxi OCR Windows Installer" in workflow
    assert "      - main" in workflow
    assert "installer/LingxiOCR-Setup-Windows-x64.exe" in workflow


def test_v020_features_are_wired_into_main_window():
    ui = (ROOT / "lingxi" / "main_window.py").read_text(encoding="utf-8")
    for token in ("batch_images", "open_pdf", "proofread_result", "open_plugin_center",
                  "check_for_updates", "FloatingToolbar", "APP_QSS_DARK", "export_table_excel",
                  "colorSchemeChanged", "auto_update_check", "刷新表格", "_proofread_selection"):
        assert token in ui
