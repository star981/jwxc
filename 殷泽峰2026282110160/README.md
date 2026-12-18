# 多格式数据抽取与语料库管理

武汉大学开源软件与技术课程 2026 · 第 1 题 · 殷泽峰 2026282110160

[完整实验报告 PDF](docs/完整实验报告.pdf) · [报告源文档与配图](docs/完整实验报告.md) · [七份导入样例](examples/) · [测试记录](docs/交付检查.md)

系统支持 TXT、Markdown、CSV、JSON、HTML、DOCX 和带文本层的 PDF。语料库与文档均可增删改查，并支持正文检索、同库去重、编辑和下载原件。解析在本地完成，无需大模型、API 密钥、外部数据库或前端构建工具。

## 三级查重演示

安装下方依赖后运行 `python demo.py`，选择“三级查重演示”。左右两栏对照改名副本、HTML 版本和借期修订版。可逐步操作或自动播放。演示库随服务退出清除，持久化管理请运行 `python app.py`。

## 运行项目

从 [Gitee 课程仓库](https://gitee.com/jiuweixingchen/jwxc) 或 [GitHub 开发仓库](https://github.com/star981/jwxc) 获取项目，也可直接解压提交包。进入含 `app.py` 的 `殷泽峰2026282110160` 目录后，执行下列命令。

推荐在 Linux 或 Codespaces 使用 Python 3.12。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Windows PowerShell 也可以直接运行虚拟环境内的解释器。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

本地打开 <http://127.0.0.1:8000>。在 Codespaces 中，从“端口”面板打开 8000 的转发页面。更新代码后请按 Ctrl+C 停止旧服务，再重新启动。部署到容器的命令见报告第 8 节。

## 课堂演示

1. 创建“图书馆资料”语料库，修改一次描述。点击“导入文件”，逐一选择 `examples/` 下的七份资料。时间有限时，可以只导入 02 号 Markdown 和 06 号 DOCX。
2. 搜索“蓝鲸计划”，应仅出现《共读活动》和《读书会纪要》。关键词来自两篇正文。
3. 打开纪要，在末尾添加“已核对页码。”，点击“保存修改”。搜索“已核对页码”，应仅命中修改后的纪要。点击“下载原文件”，打开 Word 查看原件末尾。
4. 再次导入原纪要，观察重复提示。清空搜索并查看文档数。仅在演示库中演示删除文档和删除语料库。

示例均为虚构资料。单个文件上限为 5 MiB，扫描件不支持 OCR。数据默认保存在 `data/corpus.db`，可在停止服务后备份。仅供本地演示，勿将含有私人数据的服务公开。

## 自动验证

在激活的虚拟环境和项目目录中执行。两个命令都会创建临时数据库，不会清空现有语料，也不会向网页自动添加演示文件。

```bash
python -m unittest discover -s tests -v
python tests/check_examples.py
```

第一条命令运行 19 项抽取及 HTTP 测试。第二条使用七个实际文件核对正文、原件、检索、修订、错误处理和级联删除。[Ubuntu 与容器验证记录](https://github.com/star981/jwxc/actions/runs/48921655959) 对应验证分支提交 `3eef8b9`。

## 文件与许可

- `app.py` 与 `static/` 提供 FastAPI、SQLite 和浏览器界面。
- `tests/` 与 `examples/` 提供自动测试和可手动导入的样例。
- `docs/` 包含独立报告、四张配图及实测记录。重建 PDF 需要 `requirements-docs.txt` 和 `scripts/build_report.py`，运行应用无需安装报告依赖。
- [MIT 许可证](LICENSE) 覆盖本项目原创内容。[第三方许可说明](THIRD_PARTY_NOTICES.md) 列明依赖许可。
