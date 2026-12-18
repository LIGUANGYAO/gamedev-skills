# UI 布局规范与模板目录 (`.agents/templates`)

本目录存放 UI 布局规范与起手模板，供 `.agents/rules/ui-art-generation.md` 与技能调用；配套脚本位于 `.agents/scripts/ui_layout_tool.py`。每次实际需求生成的布局、预览图、效果图与切图统一存放在根目录 `ui/<request-slug>/` 下。

## 文件说明

| 文件 | 用途 |
| :--- | :--- |
| `ui-layout.schema.json` | 机器可读的布局 JSON Schema 规范（定义必填字段、枚举与数据类型） |
| `ui-layout.template.json` | 通用布局起手模板（新需求复制到 `ui/<request-slug>/layout.json` 使用） |
| `ui-style-guide.template.md` | 通用美术风格总纲模板（新需求复制到 `ui/<request-slug>/ui-style-guide.md` 使用） |
| `../scripts/ui_layout_tool.py` | UI 布局校验、线框预览、待生图检查、质检、雪碧图切分、图集打包与拼装验收脚本 |

## 常用命令

```bash
# 1. 校验布局 JSON（坐标、widget、drawOrder、胶囊避让区、严格警告）
python .agents/scripts/ui_layout_tool.py validate ui/<request-slug>/layout.json --strict-warnings

# 2. 生成线框/灰盒布局预审图（不调 AI 生图）
python .agents/scripts/ui_layout_tool.py preview ui/<request-slug>/layout.json --out ui/<request-slug>/layout-preview.png

# 3. 检查哪些组件已存在可复用、哪些待生成
python .agents/scripts/ui_layout_tool.py pending ui/<request-slug>/layout.json

# 4. 校验磁盘资产真实尺寸与透明通道（防假透明）
python .agents/scripts/ui_layout_tool.py qa ui/<request-slug>/layout.json

# 5. 将组件切图与 Label 合成为最终拼装验收图
python .agents/scripts/ui_layout_tool.py assemble ui/<request-slug>/layout.json --out ui/<request-slug>/assembled-preview.png

# 6. 将多元素雪碧图自动去底切分为独立透明 PNG
python .agents/scripts/ui_layout_tool.py split ui/<request-slug>/sheet.png --out-dir ui/<request-slug> --names item-a,item-b

# 7. 将 UI 组件打包为 2 的幂次图集并导出 Cocos 清单
python .agents/scripts/ui_layout_tool.py atlas ui/<request-slug>/layout.json --out-png ui/<request-slug>/atlas.png --out-json ui/<request-slug>/cocos-atlas.json
```
