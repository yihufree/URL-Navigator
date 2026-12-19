# URLNav（URL Navigator 飞歌网址导航）

[![Version](https://img.shields.io/badge/version-V0.7.0-blue.svg)](CHANGELOG.md)
[![License](https://img.shields.io/badge/license-Custom-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.8%2B-blue.svg)](https://python.org)
[![PyQt5](https://img.shields.io/badge/PyQt5-5.15%2B-green.svg)](https://pypi.org/project/PyQt5/)

URLNav 是一款以 Windows 为主要目标平台的桌面书签管理工具（PyQt5 构建）。项目重点是：组织效率、导入/导出兼容性，以及实用的安全检查与回归验证。

[English](README.md) | [User Guide](docs/user_guide.md) | [用户指南](docs/用户指南.md)

当前版本：**V0.7.0**，更新内容见 [CHANGELOG.md](CHANGELOG.md)。仓库地址：<https://github.com/yihufree/URL-Navigator>。

## 主要功能

- 文件夹层级管理书签，文件夹树支持键盘上下键导航并联动右侧卡片
- 全局搜索
- 导入/导出：书签 HTML（Netscape 格式）与 JSON（兼容常见浏览器导出）
- 网站图标获取与缓存（联网获取默认关闭，可在设置中开启；联网时仅访问公网地址，并限制重定向次数与响应大小）
- “开魔盒”在选定目录范围内随机浏览书签
- 历史记录
- 编辑锁定模式（防误改）与可选密码保护（登录密码 + 密保问题）
- 卡片多选、剪切/复制/粘贴、拖放、排序与撤销
- 自动备份
- 多语言界面（7 种语言：中文、English、日本語、한국어、Deutsch、Français、Español，见 `languages/`）

## 截图

![Main Interface](docs/images/screenshot.png)

## 安装与运行

### 环境要求

- Python 3.8+
- Windows（macOS/Linux 未做系统性测试）

### 源码运行

```bash
git clone https://github.com/yihufree/URL-Navigator.git
cd URL-Navigator
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

### 可选依赖（增强能力）

以下依赖已经在 `requirements.txt` 中列出（可按需安装/启用）：

- `lxml` 与 `lxml_html_clean`：更安全/更稳的 HTML 解析与清理路径

## 测试（回归脚本）

项目使用脚本形式的回归测试（不依赖 pytest），请在仓库根目录运行：

```bash
python tests/test_import_html_regression.py
python tests/test_final_multilanguage.py
python tests/fix_verification.py
python tests/test_layout_optimization.py
python tests/test_password_integration.py
```

在无显示环境下可设置 `QT_QPA_PLATFORM=offscreen`。`tests/` 下另有部分手动/界面检查脚本，运行前请先查看内容。

## 打包（单 EXE）

先安装 PyInstaller，再使用同一个 Python 解释器运行打包脚本：

```bash
pip install pyinstaller
python build.py
```

输出位于 `dist/`（例如 `dist/URLNav_YYYYMMDD.exe`）。

## 安全

请私下报告安全问题，见 [SECURITY.md](SECURITY.md)。

## 参与贡献

见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 许可证

本项目为自定义、非商业许可，见 [LICENSE](LICENSE)。
