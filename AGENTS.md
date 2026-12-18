# AGENTS.md

本文件为 OpenAI Codex 等支持 `AGENTS.md` 约定的 AI Coding Agent 提供仓库级常驻指引。

## 1. 技能路由（按需加载）
- 接到游戏开发任务时，先阅读 `.agents/skills/router/SKILL.md`，根据项目指纹识别引擎与版本，再按任务仅加载最小集合的 `.agents/skills/<skill-name>/SKILL.md`（也可直接使用 `$router` / `$<skill-name>` 调用）。
- 仅在需要深度细节时按技能正文指引读取其 `references/` 子目录，避免一次性批量加载无关技能。

## 2. UI 美术与布局规则（强制门禁）
- 凡涉及游戏 UI 界面、HUD、弹窗及 UI 组件的布局规划或美术资源生成，**必须先读取并严格遵守 `.agents/rules/ui-art-generation.md`**。
- 新建 UI 布局与风格规范时，分别以 `.agents/templates/ui-layout.template.json`（遵循 `.agents/templates/ui-layout.schema.json`）与 `.agents/templates/ui-style-guide.template.md` 为起点，并将单次需求的产物隔离存放在根目录 `ui/<request-slug>/` 下。

## 3. UI 工具链常用命令
配套脚本位于 `.agents/scripts/ui_layout_tool.py`（完整参数说明见 `.agents/templates/README.md`）：
```bash
python .agents/scripts/ui_layout_tool.py validate ui/<request-slug>/layout.json --strict-warnings
python .agents/scripts/ui_layout_tool.py preview ui/<request-slug>/layout.json --out ui/<request-slug>/layout-preview.png
python .agents/scripts/ui_layout_tool.py pending ui/<request-slug>/layout.json
python .agents/scripts/ui_layout_tool.py matte <raw.jpg> --out ui/<request-slug>/<asset>.png --size <WxH>
python .agents/scripts/ui_layout_tool.py qa ui/<request-slug>/layout.json --contact-sheet ui/<request-slug>/qa-edge-check.png
python .agents/scripts/ui_layout_tool.py assemble ui/<request-slug>/layout.json --out ui/<request-slug>/assembled-preview.png
python .agents/scripts/ui_layout_tool.py atlas ui/<request-slug>/layout.json --out-png ui/<request-slug>/atlas.png --out-json ui/<request-slug>/cocos-atlas.json
```

## 4. 仓库约束
- 不得提交 `__pycache__/`、`*.pyc` 等缓存或临时产物。
- 不得将单次需求的 `ui/<request-slug>/` 生成产物混入 `.agents/` 目录。
