# nekopara-scn-tw2s

基于 [FreeMote](https://github.com/UlyssesWu/FreeMote) 与 [OpenCC](https://github.com/BYVoid/OpenCC) 的视觉小说 `.ks.scn`（PSB 格式）脚本繁体中文转简体中文批处理工具。

## 适用范围与已知限制

- **已测试游戏**：
  - *NEKOPARA Vol. 0*
  - *NEKOPARA Vol. 1*
  - （同系列采用相同脚本结构的作品理论通用，使用前建议备份原文件）
- **JSON 结构依赖说明**：
  - FreeMote 反编译生成的 `.ks.json` 中，本工具默认每条对话的 `texts` 项包含 `[jp, en, tw]` 三个语言槽位（即读取并原地替换 `entry[2]` 下的 `lang_blocks[2]`）。
  - **不同引擎版本或其他厂商的 PSB 游戏，其 JSON 文本层级与语言索引顺序可能完全不同**（例如单语言结构或语言顺序不一致）。若用于其他游戏，需先用 `PsbDecompile` 解包观察 `.ks.json` 结构，再调整 `scn_tw2s.py` 中 `process_single_scn()` 的解析逻辑。

## 目录结构

```text
.
├── freemote/          # [需自行放入] PsbDecompile.exe、PsBuild.exe 及配套 DLL
├── in/                # [需自行放入] 待转换的原始 .ks.scn 文件
├── out/               # 运行后自动生成
│   ├── 1_decompiled/  # 反编译出的原始 .ks.json 与 .resx.json
│   ├── 2_txt_twcn/    # 提取的原始繁体中文纯文本（逐行对照）
│   ├── 3_txt_zhcn/    # 转换后的简体中文纯文本（逐行对照）
│   ├── 4_json_zhcn/   # 替换文本后的 .ks.json
│   └── 5_scn_zhcn/    # 重新编译生成的简中 .ks.scn 成品
├── scn_tw2s.py        # 主转换脚本
├── pyproject.toml
└── uv.lock
```

## 环境准备

1. **安装 Python 依赖**（推荐使用 [uv](https://github.com/astral-sh/uv)）：
   ```bash
   uv sync
   ```
2. **配置 FreeMote 工具**：
   从 [FreeMote Releases](https://github.com/UlyssesWu/FreeMote/releases) 下载发行版，将 `PsbDecompile.exe`、`PsBuild.exe` 以及同目录下的所有 `.dll` 依赖文件放入项目根目录的 `freemote/` 文件夹中（或加入系统 `PATH`）。

## 使用方法

1. 使用 GARbro 等工具从游戏 `data.xp3`（或对应脚本封包）中提取出 `.ks.scn` 文件，放入 `in/` 目录。
2. 执行转换脚本：
   ```bash
   uv run scn_tw2s.py
   ```
3. （可选）对比 `out/2_txt_twcn/` 与 `out/3_txt_zhcn/` 检查专有名词或上下文转换效果。
4. 将 `out/5_scn_zhcn/` 下生成的 `.ks.scn` 文件重新封包为 `patch.xp3`（或替换回原封包）即可在游戏内以繁体中文语言选项加载简体中文文本。

## 致谢

- [FreeMote](https://github.com/UlyssesWu/FreeMote) — PSB/MDF 反编译与重编译支持
- [OpenCC](https://github.com/BYVoid/OpenCC) — 繁简转换引擎（使用 `tw2s` 规则）