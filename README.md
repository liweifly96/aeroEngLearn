# 航空英语学习工具

一个基于 Python 标准库 Tkinter 的轻量桌面工具，用于记录和复习英文单词、短语及航空缩写。

## 启动

需要 Python 3.10 或更新版本，并确保该 Python 安装包含 Tkinter。无需安装第三方 Python 依赖。

macOS 上若使用 Homebrew Python 3.14：

```bash
brew install python-tk@3.14
/opt/homebrew/opt/python@3.14/bin/python3.14 main.py
```

其他已包含 Tkinter 的 Python 安装可运行：

```bash
python3 main.py
```

## 打包 macOS 应用

在 macOS 上运行项目中的打包脚本：

```bash
./build_macos.sh
```

脚本会在 `.venv-build` 中安装打包依赖，产物位于 `dist/`：

- `航空英语学习工具.app`：macOS 应用
- `航空英语学习工具-macOS-arm64.zip`：可复制到另一台 Apple Silicon Mac 的压缩包

脚本默认按当前 Mac 芯片架构构建。当前这台 Mac 是 Apple Silicon，因此生成的应用适用于 Apple Silicon Mac。Intel Mac 需要在 Intel Mac 上运行 `TARGET_ARCH=x86_64 ./build_macos.sh` 单独构建；通用版本要求使用支持 `universal2` 的 Python。应用需在 macOS 上构建。

把压缩包拷到另一台 Mac 后解压，将 `.app` 拖到“应用程序”即可运行，无需另外安装 Python 或 Tkinter。首次打开时，macOS 可能提示无法验证开发者；可按住 Control 点按应用并选择“打开”。

如果打包时存在 `data/records.json`，当前记录会作为首次启动的数据一并带入应用。应用首次运行时会将它复制到 `~/Library/Application Support/航空英语学习工具/records.json`，之后的记录保存在该位置。

## 功能

- **单词与短语**：保存英文、中文释义和补充笔记。释义优先使用本地航空词表；未命中时可通过 MyMemory 在线翻译匹配。在线查询只发送当前输入的英文词条。
- **航空缩写**：保存缩写、英文全称、中文释义、解释和专业知识笔记。内置航空知识库可按缩写或英文全称检索并填入参考内容。
- **逐条复习**：按单词 / 短语和航空缩写分开展示，标记为“完全了解”或“仍需学习”；双击词条可打开对应录入页编辑释义和笔记。
- **记录列表**：分别浏览未完全了解和完全了解的记录，并按单词 / 短语和航空缩写分开展示。
- **本地保存**：开发版数据保存在 `data/records.json`；打包版数据保存在 `~/Library/Application Support/航空英语学习工具/records.json`，不会自动上传。

## 项目结构

```text
.
├── main.py
├── aviation_english/
│   ├── app.py
│   ├── knowledge.py
│   ├── paths.py
│   ├── storage.py
│   └── translation.py
├── build_macos.sh
├── requirements-build.txt
└── data/
    ├── aviation_terms.json
    ├── records.json
    └── translations.json
```

缩写参考条目基于美国联邦航空管理局（FAA）公开的 Aeronautical Information Manual、Pilot/Controller Glossary 和缩写资料整理。不同国家、机型和运行人可能使用不同定义或程序，实际运行以适用的正式资料和训练为准。
