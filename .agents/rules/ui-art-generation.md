# UI 美术生成与布局预审规则

本规则适用于所有游戏 UI 界面、HUD、弹窗及 UI 组件美术资源的规划、布局与生图流程。

## 0. 需求前访谈（Grill-Me 缺项追问）

收到新的 UI 制作需求时，**先阅读用户描述与 `ui/<request-slug>/ui-style-guide.md`**，仅对尚未明确的决策点调用 `ask_question`（每次 1 题、首项标注 `(Recommended)`）逐个确认；若用户已明确全部细节或声明“按默认直接出”，则直接进入后续阶段。

### A. 项目级初始化项（仅 `ui/<request-slug>/ui-style-guide.md` 不存在或未锁定时追问，锁定后不再重复问）
1. **平台与画布规格**：默认 Cocos Creator + 竖版微信小游戏 `750×1334` `FIXED_WIDTH`，右上预留 `222×160` 胶囊区，全屏背景 `750×1680` 出血。
2. **总风格方向**：题材氛围、色板基调、面板材质与图标画风。

### B. 单页 UI 细节项（每次新建界面，仅追问未明确项）
1. **页面形态与广告位**：全屏场景还是半透明遮罩弹窗？底部是否需预留 `690×240` Banner 广告区？
2. **模块与挂件清单**：本页核心功能区、入口、动态数值，以及是否需要红点/角标/锁态等通用挂件？
3. **按钮与页签状态例外**：按默认游戏设计规范——普通按钮**仅出常态图**，用 `transition: "scale"`（`zoomScale: 0.94`）做点击反馈，禁用态用引擎置灰；**页签（Tab）默认规划 1 张公共高亮选中底图 `selected` + 强调文字色**。仅当页面存在强立体感重点大按钮（需单独出 `pressed` 下沉态）或 `toggle` 开关控件时才额外确认。
4. **可收缩/折叠面板**：确认哪些区域支持收起（如任务卡、聊天条、侧边栏）及收缩方向（**上下收起用 `▲/▼`**，**左右收起用 `◀/▶`**）。
5. **侧边功能入口样式**：默认采用「**小圆环托底（图标略大破框突出）+ 底部圆角文字胶囊**」，除非用户明确要求其他样式。

## 1. 人工门禁流程（强制执行）

### 阶段零：项目级总风格定稿（全项目仅一次）
在项目内首次生成任何 UI 美术资源前，先检查 `ui/<request-slug>/ui-style-guide.md` 是否存在且状态为 **`已锁定`**：
1. 若不存在或未锁定，基于模板 [ui-style-guide.template.md](file:///e:/work/gamedev-agent-skills/.agents/templates/ui-style-guide.template.md) 创建 `ui/<request-slug>/ui-style-guide.md`（明确色板 HEX、材质、光影方向、图标画风与禁用项）。
2. 生成 **1 张** 项目总风格参考图并保存至 `ui/<request-slug>/master-style-reference.png`（可用首个核心界面的整图构图作为总风格锚点）。
3. 向用户展示 `ui/<request-slug>/ui-style-guide.md` 与 `master-style-reference.png` 并**停止等待确认**。仅在用户明确认可后，将状态更新为 `已锁定`，方可进入后续界面制作。

### 阶段一：布局预审（严禁生图）
1. 基于公共布局模板 [ui-layout.template.json](file:///e:/work/gamedev-agent-skills/.agents/templates/ui-layout.template.json) 在该需求专属目录 `ui/<request-slug>/layout.json` 生成符合 `schemaVersion: "1.2"` 的布局文件。**每次需求的所有产出（`layout.json`、`layout-preview.png`、`assembled-preview.png` 及本次生成的全部组件图）必须严格隔离存放在该需求专属的 `ui/<request-slug>/` 目录下**，避免不同需求间交叉混淆；`meta.reviewStatus` 设为 `"待审核，未生成图片。"`。
2. 运行校验（必须返回退出码 0）：
   ```bash
   python .agents/scripts/ui_layout_tool.py validate ui/<request-slug>/layout.json
   ```
3. 生成线框/灰盒布局预览图（不调用任何 AI 生图工具）：
   ```bash
   python .agents/scripts/ui_layout_tool.py preview ui/<request-slug>/layout.json --out ui/<request-slug>/layout-preview.png
   ```
4. 向用户展示 `layout.json` 与 `layout-preview.png` 并**停止等待人工审核**。未获明确“布局通过”前，禁止调用任何生图工具。若用户提出修改意见，更新 `layout.json` 并重新执行 `validate` 与 `preview` 后再次送审。

### 阶段二：补齐缺失组件图与拼装验收
总风格锁定后，后续新界面默认跳过重复的整图风格确认（提速省费）；仅当用户明确要求某重点界面先出单页整图参考时，才额外执行一次 `meta.sourceImage` 整图确认。
1. 布局审核通过后，运行 `pending` 命令区分「可复用已有组件」与「待新生成组件」：
   ```bash
   python .agents/scripts/ui_layout_tool.py pending ui/<request-slug>/layout.json
   ```
2. 将 `meta.reviewStatus` 更新为 `"布局已通过，补齐组件图中。"`，**仅对缺失的组件**按**四步组件生产管线**进行生图，强制以 `ui/<request-slug>/master-style-reference.png` 与 `ui/<request-slug>/ui-style-guide.md` 为风格锚点，输出至该需求专属目录 `ui/<request-slug>/<name>.png`（严格与本次 `layout.json` 同目录隔离存放），并严格满足：
   - **高分辨率独立生成（第三步）**：独立 UI 图标/道具优先单张独立生成 `1024×1024`（至少 `512×512`）高分辨率原图，主体完整居中，四周保留 `12%–15%` 留白，置于纯色无反光中性底（`#808080` 或 `#FFFFFF`），避免低分辨率多格合图硬抠导致有效像素不足。
   - **专业 Alpha Matting 处理（第四步）**：使用 `python .agents/scripts/ui_layout_tool.py matte <raw.jpg> --out ui/<request-slug>/<asset>.png --size <WxH>`（基于 `rembg` `isnet-general-use` + 封闭孔洞保护 + `pymatting` 前景颜色去污染 + 高分超采样缩图 + `Alpha=0` 边缘色彩外扩），严禁仅做简单背景色硬删。
   - **无烘焙文字（`textPolicy`）**：所有图标、按钮底图、面板底图及气泡均**不得包含文字或数字**；数量与 UI 文案统一由引擎 `Label` 渲染。
   - **精确尺寸与长屏出血**：组件原图分辨率与 `assets.<id>.width x height` 一致（图标/按钮按显示尺寸 `2×`、宽高取 `4` 的倍数导出）；全屏背景图建议按 **`750×1680`** 出图（核心构图留在中间 `750×1334`，上下各留约 `173px` 裁切出血区，以适配 `1242×2800` 等超长全面屏）。
   - **透明通道**：除全屏背景外，UI 控件、图标、立绘与道具必须具有干净的透明背景（禁止灰白棋盘格或实色底）。
   - **九宫格安全（`slice9`）**：带 `slice9` 的资源须保证 `top/bottom/left/right` 边距外侧边角清晰、内部可均匀拉伸。
   - **按钮与页签状态克制**：普通按钮仅出常态图（`scale: 0.94` 反馈），禁用态用引擎置灰；页签默认复用公共 `selected` 高亮底图，避免为每个页签重复出图。
3. 将本次新增的可复用通用组件追加登记到 `ui/<request-slug>/ui-style-guide.md` 的「公共 UI 组件库」表格中。
4. 运行**三底色质量检测（第五步，必检门禁）**与**独立 RGBA PNG / 图集打包（第六步）**：
   ```bash
   python .agents/scripts/ui_layout_tool.py qa ui/<request-slug>/layout.json --contact-sheet ui/<request-slug>/qa-edge-check.png
   python .agents/scripts/ui_layout_tool.py assemble ui/<request-slug>/layout.json --out ui/<request-slug>/assembled-preview.png
   ```
   - 导出 `qa-edge-check.png` 后，Agent **必须用 `read_file` 逐一检视黑（`#000000`）、白（`#FFFFFF`）、绿（`#22C55E`）三列底色下的 `1:1` 边缘**，确认无白边、无黑边、无锯齿、无封闭孔洞残留。
   - **Cocos 图集打包（第六步）**：保留独立 RGBA PNG 原图，并打包除背景外的全部 UI 切图为 2 的幂次图集与 Cocos 清单：
     ```bash
     python .agents/scripts/ui_layout_tool.py atlas ui/<request-slug>/layout.json --out-png ui/<request-slug>/atlas.png --out-json ui/<request-slug>/cocos-atlas.json
     ```
5. 将 `meta.reviewStatus` 更新为 `"已完成，待最终验收。"` 并向用户展示 `assembled-preview.png`；用户验收通过后更新为 `"已验收通过。"`。

### 门禁停止检查卡片
每次停下等待人工审核（阶段零、阶段一、阶段二验收）时，结尾固定附简短检查卡片：
```text
当前步骤：| 本步产物：| 需要你检查：| 进入下一步条件：
```

---

## 2. 默认画布与 Cocos Creator 规范

- **默认平台与分辨率**：Cocos Creator + 竖版微信小游戏，`750x1334` 逻辑设计基准，`FIXED_WIDTH`，启用 `SafeArea`，右上角按官方区域划分预留 **`222×160`** 微信胶囊避让区（对应顶部 `528×128` 辅助展示区并兼顾全面屏刘海下移）。若用户明确指定横屏或其他尺寸/平台，按用户要求覆盖。
- **全面屏背景出血**：`FIXED_WIDTH` 下 `1242×2800` 等全面屏逻辑高度可达 `~1691px`，全屏背景图建议出 `750×1680`（居中裁切铺满，核心主体放在中间 `750×1334` 内）。
- **坐标系与换算不变量**：
  - `rect`：左上角为原点，Y 轴向下，单位为设计像素（`x, y, width, height`）。
  - `cocos`：以父节点中心 `(0.5, 0.5)` 为原点，Y 轴向上，且祖先节点保持无缩放、无旋转：
    - `cx = (child.rect.x + child.rect.width / 2) - (parent.rect.x + parent.rect.width / 2)`
    - `cy = (parent.rect.y + parent.rect.height / 2) - (child.rect.y + child.rect.height / 2)`
    - `cocos.position = [cx, cy]`，`cocos.size = [child.rect.width, child.rect.height]`
    - 根节点 `cocos.position = [0, 0]`，`cocos.size = [canvas.designWidth, canvas.designHeight]`。
- **渲染顺序**：`siblingIndex` 为同级子节点从 `0` 开始的下标；`drawOrder` 为从 `root`（`drawOrder: 0`）开始的严格先序深度优先（DFS）递增编号。

### 2.1 UI 美术与布局防返工红线
1. **胶囊防尖角红线**：凡两端为半圆的胶囊条（资源条、标题胶囊、单行聊天条），禁止用比例失调的 `sliced` 硬拉导致两端发尖；必须按显示宽高比 `2×` 出图（`type: "simple"`）。
2. **核心框体禁止简陋代码画框**：除“极简纯平风”外，凡手绘卡通/国风/奇幻等风格，**头像框、底部主导航底座、特色卡片必须由 `image-generator` 参照参考图手绘产出**（保留拱顶、倒角与轮廓设计感），严禁用代码画简陋方角矩形敷衍。
3. **侧边功能图标统一托底规范**：叠在复杂场景上的左右侧功能图标，默认配**比图标略小的半透明圆环底（如 `54×54` 垫在 `64×64` 图标下，让图标破框突出）+ 底部圆角文字胶囊**，禁止图标裸飘或底板大过图标。
4. **收缩按钮语义与方向规范**：上下收起的面板，展开态按钮必须使用**向上箭头 `▲`**（收起态 `▼`）；左右收起用 `◀/▶`，严禁误用向右播放箭头 `▶`。
5. **比例与接地规范**：场景中人物与建筑必须对齐背景地平线不悬空；无底部广告时底部主导航贴近 `SafeArea` 底边（离底 `16~24px`）；单行信息条高度保持紧凑（`32~38px`，上下留白 `4~6px`），底色通透不压暗。

### 2.2 AI 生图防锯齿/防毛边硬性约束与抠图管线规范

#### A. 生图提示词 5 条硬性约束
1. **选对背景色，严禁高饱和反光底色**：严禁使用高饱和品红 `#FF00FF` 或荧光绿 `#00FF00`（3D 全局光照 GI 会把背景反光烤进物体边缘形成脏色毛边）。彩色/深边图标改用纯白 `#FFFFFF`；带白色外描边的蓝色按钮/圆环改用中性纯灰 `#808080`（若主体含大面积银/灰金属，改用深冷灰蓝 `#2B3440`），并显式禁止背景反光：`isolated on a completely flat solid uniform #808080 neutral gray background, zero background bounce light, no color spill onto object edges, studio neutral rim lighting`。
2. **禁止外部投影、光晕和景深模糊**：避免半透明雾状边缘导致抠图后轮廓发毛：`no drop shadow, no ground shadow, no outer glow, no halo, no bloom, no depth of field blur, crisp clean sharp silhouette edge`。
3. **限制造型为紧凑实心、粗壮圆润**：减少封闭镂空与小尺寸斜边锯齿：`compact chunky solid 3D silhouette, thick rounded shapes, no thin delicate lines, no tiny disconnected gaps or micro-details, readable at small 72px icon size`；奖杯/礼盒等带把手道具额外追加 `thick solid cup handles closely attached to body`。
4. **固定正视角度与四周留白**：`centered in frame with 12% clean empty padding around all four edges, front orthographic UI icon view, no perspective tilt, no cropped edges`。
5. **控制描边厚度**：带白色外描边的图标/按钮需保证足够线宽，防止缩图后断续呈阶梯状：`bold uniform white outer border (about 4% of icon width), smooth continuous curve, clean vector-like outer edge`。

#### B. 可复用「UI 图标防锯齿/防毛边提示词锁块」
```text
ISOLATION & CLEAN EDGE LOCK:
Single centered 3D cartoon game UI asset, front orthographic view, surrounded by 12% empty margin on all sides.
Placed on a completely flat, solid, uniform #808080 neutral gray background (or #FFFFFF for dark-edged icons), with ZERO background color bounce, ZERO color spill on edges, NO drop shadow, NO cast shadow, NO outer glow, NO halo, NO vignette, and NO depth-of-field blur.
Chunky, solid, smooth rounded silhouette with crisp anti-aliased edges; avoid razor-thin lines or cluttered micro-details so it stays sharp when scaled down to 64-100px in mobile games.
CLEAN SURFACE: NO baked text, NO numbers, NO letters, NO watermark, NO checkerboard.
```

#### C. 抠图与 Cocos 导入管线规范
1. **禁止纯外边泛洪（Flood-Fill）抠图**：外边泛洪碰不到奖杯把手、齿轮中孔、圆环内部等封闭孔洞。必须使用支持**外围泛洪 + 内部封闭孔洞同色检测 + 边缘去溢色（Decontaminate）+ `0.5px` 边缘柔化**的管线（或 `rembg` / `BiRefNet` / `SAM` 语义分割），避免孔洞残留与毛边。
2. **贴近 `2×` 显示尺寸出图与 Cocos 导入设置**：按显示尺寸的 `2×`（宽高取 `4` 的倍数，如显示 `72×72` 导出 `144×144`、显示 `80×80` 导出 `160×160`）出图，避免过大到 `512` 又不给 Mipmap；Cocos 导入透明 UI 贴图时开启 **`Fix Alpha Transparency Artifacts`**，缩小超过 `2×` 的贴图开启 **`Mipmap (linear)`**。

---

## 3. 布局 JSON 规范（`schemaVersion: "1.1"` / `"1.2"`）

生成任何 `layout.json` 时必须以公共模板 [ui-layout.template.json](file:///e:/work/gamedev-agent-skills/.agents/templates/ui-layout.template.json) 为起点，并严格遵循正式 Schema：[ui-layout.schema.json](file:///e:/work/gamedev-agent-skills/.agents/templates/ui-layout.schema.json)（向后兼容 `1.1`，推荐新界面使用 `1.2` 扩展字段以同时服务**AI 精准生图**与**Cocos 精准搭建**）。

### 3.1 `widget` 对齐与 `anchor` 数学约束（相对直接父节点）
- 默认 `anchor` 为 `[0.5, 0.5]`（可按需覆写，如进度条 `[0, 0.5]`）。当声明 `anchor: [ax, ay]` 时，节点锚点世界坐标为 `(rect.x + rect.width * ax, rect.y + rect.height * (1 - ay))`，`cocos.position` 必须等于子节点锚点与父节点锚点的差值（Y 向上）。
- 若节点声明 `widget`，以下字段必须与直接父节点 `parent.rect` 数学自洽：
  - `left` = `child.rect.x - parent.rect.x`
  - `right` = `(parent.rect.x + parent.rect.width) - (child.rect.x + child.rect.width)`
  - `top` = `child.rect.y - parent.rect.y`
  - `bottom` = `(parent.rect.y + parent.rect.height) - (child.rect.y + child.rect.height)`
  - `horizontalCenter` = `(child.rect.x + child.rect.width / 2) - (parent.rect.x + parent.rect.width / 2)`
  - `verticalCenter` = `(parent.rect.y + parent.rect.height / 2) - (child.rect.y + child.rect.height / 2)`（Y 向上）

### 3.2 `assets` 资源描述规范（服务 AI 精准生图与引擎切图）
- **语义命名**：统一小写 kebab-case（`<scope>-<component>-<state>.png`，如 `nav-button-selected.png`），禁止 `button1.png` 等无语义序号名。
- **默认切图策略**：`ui-panel / ui-button / progress` → 默认 `9-slice`（按钮若为固定尺寸圆角底可用 `simple`）；`icon / currency / badge` → `1:1` 等比、`padding: 0`；`character / prop / background` → `full` 整图。
- 除 `path`、`width`、`height` 外，每项资产须填写 `category`、`alpha`（背景 `false`，UI/图标 `true`）与 `visualSpec`；`slice9` 资产标明 `stretchableCenter: true`。

```json
"assets": {
  "panel_card": {
    "path": "ui/<request-slug>/panel-card.png",
    "width": 512,
    "height": 384,
    "category": "ui-panel",
    "alpha": true,
    "slice9": { "top": 32, "bottom": 32, "left": 32, "right": 32 },
    "stretchableCenter": true,
    "visualSpec": "Rounded rectangular UI panel, dark translucent slate interior, 3px metallic trim, clean pattern-free center for 9-slice, no text."
  }
}
```

### 3.3 四类节点标准片段（服务 Cocos 精准搭建）
- **`container`**：可挂 `safeArea`、`widget`、`layout`（`horizontal/vertical/grid` + `spacingX/Y` + `padding`）、纯色半透明遮罩 `fill: { color, opacity }`（无需生图）及 `blockInput: true`（映射 `BlockInputEvents`）。动态列表模板项标 `role: "listItemTemplate"`，样例占位标 `role: "samplePlaceholder"`。
- **`sprite`**：`{ "assetId": "...", "type": "simple|sliced", "sizeMode": "custom", "fitMode": "cover|stretch|contain" }`。
- **`button`**：普通按钮 `transition: "scale", zoomScale: 0.94`；页签/导航按钮补充 `selectedAssetId`、`defaultSelected` 与 `disabledMode: "grayscale"`。
- **`label`**：包含 `text, fontSize, color, horizontalAlign, verticalAlign, overflow, fontFamily`，浅色字叠图建议补充 `outline: { color, width }` 或 `bold`。

```json
{
  "id": "modalBackdrop",
  "type": "container",
  "rect": { "x": 0, "y": 0, "width": 750, "height": 1334 },
  "cocos": { "position": [0, 0], "size": [750, 1334] },
  "fill": { "color": "#000000", "opacity": 0.65 },
  "blockInput": true,
  "widget": { "left": 0, "right": 0, "top": 0, "bottom": 0 },
  "siblingIndex": 0,
  "drawOrder": 1
}
```

### 3.4 校验硬约束
- `type` 仅允许 `container | sprite | button | label`；`id` 全局唯一；子节点 `rect` 不得无故越出父容器边界。
- `sprite.assetId`、`button.selectedAssetId`、`button.pressedAssetId` 必须存在于 `assets`；`sprite.type == "sliced"` 时对应资产必须含有效 `slice9`。
- `safeArea` 容器内的 `button`、`label`、`sprite` 不得侵入右上角微信胶囊保留区（`222×160`）。
