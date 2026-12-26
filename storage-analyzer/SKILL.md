---
name: storage-analyzer
description: "macOS 与 Windows 只读存储分析，定位指定范围的大文件和磁盘占用并生成静态报告。仅在另行授权时隔离指定单个文件。扫描不触发清理或自动删除。"
---

# 存储空间分析

默认只读分析 macOS 或 Windows，生成静态 HTML。仅在获准范围扫描，先核实脚本默认覆盖的目录是否在范围内。未经授权不要运行全量扫描，不要外传私人路径。使用独立、私有且空的输出目录保存数据。以下命令从技能根目录运行，替换输出路径，Windows 可用 py -3 并确保重定向输出为 UTF-8。仅写入本次报告与清单。

### Step 1 扫描（只读）

```bash
python3 scripts/scan.py > OUTPUT/storage_scan.json
```

`scan.py` 自动识别系统（`sys.platform`）：
- **macOS**：扫 home、library、caches、containers、group_containers、app_support、applications、downloads、dev_caches，用 `du` 算大小。
- **Windows**：扫 user_profile、appdata_local、appdata_roaming、temp、downloads、program_files(_x86)、dev_caches，用 `os.scandir` 算大小；`system.disks` 含所有盘符。

输出 JSON：`system`（系统/磁盘信息，含 `disk_name` 主盘名 + `disks` 全部盘）+ `groups`（各组子目录大小，已降序、过滤 50MB 以下）。扫描较慢，耐心等。读不到的目录标 `denied`，需在报告里列出并提示遗漏体量。

### Step 2 分析与分级

先看 `system.os` 判断系统，读对应的数据布局参考：macOS 读 [references/macos.md](references/macos.md)，Windows 读 [references/windows.md](references/windows.md)（讲该系统东西存哪、怎么辨认、归哪一级）。然后读 `OUTPUT/storage_scan.json` 做这几件事：

1. **挑 Top 5** 占用大户，判定类型（系统资产/应用本体/应用数据/应用缓存/开发缓存/用户文件/媒体内容/下载内容/虚拟机镜像/回收站/其他）。
2. **识别"神秘大目录"**：UUID 命名的 Container、不明的隐藏目录，要追查它属于哪个 App、装的是什么（例如某 97GB 的 UUID Container 实为 Bilibili 离线视频缓存）。必要时 `ls`/`du` 深入一层看清楚，但仍只读。
3. **三级分类 = 清理决策清单，不是全盘点。** 只把"存在'要不要动它'这个决策"的项放进三灯；日常在用的正常应用、操作系统本身、海量零碎小文件没有清理决策，不进三灯，它们落在磁盘条的蓝色"系统及其他"里。判定标准：
   - 🟢 可再生缓存候选。标明估算大小、需先关闭的进程、核查方法。建议优先使用应用自己的清理入口，禁止给出批量永久删除命令。
   - 🟡 需人工判断。文档、项目、离线视频或聊天数据，列出路径、用途、风险和可选措施。
   - 🔴 受保护项。核心数据、应用和系统文件，解释保留理由和官方卸载途径。不得把应用目录、整个用户目录或磁盘根列入可操作范围。

### Step 3 生成只读报告

按 scripts/build_report.py 顶部结构生成 UTF-8 分析 JSON。命令字段仅写检查建议。默认不提供文件操作，无需启动服务。不要覆盖既有文件。

~~~bash
python3 scripts/build_report.py OUTPUT/analysis.json OUTPUT/report.html
~~~

注意 `summary.overview` 要写成一句话洞察（直接说最大占用是什么、能释放多少），不要重复总/已用/可用数字——那些已在卡片大数字里显示。overview 渲染在"执行建议"小节开头作引子（普通文字），紧接着是 `summary.priority` 优先级清单。

磁盘进度条把"已用"拆成分段：绿(缓存候选)+橙(需手动)+红(已识别的不建议动项)+蓝(系统及其他，自动取 已用−绿−橙−红 的余量)，余下为可用(灰底)。`summary.tier_stats` 的 green / yellow / red 三个值都要以可解析的 GB 数字开头（如 "约 27.8 GB"），脚本从中取数算分段；蓝色段和"系统及其他"pill 由模板自动算余量。

pills 只渲染解析出的纯数字（如"约 5.5 GB"），不显示数据里的附注，所以 tier_stats 三个值写干净的数字即可，别加"仅已识别项/系统未计"这类道歉式说明——系统文件本来就归在蓝色段，红色只放你能量化的 🔴 项（重复应用、可卸载大应用等），量不准的系统文件/快照自然落到蓝色。

### Step 4 对话里给摘要

报告生成后，在对话里用一段话给结论先行的摘要：总可释放估算、最该先清的 2-3 项、风险最高的一项。细节让用户看网页。

## 单独授权的可恢复隔离

常规分析到摘要结束。只有用户明确要求隔离已核实的普通缓存文件时，才将其绝对路径写入 green 项的 trash_paths。再用 scripts/server.py 的 --file 参数逐一指定同一批文件预览。旧 server.py 不再启动 HTTP 服务，单独给分析文件仍生成静态页。

~~~bash
python3 scripts/server.py OUTPUT/analysis.json --file "/absolute/path/to/cache-file"
~~~

复核文件清单、关闭相关程序并确认操作范围后，才可加 --quarantine。仅限用户目录下 Library/Caches、AppData/Local/Temp、.cache 的普通文件。整批先核验，无效路径、重复、受保护项、目录、链接、硬链接和重解析点均拒绝。执行时逐项复核，发生错误保留已处理结果并报告未执行项。文件移动到用户目录中的独立 storage-review- 隔离目录，清单记录恢复路径。恢复前核对原址是否已被占用，禁止覆盖。隔离本身不会释放磁盘空间，脚本不提供永久删除。

## 运行条件

Python 3.9+ 标准库。macOS 需 du 和 diskutil。Windows 扫描时权限和系统重解析点会影响统计，应列出未覆盖区域。未经实机验证的操作明确标为未验证。

## 长期优化建议素材（写进报告 summary.long_term）

- 定期清理：`brew cleanup`、Xcode DerivedData、浏览器缓存
- 可视化工具：DaisyDisk、GrandPerspective、OmniDiskSweeper
- 大文件归档到外置盘 / iCloud / NAS；macOS「系统设置 > 通用 > 储存空间」的优化选项
