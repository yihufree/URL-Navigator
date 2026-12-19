# Contributing

Thanks for considering contributing to URLNav.

## Before you start

- This project uses a custom, non-commercial license. By contributing, you agree that your contribution can be distributed under the same license. See [LICENSE](LICENSE).
- Keep changes small and focused. Avoid mixing UI-only changes with business logic changes in one pull request.

## Development setup (Windows)

Requires Python 3.8+. Clone the repository and install dependencies:

```bash
git clone https://github.com/yihufree/URL-Navigator.git
cd URL-Navigator
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## Run regression scripts

Run from the repository root (set `QT_QPA_PLATFORM=offscreen` in headless environments):

```bash
python tests/test_import_html_regression.py
python tests/test_final_multilanguage.py
python tests/fix_verification.py
python tests/test_layout_optimization.py
python tests/test_password_integration.py
```

Some other scripts under `tests/` are manual/UI checks; inspect them before running.

## Pull request guidelines

- Describe what you changed and why.
- Include steps to verify the change.
- If you touch import/export, include a regression update when appropriate.
- Update `CHANGELOG.md` when user-visible behavior changes.
- Do not add secrets, keys, or private URLs to the repository.

## Reporting bugs

Please include:

- Exact steps to reproduce
- Expected vs actual behavior
- Screenshots (if UI-related)
- Logs (redact sensitive data)
- OS / Python version

---

# 贡献指南（中文）

感谢你愿意为 URLNav 贡献代码或改进建议。

## 开始之前

- 本项目为自定义、非商业许可。提交贡献即表示你同意你的贡献可以在相同许可下分发，详见 [LICENSE](LICENSE)。
- 每个 PR 尽量保持“小而清晰”，避免在一个 PR 中混合“纯界面美化”和“业务逻辑变更”。

## 开发环境（Windows）

需要 Python 3.8+。克隆仓库并安装依赖：

```bash
git clone https://github.com/yihufree/URL-Navigator.git
cd URL-Navigator
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## 回归脚本

请在仓库根目录运行（无显示环境可设置 `QT_QPA_PLATFORM=offscreen`）：

```bash
python tests/test_import_html_regression.py
python tests/test_final_multilanguage.py
python tests/fix_verification.py
python tests/test_layout_optimization.py
python tests/test_password_integration.py
```

`tests/` 下另有部分手动/界面检查脚本，运行前请先查看内容。

## 提交 PR 的建议

- 说明修改内容与原因
- 说明验证方式（如何确认不影响功能）
- 若涉及导入/导出，建议同步补充或更新回归用例
- 若用户可见行为发生变化，请同步更新 `CHANGELOG.md`
- 不要提交任何密钥、账号、私密网址或敏感日志

