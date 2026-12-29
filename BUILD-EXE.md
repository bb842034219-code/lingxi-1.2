# Windows EXE 构建指南（v0.2.0）

## GitHub Actions

1. 把整个项目根目录内容推送到 GitHub 仓库，尤其要保留隐藏目录 `.github/workflows/`；覆盖旧版时删除旧的 `.github/workflows/blank.yml`，避免把空工作流的 Success 误认为已经构建成功。
2. 推送到 `main` / `master` 会自动运行构建；也可以在 GitHub 仓库进入 Actions 手动启动。
3. 在左侧选择 **Build Lingxi OCR Windows Installer**，不是 `blank.yml`。
4. 点击 **Run workflow** 并运行 `main` 分支。
5. 成功后在运行详情底部 Artifacts 下载 `LingxiOCR-Windows-x64`。该 ZIP 中应包含 `LingxiOCR-Setup-Windows-x64.exe` 安装程序及 `LingxiOCR-Portable-Windows-x64.zip` 便携包；若 Artifacts 显示为空，说明未运行此工作流或构建没有走到上传步骤。
6. ZIP 内包含 `LingxiOCR-Setup-Windows-x64.exe` 和便携版 ZIP。

失败时下载 `LingxiOCR-build-diagnostics`：PyInstaller 阶段查看 `installer/pyinstaller-build.log`，Inno Setup 阶段查看 `installer/innosetup-compile.log`。如果失败发生在依赖安装或 RapidOCR 模型检查阶段，请先检查 Actions 中失败步骤的完整日志。

## 本机 Windows 构建

要求 Windows 10/11 x64、Python 3.11 x64、Inno Setup 6.5+ 或 7。

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\build_windows.ps1
```

产物：`installer\LingxiOCR-Setup-Windows-x64.exe`。

## 版本发布

将 `lingxi/config.py`、`lingxi/__init__.py` 和 `installer.iss` 的版本保持一致，然后推送形如 `v0.2.0` 的标签。工作流会生成 GitHub Release 并上传 EXE 与便携包。应用设置中更新仓库填写 `owner/repository`，即可使用“检查更新”。

## 注意

- Linux 环境不能直接生成 Windows PE EXE；EXE 必须由 Windows Runner 或 Windows 本机完成。
- Tesseract 原生程序和语言包是可选外部组件，不包含在灵犀安装程序中。
- RapidOCR 默认模型通过 `rapidocr download_models` 预下载，PyInstaller 收集 `rapidocr` 包数据后随程序目录发布。
