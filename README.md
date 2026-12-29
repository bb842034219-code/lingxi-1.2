# 灵犀 OCR（Lingxi OCR）

**v0.2.0 · Windows 10 / Windows 11 x64**

灵犀 OCR 是一款本地优先的 Windows 截图识别与文本处理工具。v0.2.0 在 0.1.x 工程上迭代，保留原有全局热键、自由框选截图、图片预处理、离线/在线识别、复制、翻译、表格、公式、搜索和本地历史，并增加批量图片、PDF、Excel、AI 校对、主题、插件管理与更新检查。

## v0.2.0 功能清单

### 截图与基本操作

- 全局热键 `Ctrl + Shift + A`；可在设置中修改。
- 多显示器虚拟桌面截图、鼠标自由框选、Esc 取消。
- 截图前自动隐藏主窗口，防止把灵犀 OCR 自己截进图片；截取后恢复窗口并自动开始 OCR。
- 识别完成后显示置顶悬浮操作栏：复制、翻译、打开主窗口。
- 打开 PNG / JPG / JPEG / BMP / WEBP / TIFF 图片；支持粘贴剪贴板图片。
- 图片预处理：灰度、黑白增强、降噪、锐化、对比度、旋转、自动倾斜校正。

### 多引擎离线 OCR

- **RapidOCR + ONNX Runtime**：默认内置离线引擎。构建工作流会预下载 RapidOCR 模型并随应用目录打包。
- **Tesseract OCR**：可选备用引擎。需要用户另外安装 Tesseract OCR Windows 程序及 `chi_sim` / `eng` 语言数据，并在设置里填写 `tesseract.exe` 路径。Python 包本身不包含 Tesseract 原生程序。
- 在主界面的引擎下拉框中切换离线引擎。
- 在线视觉 OCR 为可选补充，使用用户在设置里填写的 OpenAI Chat Completions 兼容视觉接口。

### 文本、表格与公式

- 识别结果可编辑、复制所选内容或全部内容、导出 TXT。
- 表格行列根据 OCR 文本框的位置进行估算，可在表格页编辑后导出 CSV 或 XLSX。
- Excel 文件支持表头样式、自动列宽和冻结首行；用户修改/翻译识别文本后，可以刷新表格，并在导出时按当前结果重新生成表格内容。
- 公式页支持在线视觉公式识别并输出 LaTeX；文本转 LaTeX 功能只是常见数学符号映射，不是专业数学公式 OCR。
- 翻译使用用户配置的 LibreTranslate 兼容服务。
- AI 校对使用设置中的 OpenAI 兼容 Chat Completions 文本接口；支持校对全文或所选片段（只替换选中范围）；单次最多处理 20,000 个字符，超长内容需手动分段。校对结果建议人工复核数字、专有名词和格式。
- 搜索选中文本或全文（默认 Google 搜索）。

### 批量与 PDF

- 批量选择多张本地图片，在后台逐张识别并汇总结果；识别过程可查看进度。一张图片损坏或格式不支持时会记录该文件错误并继续处理其他图片。
- 每批最多 250 张图片；单张图片文件限制 100 MB、解码像素上限 100 MP，用于控制内存占用。
- 选择 PDF 后逐页处理，最多 200 页；优先提取 PDF 内嵌文本，扫描件页面才渲染为图片执行 OCR。
- PDF 渲染默认 180 DPI，单页渲染像素上限约 35 MP；超大页面会自动降低渲染比例以避免内存峰值。

### 插件中心与更新

- 插件中心可启用/停用内置扩展：翻译、AI 校对、表格导出、公式工具、批量识别和 PDF 识别。
- 会扫描 `%APPDATA%\\LingxiOCR\\plugins\\<plugin-id>\\plugin.json` 并显示第三方插件清单。
- **安全边界：v0.2.0 不会自动执行第三方插件 Python 代码**；插件中心目前管理内置扩展并发现外部清单，第三方代码执行/沙箱接口留待后续版本。
- 配置 GitHub 仓库 `owner/repository` 后可手动检查最新版 Release。可下载 EXE 并由用户确认启动安装程序；设置了仓库时默认启动自动检查，可在设置里关闭。
- 更新仅检查 GitHub Release，不会静默安装；安装程序可能触发 Windows UAC 提示。更新下载会验证 HTTPS 重定向域名、文件大小和 Windows PE 文件头，但尚未实现代码签名证书校验。

### 主题与历史记录

- 现代浅色、深色和跟随系统主题。
- SQLite 本地识别历史，双击记录可恢复原图和文本。
- 用户设置、历史数据库和图片保存在 `%APPDATA%\\LingxiOCR\\`。

## 系统要求

- Windows 10 / Windows 11，64 位（x64）。
- 安装版带有应用运行依赖及 RapidOCR 模型；首次源码安装 / 构建需要联网下载依赖和模型。
- Tesseract 是可选引擎，必须单独安装原生 Tesseract 和对应语言数据。
- 在线 OCR、翻译、AI 校对和更新检查需要网络；离线 OCR 本身无需网络。

## 源码运行

1. 安装 Python 3.11 x64，并勾选 Add Python to PATH。
2. 双击 `install.bat`。
3. 安装成功后运行 `启动灵犀OCR.bat`。
4. 使用 `Ctrl + Shift + A` 截图；也可从主窗口导入图片、批量识别或识别 PDF。

手动运行：

```powershell
py -3.11 -m venv .venv
.venv\\Scripts\\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
rapidocr download_models
rapidocr check
python app.py
```

## Windows EXE 构建

### 本机 Windows 构建

1. 在 Windows 10/11 x64 上安装 Python 3.11 x64。
2. 安装 Inno Setup 6.5+ 或 Inno Setup 7。
3. 在项目目录运行：

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\\build_windows.ps1
```

构建输出：

- `installer\\LingxiOCR-Setup-Windows-x64.exe`：可安装程序。
- `installer\\LingxiOCR-Portable-Windows-x64.zip`：便携目录压缩包（由 GitHub Actions 生成）。

### GitHub Actions 云构建

仓库必须包含 `.github/workflows/build-windows.yml`。请在 GitHub 的 **Actions** 页选择 **Build Lingxi OCR Windows Installer**，点击 **Run workflow**。成功后在 run 页面底部的 **Artifacts** 区下载 `LingxiOCR-Windows-x64`；失败时查看 `LingxiOCR-build-diagnostics`。

工作流运行真正的 `windows-latest` Runner：安装 Python 依赖、下载并验证 RapidOCR 模型、运行核心测试、执行 PyInstaller、执行 Inno Setup，最后上传安装程序及便携包。推送 `v*` 标签会创建 GitHub Release。

> 不要运行名为 `blank.yml` 的空工作流来构建软件。正确工作流文件是 `.github/workflows/build-windows.yml`，Actions 页面显示名称是 `Build Lingxi OCR Windows Installer`。

## 在线服务配置

在“设置与在线服务”中填写：

- 在线 OCR / 公式 / AI 校对：兼容 OpenAI Chat Completions 的 API 地址、模型名称和 API Key。远程服务必须使用 HTTPS；只有 localhost / 127.0.0.1 本地服务允许 HTTP。
- 翻译：LibreTranslate 兼容服务地址、可选 API Key、源语言和目标语言；远程服务必须使用 HTTPS。
- 更新：GitHub `owner/repository`，仓库需有已发布的 Release，且 Release 资产中有 `.exe` 安装包。

**隐私原则：** RapidOCR / Tesseract 离线识别在本机执行。只有用户主动点击在线 OCR、在线公式识别、翻译或 AI 校对时，相应图片或文本才会发送到用户设置的服务商。检查更新只请求 GitHub Release 元数据；下载更新只在用户确认后执行。

## 现阶段功能边界

- OCR 识别准确率受图像清晰度、字体、手写内容和版式影响；复杂多栏排版仍需人工校对。
- 表格结构通过 OCR 框位置估算，不保证复杂合并单元格、跨页表格完全还原。
- PDF 内嵌文本提取通常比 OCR 更准确；扫描件 PDF 仍受图像质量影响。
- 真正的公式图像识别使用在线视觉模型；本地符号映射只是近似转换。
- Tesseract 是可选外部依赖；RapidOCR 是默认内置离线引擎。
- 当前表格结构根据 OCR 框的行列位置做启发式估算；复杂合并单元格、跨页表格和无明显网格的表格需要人工检查。
- v0.2.0 插件中心暂不执行第三方代码，避免不受信任代码在桌面进程内运行。

## 项目结构

```text
app.py
assets/                  应用图标
lingxi/
  capture.py              多屏幕截图和框选蒙层
  config.py               用户配置
  exporters.py            TXT / CSV / Excel 导出
  hotkey.py               Windows 全局热键
  main_window.py          PySide6 主界面、主题、浮动操作栏
  ocr_engine.py           RapidOCR / Tesseract 引擎适配
  plugins.py              内置插件与外部插件清单发现
  preprocess.py           OpenCV 图片预处理
  providers.py            在线 OCR、翻译、AI 校对
  storage.py              SQLite 历史
  updater.py              GitHub Release 检查
  workers.py              OCR、批量、PDF、在线服务线程
.github/workflows/        Windows 构建工作流
installer.iss             Inno Setup 配置
build_windows.ps1         本机 Windows 构建入口
build_installer.ps1       安装包构建与日志诊断
requirements.txt          运行依赖
requirements-build.txt    构建依赖
tests/                    自动化测试
```
