# gamedev-skills

面向 AI Coding Agent 的游戏开发技能库、UI 美术生成规范与配套工具集。

## 目录结构

- `AGENTS.md`：OpenAI Codex 等支持 `AGENTS.md` 约定的 AI Coding Agent 自动读取入口（引导技能路由与 UI 美术规则）
- `.agents/skills/`：80 个游戏开发 Skills（含主路由 `router`、多引擎技能、跨引擎学科、游戏类型与发行流程）
- `.agents/rules/`：UI 美术生成与布局预审规则（[`ui-art-generation.md`](.agents/rules/ui-art-generation.md)）
- `.agents/templates/`：UI 布局 JSON Schema、通用布局起手模板与美术风格总纲模板（详见 [`.agents/templates/README.md`](.agents/templates/README.md)）
- `.agents/scripts/`：UI 布局校验、线框预览、资产质检、雪碧图切分、图集打包与拼装验收脚本（[`ui_layout_tool.py`](.agents/scripts/ui_layout_tool.py)）

## 技能分类一览（共 80 个）

### 入口与调度（1）
- `router`

### Godot 4.7（16）
- `godot-2d-movement`、`godot-3d-essentials`、`godot-animation`、`godot-audio`、`godot-csharp`、`godot-export`、`godot-gdscript`、`godot-gdscript-headless-testing`、`godot-multiplayer`、`godot-nodes-scenes`、`godot-physics`、`godot-resources`、`godot-shaders`、`godot-signals-groups`、`godot-tilemap`、`godot-ui-control`

### Unity 6.3 LTS（9）
- `unity-animation`、`unity-build-pipeline`、`unity-build-size`、`unity-csharp-scripting`、`unity-input-system`、`unity-navmesh`、`unity-physics`、`unity-scriptableobjects`、`unity-tilemap-2d`

### Unreal Engine 5 / UE 5.8（6）
- `unreal-behavior-trees`、`unreal-blueprints`、`unreal-cpp-gameplay`、`unreal-enhanced-input`、`unreal-niagara`、`unreal-packaging`

### Roblox（8）
- `roblox-characters`、`roblox-datastores`、`roblox-luau`、`roblox-networking`、`roblox-physics`、`roblox-simulator-economy`、`roblox-studio-workflow`、`roblox-ui`

### Web 引擎（6）
- `phaser-core`、`phaser-arcade-physics`、`pixijs-rendering`、`threejs-scene-setup`、`threejs-gltf-loading`、`threejs-materials-lighting`

### 其他引擎（5）
- `bevy-ecs`（Bevy / Rust）、`defold-core`（Defold / Lua）、`ebitengine-game`（Ebitengine / Go）、`love2d-core`（LÖVE / Lua）、`pygame-core`（pygame-ce / Python）

### 跨引擎专题与学科（15）
- `ai-behavior-trees-utility-ai`、`audio-design`、`camera-systems`、`create-game-assets`、`dialogue-systems`、`game-ai`、`game-feel`、`game-ui-ux`、`input-systems`、`level-design`、`performance-optimization`、`physics-tuning`、`procedural-gen`、`save-systems`、`shader-programming`

### 游戏类型（9）
- `card-game`、`fps-shooter`、`platformer`、`puzzle`、`roguelike`、`rpg`、`survival-crafting`、`tower-defense`、`visual-novel`

### 研发流程与发行（5）
- `game-docs`、`game-jam`、`itch-publish`、`prototype-fast`、`steam-publish`

## 使用方式

### 1. 通过主路由自动加载技能

Agent 可从 [`.agents/skills/router/SKILL.md`](.agents/skills/router/SKILL.md) 入口开始，根据项目特征（如 `project.godot`、`*.uproject`、`ProjectSettings/ProjectVersion.txt`、`go.mod`、`package.json` 等）自动识别引擎与版本，并按任务需求组合加载最小集合的技能。

### 2. UI 布局校验与美术工具链

配合 [`.agents/rules/ui-art-generation.md`](.agents/rules/ui-art-generation.md)，可使用 `.agents/scripts/ui_layout_tool.py` 执行布局校验、线框预览、资产质检、雪碧图切分与图集打包等操作：

```bash
# 校验布局 JSON
python .agents/scripts/ui_layout_tool.py validate ui/<request-slug>/layout.json --strict-warnings

# 生成线框/灰盒布局预审图
python .agents/scripts/ui_layout_tool.py preview ui/<request-slug>/layout.json --out ui/<request-slug>/layout-preview.png

# 校验磁盘资产真实尺寸与透明通道
python .agents/scripts/ui_layout_tool.py qa ui/<request-slug>/layout.json
```

更多命令与模板说明请参阅 [`.agents/templates/README.md`](.agents/templates/README.md)。

### 3. 多 Agent 兼容说明（Gemini / Antigravity & OpenAI Codex）

本仓库同时兼容 **Gemini / Antigravity** 与 **OpenAI Codex**：
- **Gemini / Antigravity**：自动发现 `.agents/skills/` 与 `.agents/rules/`。
- **OpenAI Codex**：原生支持 `.agents/skills/`（支持 `$router` 等调用），并通过根目录 [`AGENTS.md`](AGENTS.md) 自动加载项目路由与 UI 规范；如需在其他本地项目全局复用，可将 `.agents/skills/` 复制或软链接到 `~/.agents/skills/`（或 `~/.codex/skills/`）。
