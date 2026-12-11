# 多格式数据抽取与语料库管理

作者：殷泽峰，学号：2026282110160。武汉大学开源软件与技术课程 2026。

题目 1：不调用后台大模型，实现多格式文件抽取与语料库管理。支持 TXT、Markdown、CSV、JSON、HTML、DOCX 和文本型 PDF；语料库与文档均支持增删改查，提供正文检索、原文件下载和同库去重。

**独立完整报告：[docs/完整实验报告.md](docs/完整实验报告.md)**。同目录 PDF 可独立阅读，图片均已嵌入。

## Linux 启动

要求 Python 3.12，以下命令在项目目录执行。若从 `star981/jwxc` 克隆，先进入 `殷泽峰2026282110160` 子目录：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

访问 http://127.0.0.1:8000 。Windows 使用 `.venv\Scripts\Activate.ps1` 激活虚拟环境。数据存放于 `data/corpus.db`；停止服务后备份此文件即可。无需 API Key、外部数据库或前端构建。

```bash
python -m unittest discover -s tests -v
```

Docker 备选方式（本环境尚未实测）：

```bash
docker build -t ossta-corpus .
docker run --rm -p 127.0.0.1:8000:8000 -v ossta-data:/app/data ossta-corpus
```

## 交付状态

2026-12-11 在 Windows / Python 3.12.14 上完成 18 项自动测试，并在真实网页验证创建、上传、编辑保存、中文检索与无匹配提示。证据见 `docs/evidence/`，实测截图见 `docs/images/`。测试样本为构造数据，不能代表任意文档的抽取准确率。

GitHub 仓库：https://github.com/star981/jwxc ，项目位于 `殷泽峰2026282110160/` 子目录。

用户提供的 Codespaces 截图已显示 Ubuntu 24.04.5 LTS / Python 3.14.2 上旧版 17 项测试通过、服务启动并返回首页 200。截图随后暴露了 HTTPS 来源校验问题，本次已修复并通过本地 18 项测试。

**待完成：最新修复版的 Codespaces 网页操作复验；在 Gitee/GitCode 等国内平台建立仓库并推送。GitHub 不属于课件要求的国内托管平台。**

## 文件

- `app.py`：格式抽取、SQLite 数据层、FastAPI 接口和启动入口。
- `static/`：HTML、CSS、JavaScript 前端。
- `tests/test_app.py`：抽取与 HTTP 集成测试。
- `docs/完整实验报告.md`、`docs/完整实验报告.pdf`：全局报告。
- `docs/evidence/`：自动测试输出及网页检查记录。
- `scripts/build_report.py`：生成报告图与 PDF；需要 `requirements-docs.txt`。
- `LICENSE`：本项目 MIT 许可证；`THIRD_PARTY_NOTICES.md`：依赖许可说明。

## 国内 Git 提交

在国内平台创建空仓库，例如项目名使用 `殷泽峰2026282110160`，然后在本目录执行（替换为真实地址）：

```bash
git remote add origin <国内平台提供的真实仓库URL>
git push -u origin main
```

提交前检查网页是否可访问完整报告和图片，在 Linux 按报告步骤复现，再提交实际仓库地址。不要把 `data/`、虚拟环境或真实私人语料上传到仓库。
