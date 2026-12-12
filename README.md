# 多格式数据抽取与语料库管理

武汉大学开源软件与技术课程 2026 · 第 1 题 · 殷泽峰 2026282110160

[项目与运行说明](殷泽峰2026282110160/) · [独立报告 PDF](殷泽峰2026282110160/docs/完整实验报告.pdf) · [报告 Markdown](殷泽峰2026282110160/docs/完整实验报告.md) · [演示样例](殷泽峰2026282110160/examples/)

本地抽取 TXT、Markdown、CSV、JSON、HTML、DOCX 和文本型 PDF。系统用 FastAPI、SQLite 和原生 JavaScript 提供语料库管理、文档编辑、正文检索与原件下载，运行时不调用大模型。

## 启动

在仓库根目录执行以下命令。若已在含有 `app.py` 的项目目录，跳过第一行。

```bash
cd 殷泽峰2026282110160
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

本机打开 <http://127.0.0.1:8000>，Codespaces 从端口面板打开 8000。创建语料库，分别导入 02 号和 06 号样例，再搜索“蓝鲸计划”，即可看到两种格式的正文同时命中。

## 验证

Windows 和 Ubuntu 各通过 18 项自动测试。随附七份样例均通过导入与原件核对。[Linux 测试及容器运行记录](https://github.com/star981/jwxc/actions/runs/48921655959) · [测试范围与证据](殷泽峰2026282110160/docs/交付检查.md)

本项目使用 MIT 许可证。第三方依赖保留各自许可证。
