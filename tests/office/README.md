# Office 离线检查

从仓库根目录运行，先在独立 Python 3.10+ 环境安装 huashu-data-pro/requirements.txt 和 Markdown。使用现有 Bun、Git Bash 或等效 Bash、rsync、sed、Perl 进行转换测试。Windows 需确保 Git Bash 的 bash 和 cygpath 在 PATH 中优先可用。

~~~bash
python -B -m unittest discover -s tests/office -v
bash tests/office/preview.sh
bun test --timeout 90000 ./ljg-push/Tools/Push.test.ts ./ljg-push/Tools/MdizeEmbeddedOrg.test.ts
bun test ./ljg-paper/scripts/validate_note.test.ts
python -B neat-freak/evals/validate.py
~~~

测试使用临时文档、内存 SDK 与 Git 命令替身，不向模型、图床或发布端发送请求。预览测试只在临时夹具中留下日志和空目录。scenarios.json 给出文本任务的输入与预期，自动化只检查关键规则和时间分配，模型行为需要另行在宿主中验证。PDF 测试检查解析、目录、来源路径和 HTML 导出，不需要原生 Pango。安装渲染环境后仍需用本地样本检查 PDF 字体、图文与分页。

ljg-card 的审计、截图和反例另按子技能的维护自检运行。将 LJG_CARD_FIXTURE_DIR 设为新的空测试目录，避免与旧夹具混用。
