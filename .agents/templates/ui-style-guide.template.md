# 项目 UI 美术风格总纲（Template）

> 复制本模板至项目目录 `ui/<request-slug>/ui-style-guide.md` 并填写。未完成人工审核并标记为 `已锁定` 前，禁止批量生成任何 UI 组件图。

## 0. 审批状态与总风格锚点

- **当前状态**：`草稿`（可选：`草稿` / `待审核` / `已锁定`）
- **总风格参考图**：`ui/<request-slug>/master-style-reference.png`
- **默认画布与平台**：`750x1334`、`FIXED_WIDTH`、竖版微信小游戏（如项目不同请在此覆写）
- **审批人 / 日期**：待填写

---

## 1. 主题与视觉语言

- **题材与氛围**：例如：北欧雪夜轻奇幻 / 赛博霓虹 / 温馨手绘田园
- **造型语言**：例如：圆角矩形（`r=16px`）为主，主按钮外轮廓带微斜切/金属包边；整体轮廓清晰、低噪点
- **信息层级与留白**：背景低饱和、面板中低对比、交互按钮与图标高饱和；面板内边距保持充足留白

---

## 2. 色板与文字色规范（HEX）

| 角色 | 色值（HEX） | 用途说明 |
| :--- | :--- | :--- |
| 主面板底色 | `#` | 弹窗、任务卡、聊天框底板 |
| 次级底色 / 槽位 | `#` | 资源条胶囊、列表项、输入框底 |
| 主强调 / CTA | `#` | 核心战斗/确认按钮、高亮边框 |
| 次强调 / 辅助 | `#` | 普通导航按钮、选中态描边 |
| 警告 / 危险 | `#` | 红点、消耗提示、危险操作 |
| 禁用态 | `#` | 置灰按钮、未解锁图标底 |
| 主文字色 | `#E8EEF0` | 标题、数值、正文（需保证与底板 ≥ 4.5:1 对比度） |
| 次文字色 | `#` | 说明文案、副标题 |
| 强调文字色 | `#D9893A` | 关键数值、主按钮文字 |

---

## 3. 材质、光影与边线

- **面板材质**：例如：半透明磨砂深蓝石板 + 细微冷金属镶边（禁止大面积高光抢文字注意力）
- **描边与倒角**：例如：统一 `2px–3px` 内亮边 + 外暗边；九宫格边角厚实、内部平铺区域干净均匀
- **光源方向**：例如：统一顶光略偏左（`110°`），投影柔和向下，禁止不同组件光源方向打架
- **图标画风与线宽**：例如：厚涂轻描边 / 矢量扁平微渐变，轮廓线宽一致，在 `40×40 ~ 64×64` 显示尺寸下剪影可辨

---

## 4. 明确禁止项

1. **严禁烘焙文字或数字**：所有图标、按钮底图、面板底图、气泡图内不得出现任何文字、数字或符号标注；文案统一使用引擎 `Label`。
2. **严禁假透明**：非全屏背景资源必须具备干净透明通道，禁止灰白棋盘格或实色底。
3. **严禁风格漂移**：新界面或新组件不得擅自更换色板、光源、材质或线宽。

---

## 5. 公共 UI 组件库（Shared UI Kit）

> 新界面在布局阶段必须优先复用本表已有 `assetId` 与 `path`；新增的通用组件验收通过后追加至此表。
> 默认交互状态规范：普通按钮仅出常态图（`scale 0.94` 缩放反馈），禁用态用引擎置灰；页签/Tab 默认复用 `nav_button_selected` 高亮底图。

| assetId | path | 尺寸 | slice9 | 用途 | 状态 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `panel_card` | `ui/<request-slug>/panel-card.png` | `512x384` | `32,32,32,32` | 通用面板底板 | 待生成 |
| `resource_pill` | `ui/<request-slug>/resource-pill.png` | `320x128` | `24,24,56,56` | 顶部资源条胶囊 | 待生成 |
| `nav_button` | `ui/<request-slug>/nav-button.png` | `128x128` | `-` | 通用方形/圆形导航底 | 待生成 |
| `nav_button_selected` | `ui/<request-slug>/nav-button-selected.png` | `128x128` | `-` | 通用页签/导航选中高亮底 | 待生成 |

---

## 6. 生图提示词锁定块（Prompt Lock Block）

生成任何后续组件图时，必须以 `ui/<request-slug>/master-style-reference.png` 为参考图，并附带以下锁定约束：

```text
STYLE LOCK: Match ui/<request-slug>/master-style-reference.png in palette, material, bevel/outline weight, and top-left lighting.
ISOLATION & CLEAN EDGE LOCK:
Single centered 3D cartoon game UI asset, front orthographic view, surrounded by 12% empty margin on all sides.
Placed on a completely flat, solid, uniform #808080 neutral gray background (or #FFFFFF for dark-edged icons), with ZERO background color bounce, ZERO color spill on edges, NO drop shadow, NO cast shadow, NO outer glow, NO halo, NO vignette, and NO depth-of-field blur.
Chunky, solid, smooth rounded silhouette with crisp anti-aliased edges; avoid razor-thin lines or cluttered micro-details so it stays sharp when scaled down to 64-100px in mobile games.
CLEAN SURFACE: NO baked text, NO numbers, NO letters, NO watermark, NO checkerboard.
```
