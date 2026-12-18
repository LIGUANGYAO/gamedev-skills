# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow"]
# ///
"""Validate, wireframe-preview, and asset-assemble UI layout JSON (schemaVersion 1.1)."""

from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import sys
import zipfile
from collections import deque
from pathlib import Path

DEFAULT_U2NET_HOME = Path(r"C:\Users\Admin\.gemini\antigravity\brain\u2net_cache")
if DEFAULT_U2NET_HOME.parent.exists():
    os.environ.setdefault("U2NET_HOME", str(DEFAULT_U2NET_HOME))
else:
    os.environ.setdefault("U2NET_HOME", str(Path(__file__).resolve().parents[1] / ".cache" / "u2net"))

_REMBG_SESSIONS: dict[str, Any] = {}
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

VALID_NODE_TYPES = {"container", "sprite", "button", "label"}

TYPE_STYLES: dict[str, tuple[tuple[int, int, int, int], tuple[int, int, int, int]]] = {
    "container": ((64, 156, 255, 22), (82, 178, 255, 200)),
    "sprite": ((86, 212, 165, 36), (86, 212, 165, 220)),
    "button": ((255, 178, 64, 48), (255, 190, 82, 235)),
    "label": ((196, 132, 255, 32), (210, 158, 255, 220)),
}

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
    r"C:\Windows\Fonts\arial.ttf",
]


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a CJK-capable font on Windows, falling back to Pillow default."""
    px = max(8, int(size))
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, px)
            except OSError:
                continue
    return ImageFont.load_default()


def parse_hex_color(color_str: str, default: tuple[int, int, int, int] = (232, 238, 240, 255)) -> tuple[int, int, int, int]:
    """Parse #RRGGBB or #RRGGBBAA into an RGBA tuple."""
    if not isinstance(color_str, str):
        return default
    s = color_str.strip().lstrip("#")
    if len(s) == 6:
        try:
            return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), 255)
        except ValueError:
            return default
    if len(s) == 8:
        try:
            return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), int(s[6:8], 16))
        except ValueError:
            return default
    return default


def rects_intersect(a: dict[str, float], b: tuple[float, float, float, float]) -> bool:
    """Return True if node rect dict overlaps with (bx, by, bw, bh) with positive area."""
    ax, ay, aw, ah = a["x"], a["y"], a["width"], a["height"]
    bx, by, bw, bh = b
    if aw <= 0 or ah <= 0 or bw <= 0 or bh <= 0:
        return False
    return (ax < bx + bw) and (ax + aw > bx) and (ay < by + bh) and (ay + ah > by)


def validate_layout(
    data: dict[str, Any],
    capsule_width: float = 222.0,
    capsule_height: float = 160.0,
    check_capsule: bool = True,
    tolerance: float = 0.5,
    has_bottom_ad: bool = False,
) -> tuple[list[str], list[str], int, int]:
    """Validate layout JSON structure, coordinates, widget math, drawOrder, assets, and capsule zone."""
    errors: list[str] = []
    warnings: list[str] = []

    for key in ("schemaVersion", "meta", "canvas", "assets", "root"):
        if key not in data:
            errors.append(f"Missing top-level key: '{key}'")
    if errors:
        return errors, warnings, 0, 0

    if str(data["schemaVersion"]) not in {"1.1", "1.2"}:
        errors.append(f"Expected schemaVersion '1.1' or '1.2', got '{data['schemaVersion']}'")

    canvas = data["canvas"]
    design_w = canvas.get("designWidth")
    design_h = canvas.get("designHeight")
    if not isinstance(design_w, (int, float)) or design_w <= 0:
        errors.append(f"Invalid canvas.designWidth: {design_w}")
    if not isinstance(design_h, (int, float)) or design_h <= 0:
        errors.append(f"Invalid canvas.designHeight: {design_h}")

    assets = data["assets"]
    if not isinstance(assets, dict):
        errors.append("'assets' must be an object")
        assets = {}
    else:
        for asset_id, info in assets.items():
            if not isinstance(info, dict):
                errors.append(f"assets['{asset_id}'] must be an object")
                continue
            if not info.get("path"):
                errors.append(f"assets['{asset_id}'] missing 'path'")
            w, h = info.get("width"), info.get("height")
            if not isinstance(w, (int, float)) or w <= 0 or not isinstance(h, (int, float)) or h <= 0:
                errors.append(f"assets['{asset_id}'] has invalid width/height: {w}x{h}")
            if not info.get("visualSpec") and not info.get("note"):
                warnings.append(f"assets['{asset_id}'] has neither 'visualSpec' nor 'note' for AI generation")
            if "slice9" in info and info["slice9"] is not None:
                s9 = info["slice9"]
                if not isinstance(s9, dict):
                    errors.append(f"assets['{asset_id}'].slice9 must be an object")
                else:
                    sides = [s9.get(k) for k in ("top", "bottom", "left", "right")]
                    if any(not isinstance(v, (int, float)) or v < 0 for v in sides):
                        errors.append(f"assets['{asset_id}'].slice9 values must be non-negative numbers")
                    elif isinstance(w, (int, float)) and isinstance(h, (int, float)):
                        if s9["left"] + s9["right"] >= w:
                            errors.append(f"assets['{asset_id}'].slice9 left+right ({s9['left']+s9['right']}) >= width ({w})")
                        if s9["top"] + s9["bottom"] >= h:
                            errors.append(f"assets['{asset_id}'].slice9 top+bottom ({s9['top']+s9['bottom']}) >= height ({h})")

    seen_ids: set[str] = set()
    dfs_counter = 0
    node_count = 0
    capsule_rect = (float(design_w or 750) - capsule_width, 0.0, capsule_width, capsule_height)

    def parse_anchor(node: dict[str, Any], nid: str) -> tuple[float, float]:
        anc = node.get("anchor")
        if anc is None:
            return (0.5, 0.5)
        if (
            not isinstance(anc, list)
            or len(anc) != 2
            or any(not isinstance(v, (int, float)) or v < 0 or v > 1 for v in anc)
        ):
            errors.append(f"Node '{nid}' has invalid anchor {anc}; expected [ax, ay] in [0, 1]")
            return (0.5, 0.5)
        return (float(anc[0]), float(anc[1]))

    def walk(
        node: Any,
        parent_rect: dict[str, float] | None,
        parent_anchor: tuple[float, float],
        expected_sibling: int | None,
        in_safe_area: bool,
    ) -> None:
        nonlocal dfs_counter, node_count
        if not isinstance(node, dict):
            errors.append("Node must be an object")
            return
        node_count += 1

        nid = node.get("id")
        if not isinstance(nid, str) or not nid:
            errors.append(f"Node at drawOrder {dfs_counter} missing valid 'id'")
            nid = f"<unnamed@{dfs_counter}>"
        elif nid in seen_ids:
            errors.append(f"Duplicate node id: '{nid}'")
        else:
            seen_ids.add(nid)

        ntype = node.get("type")
        if ntype not in VALID_NODE_TYPES:
            errors.append(f"Node '{nid}' has invalid type '{ntype}' (allowed: {sorted(VALID_NODE_TYPES)})")

        rect = node.get("rect")
        has_valid_rect = (
            isinstance(rect, dict)
            and all(isinstance(rect.get(k), (int, float)) for k in ("x", "y", "width", "height"))
            and rect["width"] >= 0
            and rect["height"] >= 0
        )
        if not has_valid_rect:
            errors.append(f"Node '{nid}' has invalid or missing 'rect'")

        anchor = parse_anchor(node, nid)

        cocos = node.get("cocos")
        if not isinstance(cocos, dict) or not isinstance(cocos.get("position"), list) or not isinstance(cocos.get("size"), list):
            errors.append(f"Node '{nid}' missing valid 'cocos.position' or 'cocos.size'")
        elif has_valid_rect and len(cocos["position"]) == 2 and len(cocos["size"]) == 2:
            exp_w, exp_h = rect["width"], rect["height"]
            if abs(cocos["size"][0] - exp_w) > tolerance or abs(cocos["size"][1] - exp_h) > tolerance:
                errors.append(
                    f"Node '{nid}' cocos.size {cocos['size']} != rect size [{exp_w}, {exp_h}]"
                )
            if parent_rect is None:
                exp_x, exp_y = 0.0, 0.0
            else:
                ax, ay = anchor
                pax, pay = parent_anchor
                child_ax = rect["x"] + rect["width"] * ax
                child_ay = rect["y"] + rect["height"] * (1.0 - ay)
                parent_ax = parent_rect["x"] + parent_rect["width"] * pax
                parent_ay = parent_rect["y"] + parent_rect["height"] * (1.0 - pay)
                exp_x = child_ax - parent_ax
                exp_y = parent_ay - child_ay
            if abs(cocos["position"][0] - exp_x) > tolerance or abs(cocos["position"][1] - exp_y) > tolerance:
                errors.append(
                    f"Node '{nid}' cocos.position {cocos['position']} != expected [{exp_x:.2f}, {exp_y:.2f}]"
                )

        if has_valid_rect and parent_rect is not None:
            if (
                rect["x"] < parent_rect["x"] - tolerance
                or rect["y"] < parent_rect["y"] - tolerance
                or rect["x"] + rect["width"] > parent_rect["x"] + parent_rect["width"] + tolerance
                or rect["y"] + rect["height"] > parent_rect["y"] + parent_rect["height"] + tolerance
            ):
                warnings.append(
                    f"Node '{nid}' rect {rect} overflows direct parent rect {parent_rect}"
                )

        widget = node.get("widget")
        if widget is not None:
            if not isinstance(widget, dict):
                errors.append(f"Node '{nid}' widget must be an object")
            elif has_valid_rect and parent_rect is not None:
                expected_w = {
                    "left": rect["x"] - parent_rect["x"],
                    "right": (parent_rect["x"] + parent_rect["width"]) - (rect["x"] + rect["width"]),
                    "top": rect["y"] - parent_rect["y"],
                    "bottom": (parent_rect["y"] + parent_rect["height"]) - (rect["y"] + rect["height"]),
                    "horizontalCenter": (rect["x"] + rect["width"] / 2.0) - (parent_rect["x"] + parent_rect["width"] / 2.0),
                    "verticalCenter": (parent_rect["y"] + parent_rect["height"] / 2.0) - (rect["y"] + rect["height"] / 2.0),
                }
                for wk, wv in widget.items():
                    if wk not in expected_w:
                        errors.append(f"Node '{nid}' has unknown widget key '{wk}'")
                    elif not isinstance(wv, (int, float)):
                        errors.append(f"Node '{nid}' widget.{wk} must be a number")
                    elif abs(wv - expected_w[wk]) > tolerance:
                        errors.append(
                            f"Node '{nid}' widget.{wk} is {wv}, expected {expected_w[wk]:.2f} relative to parent"
                        )

        if expected_sibling is not None:
            sib = node.get("siblingIndex")
            if sib != expected_sibling:
                errors.append(f"Node '{nid}' siblingIndex is {sib}, expected {expected_sibling}")

        draw_order = node.get("drawOrder")
        if draw_order != dfs_counter:
            errors.append(f"Node '{nid}' drawOrder is {draw_order}, expected {dfs_counter}")
        dfs_counter += 1

        sprite = node.get("sprite")
        if sprite is not None:
            if not isinstance(sprite, dict):
                errors.append(f"Node '{nid}' sprite must be an object")
            else:
                aid = sprite.get("assetId")
                if not aid or aid not in assets:
                    errors.append(f"Node '{nid}' references unknown sprite.assetId '{aid}'")
                elif sprite.get("type") == "sliced":
                    s9 = assets[aid].get("slice9")
                    if not s9:
                        errors.append(f"Node '{nid}' uses sliced sprite '{aid}' without slice9 in assets")
                    elif has_valid_rect and rect["width"] > 0 and rect["height"] > 0:
                        if s9["left"] + s9["right"] > rect["width"] * 0.7:
                            warnings.append(
                                f"Node '{nid}' slice9 left+right ({s9['left']+s9['right']}) exceeds 70% of display width ({rect['width']})"
                            )
                        if s9["top"] + s9["bottom"] > rect["height"] * 0.7:
                            warnings.append(
                                f"Node '{nid}' slice9 top+bottom ({s9['top']+s9['bottom']}) exceeds 70% of display height ({rect['height']})"
                            )
                        if rect["height"] <= 64 and assets[aid]["height"] / rect["height"] > 1.5:
                            warnings.append(
                                f"Node '{nid}' uses sliced pill '{aid}' (asset h={assets[aid]['height']} vs display h={rect['height']}); prefer 2x aspect-matched simple pill to avoid pointed ends"
                            )
        elif ntype == "sprite":
            errors.append(f"Sprite node '{nid}' missing 'sprite' object")

        if has_valid_rect and not has_bottom_ad and "bottomnav" in nid.lower() and isinstance(design_h, (int, float)):
            bottom_gap = design_h - (rect["y"] + rect["height"])
            if bottom_gap > 40:
                warnings.append(
                    f"Node '{nid}' bottom gap is {bottom_gap:.0f}px (>40px) with no bottom ad; consider lowering closer to bottom edge"
                )

        if has_valid_rect and "ticker" in nid.lower() and isinstance(node.get("children"), list):
            lbls = [c for c in node["children"] if isinstance(c, dict) and c.get("type") == "label"]
            if len(lbls) == 1 and isinstance(lbls[0].get("label"), dict):
                fs = float(lbls[0]["label"].get("fontSize", 16))
                if rect["height"] > fs * 2.5:
                    warnings.append(
                        f"Node '{nid}' single-line ticker height ({rect['height']}px) > 2.5x fontSize ({fs}px); tighten vertical padding"
                    )

        btn = node.get("button")
        if btn is not None:
            if not isinstance(btn, dict):
                errors.append(f"Node '{nid}' button must be an object")
            else:
                for state_key in ("selectedAssetId", "pressedAssetId"):
                    state_aid = btn.get(state_key)
                    if state_aid is not None and state_aid not in assets:
                        errors.append(f"Node '{nid}' button.{state_key} references unknown assetId '{state_aid}'")

        if ntype == "label" and not isinstance(node.get("label"), dict):
            errors.append(f"Label node '{nid}' missing 'label' object")

        now_safe = in_safe_area or bool(isinstance(node.get("safeArea"), dict) and node["safeArea"].get("enabled"))
        if check_capsule and now_safe and has_valid_rect and ntype in {"button", "label", "sprite"}:
            if rects_intersect(rect, capsule_rect):
                errors.append(
                    f"Node '{nid}' ({ntype}, rect={rect}) intersects WeChat top-right capsule zone {capsule_rect}"
                )

        children = node.get("children")
        if children is not None:
            if not isinstance(children, list):
                errors.append(f"Node '{nid}' children must be a list")
            else:
                for idx, child in enumerate(children):
                    walk(child, rect if has_valid_rect else None, anchor, idx, now_safe)

    walk(data["root"], None, (0.5, 0.5), None, False)
    return errors, warnings, node_count, len(assets)


def iter_nodes_dfs(node: dict[str, Any]) -> list[dict[str, Any]]:
    """Return all nodes in pre-order DFS (drawOrder order)."""
    result = [node]
    for child in node.get("children") or []:
        result.extend(iter_nodes_dfs(child))
    return result


def draw_dashed_rect(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float, float, float],
    outline: tuple[int, int, int, int],
    width: int = 2,
    dash: int = 10,
    gap: int = 6,
) -> None:
    """Draw a dashed rectangle outline."""
    x0, y0, x1, y1 = xy
    for sx, sy, ex, ey in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
        dx, dy = ex - sx, ey - sy
        length = (dx * dx + dy * dy) ** 0.5
        if length == 0:
            continue
        ux, uy = dx / length, dy / length
        pos = 0.0
        while pos < length:
            end = min(pos + dash, length)
            draw.line(
                [(sx + ux * pos, sy + uy * pos), (sx + ux * end, sy + uy * end)],
                fill=outline,
                width=width,
            )
            pos += dash + gap


def draw_label_text(
    draw: ImageDraw.ImageDraw,
    rect: dict[str, float],
    label_cfg: dict[str, Any],
    default_color: tuple[int, int, int, int] | None = None,
) -> None:
    """Render a label node's text inside its rect with alignment and shrink overflow."""
    text = str(label_cfg.get("text", ""))
    if not text:
        return
    base_size = int(label_cfg.get("fontSize", 24))
    color = default_color or parse_hex_color(label_cfg.get("color", "#E8EEF0"))
    h_align = label_cfg.get("horizontalAlign", "center")
    v_align = label_cfg.get("verticalAlign", "center")
    overflow = label_cfg.get("overflow", "shrink")

    max_w = max(1, int(rect["width"]))
    font_size = base_size
    font = load_font(font_size)
    if overflow == "shrink":
        while font_size > 10:
            bbox = draw.textbbox((0, 0), text, font=font)
            if (bbox[2] - bbox[0]) <= max_w - 4:
                break
            font_size -= 1
            font = load_font(font_size)

    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]

    if h_align == "left":
        tx = rect["x"] + 2 - bbox[0]
    elif h_align == "right":
        tx = rect["x"] + rect["width"] - tw - 2 - bbox[0]
    else:
        tx = rect["x"] + (rect["width"] - tw) / 2.0 - bbox[0]

    if v_align == "top":
        ty = rect["y"] + 2 - bbox[1]
    elif v_align == "bottom":
        ty = rect["y"] + rect["height"] - th - 2 - bbox[1]
    else:
        ty = rect["y"] + (rect["height"] - th) / 2.0 - bbox[1]

    outline = label_cfg.get("outline")
    if isinstance(outline, dict) and isinstance(font, ImageFont.FreeTypeFont):
        sw = max(0, int(round(float(outline.get("width", 0)))))
        sc = parse_hex_color(outline.get("color", "#000000"))
        draw.text((tx, ty), text, font=font, fill=color, stroke_width=sw, stroke_fill=sc)
    else:
        draw.text((tx, ty), text, font=font, fill=color)


def draw_fill_rect(target: Image.Image, rect: dict[str, float], fill_cfg: dict[str, Any]) -> None:
    """Alpha-composite a solid/translucent fill rect onto target RGBA image."""
    rx, ry = int(round(rect["x"])), int(round(rect["y"]))
    rw, rh = int(round(rect["width"])), int(round(rect["height"]))
    if rw <= 0 or rh <= 0:
        return
    r, g, b, _ = parse_hex_color(fill_cfg.get("color", "#000000"))
    opacity = max(0.0, min(1.0, float(fill_cfg.get("opacity", 1.0))))
    a = int(round(opacity * 255))
    patch = Image.new("RGBA", (rw, rh), (r, g, b, a))
    target.alpha_composite(patch, dest=(rx, ry))


def render_preview(
    data: dict[str, Any],
    out_path: Path,
    capsule_width: float = 222.0,
    capsule_height: float = 160.0,
    show_capsule: bool = True,
) -> None:
    """Render a wireframe/greybox layout preview PNG without any AI images."""
    w = int(data["canvas"]["designWidth"])
    h = int(data["canvas"]["designHeight"])
    img = Image.new("RGBA", (w, h), (18, 22, 30, 255))
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)

    # Subtle 50px grid
    for gx in range(0, w, 50):
        odraw.line([(gx, 0), (gx, h)], fill=(255, 255, 255, 14), width=1)
    for gy in range(0, h, 50):
        odraw.line([(0, gy), (w, gy)], fill=(255, 255, 255, 14), width=1)

    tag_font = load_font(12)
    nodes = iter_nodes_dfs(data["root"])

    for node in nodes:
        nid = node.get("id", "?")
        ntype = node.get("type", "container")
        rect = node.get("rect")
        if not isinstance(rect, dict):
            continue
        x, y, rw, rh = rect["x"], rect["y"], rect["width"], rect["height"]
        if rw <= 0 or rh <= 0:
            continue

        fill_c, line_c = TYPE_STYLES.get(ntype, TYPE_STYLES["container"])
        box = (x, y, x + rw - 1, y + rh - 1)
        if isinstance(node.get("fill"), dict):
            draw_fill_rect(overlay, rect, node["fill"])
        else:
            odraw.rectangle(box, fill=fill_c)

        is_safe = isinstance(node.get("safeArea"), dict) and node["safeArea"].get("enabled")
        if is_safe:
            draw_dashed_rect(odraw, box, (80, 240, 140, 220), width=2, dash=12, gap=6)
        elif ntype == "container":
            draw_dashed_rect(odraw, box, line_c, width=1, dash=6, gap=4)
        else:
            odraw.rectangle(box, outline=line_c, width=2 if ntype == "button" else 1)

        if ntype == "label" and isinstance(node.get("label"), dict):
            draw_label_text(odraw, rect, node["label"])
        elif nid != data["root"].get("id"):
            tag = f"{nid} ({int(rw)}x{int(rh)})"
            tb = odraw.textbbox((0, 0), tag, font=tag_font)
            tw, th = tb[2] - tb[0], tb[3] - tb[1]
            tx = x + 4
            ty = y + 3
            if rw >= 50 and rh >= 20:
                odraw.rectangle((tx - 2, ty - 1, tx + tw + 4, ty + th + 2), fill=(12, 16, 22, 185))
                odraw.text((tx, ty), tag, font=tag_font, fill=line_c)

    if show_capsule:
        cx0 = w - capsule_width
        cy0 = 0.0
        cx1 = w - 1
        cy1 = capsule_height - 1
        odraw.rectangle((cx0, cy0, cx1, cy1), fill=(255, 82, 82, 36))
        draw_dashed_rect(odraw, (cx0, cy0, cx1, cy1), (255, 110, 96, 230), width=2, dash=8, gap=5)
        cap_font = load_font(15)
        odraw.text((cx0 + 12, 16), f"WeChat Capsule\n({int(capsule_width)}x{int(capsule_height)})", font=cap_font, fill=(255, 160, 140, 245))

    # Header bar
    title = data.get("meta", {}).get("name", "UI Layout Preview")
    status = data.get("meta", {}).get("conventions", {}).get("reviewStatus", "")
    header_font = load_font(14)
    odraw.rectangle((0, 0, 420, 26), fill=(10, 12, 18, 200))
    odraw.text((8, 4), f"{title} | {w}x{h} | {status}", font=header_font, fill=(220, 232, 240, 255))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    Image.alpha_composite(img, overlay).save(out_path)


def render_nine_slice(src: Image.Image, target_w: int, target_h: int, slice9: dict[str, Any]) -> Image.Image:
    """Render a 9-sliced image at target_w x target_h."""
    sw, sh = src.size
    left = int(slice9.get("left", 0))
    right = int(slice9.get("right", 0))
    top = int(slice9.get("top", 0))
    bottom = int(slice9.get("bottom", 0))

    # Clamp borders if target is smaller than left+right or top+bottom
    if left + right > target_w and (left + right) > 0:
        scale = target_w / (left + right)
        dl, dr = int(left * scale), target_w - int(left * scale)
    else:
        dl, dr = left, right
    if top + bottom > target_h and (top + bottom) > 0:
        scale = target_h / (top + bottom)
        dt, db = int(top * scale), target_h - int(top * scale)
    else:
        dt, db = top, bottom

    dcw = max(0, target_w - dl - dr)
    dch = max(0, target_h - dt - db)

    sx_bounds = [0, left, sw - right, sw]
    sy_bounds = [0, top, sh - bottom, sh]
    dx_bounds = [0, dl, dl + dcw, target_w]
    dy_bounds = [0, dt, dt + dch, target_h]

    out = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
    for r in range(3):
        for c in range(3):
            cw = sx_bounds[c + 1] - sx_bounds[c]
            ch = sy_bounds[r + 1] - sy_bounds[r]
            dw = dx_bounds[c + 1] - dx_bounds[c]
            dh = dy_bounds[r + 1] - dy_bounds[r]
            if cw <= 0 or ch <= 0 or dw <= 0 or dh <= 0:
                continue
            patch = src.crop((sx_bounds[c], sy_bounds[r], sx_bounds[c + 1], sy_bounds[r + 1]))
            if (cw, ch) != (dw, dh):
                patch = patch.resize((dw, dh), Image.Resampling.LANCZOS)
            out.paste(patch, (dx_bounds[c], dy_bounds[r]), patch)
    return out


def assemble_layout(
    data: dict[str, Any],
    out_path: Path,
    base_dir: Path,
    allow_missing: bool = False,
) -> list[str]:
    """Composite generated assets and labels in drawOrder onto the design canvas."""
    w = int(data["canvas"]["designWidth"])
    h = int(data["canvas"]["designHeight"])
    canvas = Image.new("RGBA", (w, h), (16, 20, 28, 255))
    draw = ImageDraw.Draw(canvas)
    assets = data.get("assets", {})
    missing: list[str] = []
    cache: dict[str, Image.Image] = {}

    for node in iter_nodes_dfs(data["root"]):
        rect = node.get("rect")
        if not isinstance(rect, dict):
            continue
        rw, rh = int(round(rect["width"])), int(round(rect["height"]))
        rx, ry = int(round(rect["x"])), int(round(rect["y"]))
        if rw <= 0 or rh <= 0:
            continue

        if isinstance(node.get("fill"), dict):
            draw_fill_rect(canvas, rect, node["fill"])

        sprite = node.get("sprite")
        if isinstance(sprite, dict):
            aid = sprite.get("assetId", "")
            ainfo = assets.get(aid)
            if not ainfo:
                missing.append(f"<unknown assetId: {aid}>")
                continue
            rel_path = ainfo["path"]
            full_path = (base_dir / rel_path).resolve()
            if not full_path.exists():
                missing.append(rel_path)
                if allow_missing:
                    draw_dashed_rect(draw, (rx, ry, rx + rw - 1, ry + rh - 1), (255, 64, 210, 220), width=2)
                    pfont = load_font(12)
                    draw.text((rx + 4, ry + 4), aid, font=pfont, fill=(255, 128, 230, 240))
                continue

            if aid not in cache:
                cache[aid] = Image.open(full_path).convert("RGBA")
            src = cache[aid]
            if sprite.get("type") == "sliced" and ainfo.get("slice9"):
                rendered = render_nine_slice(src, rw, rh, ainfo["slice9"])
            elif rw == w and rh == h and src.size != (rw, rh):
                # Full-canvas background (e.g. 750x1680 tall-screen bleed): scale-to-cover and center-crop
                scale = max(rw / src.width, rh / src.height)
                sw_scaled = max(rw, int(round(src.width * scale)))
                sh_scaled = max(rh, int(round(src.height * scale)))
                scaled = src.resize((sw_scaled, sh_scaled), Image.Resampling.LANCZOS)
                left = (sw_scaled - rw) // 2
                top = (sh_scaled - rh) // 2
                rendered = scaled.crop((left, top, left + rw, top + rh))
            else:
                rendered = src if src.size == (rw, rh) else src.resize((rw, rh), Image.Resampling.LANCZOS)
            canvas.alpha_composite(rendered, dest=(rx, ry))

        if node.get("type") == "label" and isinstance(node.get("label"), dict):
            draw_label_text(draw, rect, node["label"])

    if missing and not allow_missing:
        return missing

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    return missing


def inspect_pending_assets(data: dict[str, Any], base_dir: Path) -> dict[str, list[dict[str, Any]]]:
    """Classify layout assets into reusable (existing on disk) and pending (missing)."""
    reusable: list[dict[str, Any]] = []
    pending: list[dict[str, Any]] = []
    for asset_id, info in (data.get("assets") or {}).items():
        if not isinstance(info, dict):
            continue
        rel_path = info.get("path", "")
        exists = bool(rel_path) and (base_dir / rel_path).resolve().exists()
        entry = {
            "assetId": asset_id,
            "path": rel_path,
            "width": info.get("width"),
            "height": info.get("height"),
            "hasSlice9": bool(info.get("slice9")),
            "note": info.get("note", ""),
        }
        (reusable if exists else pending).append(entry)
    return {"reusable": reusable, "pending": pending}


def run_qa_checks(data: dict[str, Any], base_dir: Path) -> dict[str, Any]:
    """Verify every asset exists, matches declared width/height, and has transparent pixels if required."""
    results: list[dict[str, Any]] = []
    failed = 0
    for asset_id, info in (data.get("assets") or {}).items():
        if not isinstance(info, dict):
            continue
        rel_path = info.get("path", "")
        full_path = (base_dir / rel_path).resolve() if rel_path else None
        issues: list[str] = []
        actual_size: list[int] | None = None
        min_alpha: int | None = None

        if not full_path or not full_path.is_file():
            issues.append("missing_file")
        else:
            with Image.open(full_path) as raw_im:
                im = raw_im.convert("RGBA")
                actual_size = [im.width, im.height]
                exp_w, exp_h = info.get("width"), info.get("height")
                if (im.width, im.height) != (exp_w, exp_h):
                    issues.append(f"size_mismatch:{im.width}x{im.height}!=expected:{exp_w}x{exp_h}")
                needs_alpha = info.get("alpha")
                if needs_alpha is None:
                    needs_alpha = info.get("category") != "background"
                min_alpha = int(im.getchannel("A").getextrema()[0])
                if needs_alpha and min_alpha > 0:
                    issues.append(f"no_transparent_pixels:min_alpha={min_alpha}")

        if issues:
            failed += 1
        results.append({
            "assetId": asset_id,
            "path": rel_path,
            "ok": len(issues) == 0,
            "issues": issues,
            "actualSize": actual_size,
            "minAlpha": min_alpha,
        })

    return {"checked": len(results), "passed": len(results) - failed, "failed": failed, "results": results}


def render_qa_contact_sheet(data: dict[str, Any], base_dir: Path, out_path: Path) -> Path:
    """Render all transparent assets 1:1 side-by-side on Pure Black, Pure White, and Pure Green backgrounds."""
    assets = data.get("assets") or {}
    items: list[tuple[str, dict[str, Any], Image.Image]] = []
    for asset_id, info in assets.items():
        if not isinstance(info, dict):
            continue
        needs_alpha = info.get("alpha")
        if needs_alpha is None:
            needs_alpha = info.get("category") != "background"
        if not needs_alpha:
            continue
        rel_path = info.get("path", "")
        full_path = (base_dir / rel_path).resolve() if rel_path else None
        if not full_path or not full_path.is_file():
            continue
        im = Image.open(full_path).convert("RGBA")
        # Keep <=256x256 icons at strict 1:1 resolution; scale down only oversized banners/buttons to fit cell
        if im.width > 260 or im.height > 180:
            s = min(260 / im.width, 180 / im.height)
            im = im.resize((max(1, int(round(im.width * s))), max(1, int(round(im.height * s)))), Image.Resampling.BICUBIC)
        items.append((asset_id, info, im))

    label_w = 240
    swatch_w = 280
    pad_x = 16
    pad_y = 14
    header_h = 44
    row_heights = [max(100, im.height + 24) for _, _, im in items]
    total_w = label_w + swatch_w * 3 + pad_x * 2
    total_h = header_h + sum(row_heights) + pad_y * (len(items) + 1)

    sheet = Image.new("RGBA", (total_w, max(120, total_h)), (24, 28, 36, 255))
    draw = ImageDraw.Draw(sheet)
    font_title = load_font(16)
    font_sub = load_font(13)

    swatches = [
        ("BLACK #000000", (0, 0, 0, 255)),
        ("WHITE #FFFFFF", (255, 255, 255, 255)),
        ("GREEN #22C55E", (34, 197, 94, 255)),
    ]
    draw.text((pad_x, 12), "ASSET (1:1)", fill=(220, 230, 245, 255), font=font_title)
    for col_idx, (col_name, _) in enumerate(swatches):
        sx = label_w + col_idx * swatch_w + swatch_w // 2
        draw.text((sx - 60, 12), col_name, fill=(220, 230, 245, 255), font=font_title)

    cur_y = header_h + pad_y
    for (asset_id, info, im), rh in zip(items, row_heights):
        draw.rectangle([pad_x, cur_y, total_w - pad_x, cur_y + rh], fill=(32, 37, 48, 255), outline=(54, 62, 78, 255))
        orig_sz = f"{info.get('width', im.width)}x{info.get('height', im.height)}"
        draw.text((pad_x + 10, cur_y + rh // 2 - 18), asset_id, fill=(240, 244, 250, 255), font=font_title)
        draw.text((pad_x + 10, cur_y + rh // 2 + 4), orig_sz, fill=(156, 170, 192, 255), font=font_sub)

        for col_idx, (_, bg_rgba) in enumerate(swatches):
            sx = label_w + col_idx * swatch_w + 6
            sw = swatch_w - 12
            draw.rectangle([sx, cur_y + 4, sx + sw, cur_y + rh - 4], fill=bg_rgba)
            ox = sx + (sw - im.width) // 2
            oy = cur_y + (rh - im.height) // 2
            sheet.alpha_composite(im, (ox, oy))
        cur_y += rh + pad_y

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)
    return out_path


def next_power_of_two(value: int) -> int:
    return 1 if value <= 1 else 1 << (value - 1).bit_length()


def build_cocos_atlas(
    data: dict[str, Any],
    base_dir: Path,
    out_png: Path,
    out_json: Path,
    max_width: int = 2048,
    max_height: int = 2048,
    padding: int = 2,
    power_of_two: bool = True,
    include_background: bool = False,
) -> dict[str, Any]:
    """Shelf-pack UI assets into a PNG atlas and export a Cocos-compatible frames manifest."""
    loaded: list[tuple[str, dict[str, Any], Image.Image]] = []
    for asset_id, info in (data.get("assets") or {}).items():
        if not isinstance(info, dict):
            continue
        if not include_background and info.get("category") == "background":
            continue
        rel_path = info.get("path", "")
        full_path = (base_dir / rel_path).resolve()
        if not full_path.is_file():
            raise FileNotFoundError(f"Asset '{asset_id}' not found at {rel_path}")
        loaded.append((asset_id, info, Image.open(full_path).convert("RGBA")))

    if not loaded:
        raise ValueError("No assets selected for atlas packing")

    loaded.sort(key=lambda item: (-item[2].height, -item[2].width, item[0]))

    cursor_x, cursor_y, row_height = padding, padding, 0
    used_w, used_h = 0, 0
    placements: list[tuple[str, dict[str, Any], Image.Image, int, int]] = []

    for asset_id, info, im in loaded:
        if im.width + padding * 2 > max_width:
            raise ValueError(f"Asset '{asset_id}' ({im.width}px) exceeds max_width {max_width}")
        if cursor_x + im.width + padding > max_width:
            cursor_x = padding
            cursor_y += row_height + padding
            row_height = 0
        if cursor_y + im.height + padding > max_height:
            raise ValueError(f"Assets do not fit within max atlas size {max_width}x{max_height}")
        placements.append((asset_id, info, im, cursor_x, cursor_y))
        cursor_x += im.width + padding
        row_height = max(row_height, im.height)
        used_w = max(used_w, cursor_x)
        used_h = max(used_h, cursor_y + im.height + padding)

    atlas_w = next_power_of_two(used_w) if power_of_two else used_w
    atlas_h = next_power_of_two(used_h) if power_of_two else used_h
    if atlas_w > max_width or atlas_h > max_height:
        raise ValueError(f"Power-of-two atlas {atlas_w}x{atlas_h} exceeds {max_width}x{max_height}")

    atlas_im = Image.new("RGBA", (max(1, atlas_w), max(1, atlas_h)), (0, 0, 0, 0))
    frames: dict[str, Any] = {}
    for asset_id, info, im, px, py in placements:
        atlas_im.alpha_composite(im, (px, py))
        s9 = info.get("slice9")
        if isinstance(s9, dict):
            cap_insets = [
                int(s9.get("left", 0)),
                int(s9.get("right", 0)),
                int(s9.get("top", 0)),
                int(s9.get("bottom", 0)),
            ]
        else:
            cap_insets = [0, 0, 0, 0]
        frames[asset_id] = {
            "rect": {"x": px, "y": py, "width": im.width, "height": im.height},
            "offset": {"x": 0, "y": 0},
            "originalSize": {"width": im.width, "height": im.height},
            "capInsets": cap_insets,
        }

    out_png.parent.mkdir(parents=True, exist_ok=True)
    atlas_im.save(out_png)

    try:
        tex_ref = str(out_png.resolve().relative_to(base_dir.resolve())).replace("\\", "/")
    except ValueError:
        tex_ref = out_png.name

    manifest = {
        "schemaVersion": 1,
        "engine": "cocos",
        "texture": tex_ref,
        "atlasSize": [atlas_im.width, atlas_im.height],
        "frames": frames,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def _sample_border_rgb(rgba: Image.Image) -> tuple[int, int, int]:
    rgb = rgba.convert("RGB")
    w, h = rgb.size
    step_x, step_y = max(1, w // 128), max(1, h // 128)
    samples: list[tuple[int, int, int]] = []
    for x in range(0, w, step_x):
        samples.append(rgb.getpixel((x, 0)))
        samples.append(rgb.getpixel((x, h - 1)))
    for y in range(0, h, step_y):
        samples.append(rgb.getpixel((0, y)))
        samples.append(rgb.getpixel((w - 1, y)))
    return tuple(round(statistics.median(p[c] for p in samples)) for c in range(3))  # type: ignore[return-value]


def _connected_boxes(mask: Image.Image, min_area: int) -> list[tuple[int, int, int, int]]:
    binary = mask.convert("L")
    w, h = binary.size
    pixels = binary.tobytes()
    parents: list[int] = []
    previous: list[tuple[int, int, int]] = []

    def new_label() -> int:
        lbl = len(parents)
        parents.append(lbl)
        return lbl

    def find(lbl: int) -> int:
        while parents[lbl] != lbl:
            parents[lbl] = parents[parents[lbl]]
            lbl = parents[lbl]
        return lbl

    def union(a: int, b: int) -> int:
        ra, rb = find(a), find(b)
        if ra != rb:
            parents[rb] = ra
        return ra

    row_runs: list[tuple[int, int, int, int]] = []
    for y in range(h):
        offset = y * w
        current: list[tuple[int, int, int]] = []
        x = 0
        while x < w:
            if pixels[offset + x] == 0:
                x += 1
                continue
            start = x
            while x < w and pixels[offset + x] != 0:
                x += 1
            end = x - 1
            lbl: int | None = None
            for px0, px1, plbl in previous:
                if px1 >= start - 1 and px0 <= end + 1:
                    lbl = plbl if lbl is None else union(lbl, plbl)
            if lbl is None:
                lbl = new_label()
            current.append((start, end, lbl))
            row_runs.append((y, start, end, lbl))
        previous = current

    stats: dict[int, list[int]] = {}
    for y, start, end, lbl in row_runs:
        root = find(lbl)
        area = end - start + 1
        if root not in stats:
            stats[root] = [start, y, end + 1, y + 1, area]
        else:
            b = stats[root]
            b[0] = min(b[0], start)
            b[1] = min(b[1], y)
            b[2] = max(b[2], end + 1)
            b[3] = max(b[3], y + 1)
            b[4] += area

    boxes = [(b[0], b[1], b[2], b[3]) for b in stats.values() if b[4] >= min_area]
    if not boxes:
        return []
    avg_h = max(1.0, sum(b[3] - b[1] for b in boxes) / len(boxes))
    boxes.sort(key=lambda b: (round(b[1] / (avg_h * 0.6)), b[0]))
    return boxes


def _bleed_transparent_rgb(im: Image.Image, radius: int = 2) -> Image.Image:
    """Propagate pure foreground RGB outward into adjacent alpha=0 pixels to prevent bilinear sampling halos."""
    rgba = im.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()
    # Track pixels that have valid foreground color (alpha >= 16)
    valid = [[px[x, y][3] >= 16 for x in range(w)] for y in range(h)]
    out_rgb: list[list[tuple[int, int, int] | None]] = [
        [px[x, y][:3] if valid[y][x] else None for x in range(w)] for y in range(h)
    ]
    for _ in range(max(1, radius)):
        next_rgb = [row[:] for row in out_rgb]
        for y in range(h):
            for x in range(w):
                if out_rgb[y][x] is not None:
                    continue
                rs = gs = bs = cnt = 0
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if dx == 0 and dy == 0:
                            continue
                        nx, ny = x + dx, y + dy
                        if 0 <= nx < w and 0 <= ny < h and out_rgb[ny][nx] is not None:
                            nr, ng, nb = out_rgb[ny][nx]  # type: ignore[misc]
                            rs += nr
                            gs += ng
                            bs += nb
                            cnt += 1
                if cnt > 0:
                    next_rgb[y][x] = (rs // cnt, gs // cnt, bs // cnt)
        out_rgb = next_rgb
    res = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rpx = res.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0 and out_rgb[y][x] is not None:
                br, bg, bb = out_rgb[y][x]  # type: ignore[misc]
                rpx[x, y] = (br, bg, bb, 0)
            else:
                rpx[x, y] = (r, g, b, a)
    return res


def _matte_with_pymatting(
    rgba: Image.Image,
    bg_tolerance: int = 22,
) -> Image.Image:
    """Closed-Form Alpha Matting (estimate_alpha_cf) + Multi-Level Foreground Decontamination (pymatting)."""
    import numpy as np  # type: ignore
    from pymatting.alpha.estimate_alpha_cf import estimate_alpha_cf  # type: ignore
    from pymatting.foreground.estimate_foreground_ml import estimate_foreground_ml  # type: ignore
    from scipy.ndimage import distance_transform_edt  # type: ignore

    im = rgba.convert("RGBA")
    w, h = im.size
    px = im.load()
    bg_r, bg_g, bg_b = _sample_border_rgb(im)

    def rgb_dist(r: int, g: int, b: int) -> float:
        return math.sqrt((r - bg_r) ** 2 + (g - bg_g) ** 2 + (b - bg_b) ** 2)

    ext_thresh = max(18.0, bg_tolerance * 1.5)
    hole_thresh = max(14.0, bg_tolerance * 1.25)

    # Pass 1: Exterior BFS
    visited = [[False] * w for _ in range(h)]
    bg_mask = [[False] * w for _ in range(h)]
    q: deque[tuple[int, int]] = deque()
    for x in range(w):
        for y in (0, h - 1):
            r, g, b, a = px[x, y]
            if a == 0 or rgb_dist(r, g, b) <= ext_thresh:
                visited[y][x] = True
                bg_mask[y][x] = True
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if not visited[y][x]:
                r, g, b, a = px[x, y]
                if a == 0 or rgb_dist(r, g, b) <= ext_thresh:
                    visited[y][x] = True
                    bg_mask[y][x] = True
                    q.append((x, y))
    while q:
        cx, cy = q.popleft()
        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if 0 <= nx < w and 0 <= ny < h and not visited[ny][nx]:
                r, g, b, a = px[nx, ny]
                if a == 0 or rgb_dist(r, g, b) <= ext_thresh:
                    visited[ny][nx] = True
                    bg_mask[ny][nx] = True
                    q.append((nx, ny))

    # Pass 2: Enclosed interior hole detection
    min_hole_area = max(6, (w * h) // 16000)
    for sy in range(1, h - 1):
        for sx in range(1, w - 1):
            if visited[sy][sx]:
                continue
            r, g, b, a = px[sx, sy]
            if a > 0 and rgb_dist(r, g, b) > hole_thresh:
                continue
            comp: list[tuple[int, int]] = []
            dist_sum = 0.0
            hq: deque[tuple[int, int]] = deque([(sx, sy)])
            visited[sy][sx] = True
            while hq:
                cx, cy = hq.popleft()
                comp.append((cx, cy))
                cr, cg, cb, ca = px[cx, cy]
                dist_sum += 0.0 if ca == 0 else rgb_dist(cr, cg, cb)
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < w and 0 <= ny < h and not visited[ny][nx]:
                        nr, ng, nb, na = px[nx, ny]
                        if na == 0 or rgb_dist(nr, ng, nb) <= hole_thresh:
                            visited[ny][nx] = True
                            hq.append((nx, ny))
            if len(comp) >= min_hole_area and (dist_sum / len(comp)) < bg_tolerance * 0.95:
                for hx, hy in comp:
                    bg_mask[hy][hx] = True

    bg_np = np.array(bg_mask, dtype=bool)
    d_fg = distance_transform_edt(~bg_np)
    d_bg = distance_transform_edt(bg_np)
    in_band = max(3, round(min(w, h) / 180))
    out_band = 2
    trimap = np.where(d_fg > in_band, 1.0, np.where(d_bg > out_band, 0.0, 0.5)).astype(np.float64)

    rgb_f64 = np.asarray(im.convert("RGB"), dtype=np.float64) / 255.0
    alpha = estimate_alpha_cf(rgb_f64, trimap)
    alpha = np.where(alpha < 0.025, 0.0, np.where(alpha > 0.99, 1.0, alpha))
    fg_f64 = estimate_foreground_ml(rgb_f64, alpha)

    fg_u8 = np.clip(np.round(fg_f64 * 255.0), 0, 255).astype(np.uint8)
    alpha_u8 = np.clip(np.round(alpha * 255.0), 0, 255).astype(np.uint8)
    out = Image.fromarray(fg_u8, mode="RGB").convert("RGBA")
    out.putalpha(Image.fromarray(alpha_u8, mode="L"))
    return _bleed_transparent_rgb(out, radius=2)


def _matte_with_rembg(
    rgba: Image.Image,
    model_name: str = "isnet-general-use",
    bg_tolerance: int = 22,
) -> Image.Image:
    """Neural Alpha Matting via rembg + enclosed hole guard + pymatting foreground color decontamination."""
    from rembg import new_session, remove  # type: ignore

    im = rgba.convert("RGBA")
    w, h = im.size
    px = im.load()
    bg_r, bg_g, bg_b = _sample_border_rgb(im)

    if model_name not in _REMBG_SESSIONS:
        _REMBG_SESSIONS[model_name] = new_session(model_name)
    session = _REMBG_SESSIONS[model_name]

    matted_raw = remove(im.convert("RGB"), session=session, post_process_mask=True).convert("RGBA")
    a_rembg = matted_raw.getchannel("A")

    # Enclosed interior hole guard (guaranteed clean handle/ring openings)
    def rgb_dist(r: int, g: int, b: int) -> float:
        return math.sqrt((r - bg_r) ** 2 + (g - bg_g) ** 2 + (b - bg_b) ** 2)

    ext_thresh = max(18.0, bg_tolerance * 1.5)
    hole_thresh = max(14.0, bg_tolerance * 1.25)
    visited = [[False] * w for _ in range(h)]
    hole_mask_img = Image.new("L", (w, h), 255)
    hm_px = hole_mask_img.load()

    q: deque[tuple[int, int]] = deque()
    for x in range(w):
        for y in (0, h - 1):
            if rgb_dist(*px[x, y][:3]) <= ext_thresh:
                visited[y][x] = True
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if not visited[y][x] and rgb_dist(*px[x, y][:3]) <= ext_thresh:
                visited[y][x] = True
                q.append((x, y))
    while q:
        cx, cy = q.popleft()
        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if 0 <= nx < w and 0 <= ny < h and not visited[ny][nx] and rgb_dist(*px[nx, ny][:3]) <= ext_thresh:
                visited[ny][nx] = True
                q.append((nx, ny))

    min_hole_area = max(6, (w * h) // 16000)
    for sy in range(1, h - 1):
        for sx in range(1, w - 1):
            if visited[sy][sx] or rgb_dist(*px[sx, sy][:3]) > hole_thresh:
                continue
            comp: list[tuple[int, int]] = []
            dist_sum = 0.0
            hq: deque[tuple[int, int]] = deque([(sx, sy)])
            visited[sy][sx] = True
            while hq:
                cx, cy = hq.popleft()
                comp.append((cx, cy))
                dist_sum += rgb_dist(*px[cx, cy][:3])
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < w and 0 <= ny < h and not visited[ny][nx] and rgb_dist(*px[nx, ny][:3]) <= hole_thresh:
                        visited[ny][nx] = True
                        hq.append((nx, ny))
            if len(comp) >= min_hole_area and (dist_sum / len(comp)) < bg_tolerance * 0.95:
                for hx, hy in comp:
                    hm_px[hx, hy] = 0

    hole_mask_img = hole_mask_img.filter(ImageFilter.GaussianBlur(radius=1.2))
    hole_mask_img = hole_mask_img.point(lambda v: 0 if v <= 128 else (255 if v >= 220 else int((v - 128) / 92.0 * 255)))
    alpha_combined = ImageChops.darker(a_rembg, hole_mask_img)
    alpha_combined = alpha_combined.point(lambda v: 0 if v <= 4 else v)

    # True foreground color decontamination via pymatting when available
    try:
        import numpy as np  # type: ignore
        from pymatting.foreground.estimate_foreground_ml import estimate_foreground_ml  # type: ignore

        rgb_f64 = np.asarray(im.convert("RGB"), dtype=np.float64) / 255.0
        alpha_f64 = np.asarray(alpha_combined, dtype=np.float64) / 255.0
        fg_f64 = estimate_foreground_ml(rgb_f64, alpha_f64)
        fg_u8 = np.clip(np.round(fg_f64 * 255.0), 0, 255).astype(np.uint8)
        fg_im = Image.fromarray(fg_u8, mode="RGB").convert("RGBA")
        fg_im.putalpha(alpha_combined)
        return _bleed_transparent_rgb(fg_im, radius=2)
    except Exception:
        out = im.copy()
        out.putalpha(alpha_combined)
        return _bleed_transparent_rgb(out, radius=2)


def _matte_background_rgba(
    rgba: Image.Image,
    bg_tolerance: int = 24,
    feather_radius: float = 0.0,
) -> Image.Image:
    """Remove solid background using exterior BFS + interior hole detection + smooth-contour SDF alpha + deep-core RGB."""
    im = rgba.convert("RGBA")
    w, h = im.size
    px = im.load()
    bg_r, bg_g, bg_b = _sample_border_rgb(im)

    def rgb_dist(r: int, g: int, b: int) -> float:
        return math.sqrt((r - bg_r) ** 2 + (g - bg_g) ** 2 + (b - bg_b) ** 2)

    ext_thresh = max(20.0, bg_tolerance * 1.65)
    hole_thresh = max(16.0, bg_tolerance * 1.35)

    # Pass 1: Exterior BFS from all 4 edges
    visited = [[False] * w for _ in range(h)]
    bg_mask = [[False] * w for _ in range(h)]
    q: deque[tuple[int, int]] = deque()

    for x in range(w):
        for y in (0, h - 1):
            r, g, b, a = px[x, y]
            if a == 0 or rgb_dist(r, g, b) <= ext_thresh:
                visited[y][x] = True
                bg_mask[y][x] = True
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if not visited[y][x]:
                r, g, b, a = px[x, y]
                if a == 0 or rgb_dist(r, g, b) <= ext_thresh:
                    visited[y][x] = True
                    bg_mask[y][x] = True
                    q.append((x, y))

    while q:
        cx, cy = q.popleft()
        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if 0 <= nx < w and 0 <= ny < h and not visited[ny][nx]:
                r, g, b, a = px[nx, ny]
                if a == 0 or rgb_dist(r, g, b) <= ext_thresh:
                    visited[ny][nx] = True
                    bg_mask[ny][nx] = True
                    q.append((nx, ny))

    # Pass 2: Enclosed interior hole detection (e.g. trophy handles, gear holes, rings)
    for sy in range(1, h - 1):
        for sx in range(1, w - 1):
            if visited[sy][sx]:
                continue
            r, g, b, a = px[sx, sy]
            if a > 0 and rgb_dist(r, g, b) > hole_thresh:
                continue
            comp: list[tuple[int, int]] = []
            dist_sum = 0.0
            hq: deque[tuple[int, int]] = deque([(sx, sy)])
            visited[sy][sx] = True
            while hq:
                cx, cy = hq.popleft()
                comp.append((cx, cy))
                cr, cg, cb, ca = px[cx, cy]
                dist_sum += 0.0 if ca == 0 else rgb_dist(cr, cg, cb)
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < w and 0 <= ny < h and not visited[ny][nx]:
                        nr, ng, nb, na = px[nx, ny]
                        if na == 0 or rgb_dist(nr, ng, nb) <= hole_thresh:
                            visited[ny][nx] = True
                            hq.append((nx, ny))
            if len(comp) >= 6 and (dist_sum / len(comp)) < bg_tolerance * 1.05:
                for hx, hy in comp:
                    bg_mask[hy][hx] = True

    # Pass 3: High-res smooth-contour SDF field & inward-shifted Hermite smoothstep
    fg_bin = Image.new("L", (w, h), 0)
    fb_px = fg_bin.load()
    for y in range(h):
        for x in range(w):
            if not bg_mask[y][x] and px[x, y][3] > 0:
                fb_px[x, y] = 255

    blur_r = max(1.0, min(2.6, min(w, h) / 180.0))
    sdf_img = fg_bin.filter(ImageFilter.GaussianBlur(radius=blur_r))
    sdf_px = sdf_img.load()

    lo, hi = 146.0, 226.0
    span = hi - lo
    alpha_map = [[0] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            s = sdf_px[x, y]
            if s <= lo:
                alpha_map[y][x] = 0
            elif s >= hi:
                alpha_map[y][x] = px[x, y][3]
            else:
                t = (s - lo) / span
                h_t = 3.0 * t * t - 2.0 * t * t * t
                alpha_map[y][x] = int(round(h_t * px[x, y][3]))

    # Pass 4: Deep-core pure foreground color propagation (strip outer ambient/JPEG halo)
    core_rgb: list[list[tuple[int, int, int] | None]] = [[None] * w for _ in range(h)]
    has_core = False
    for y in range(h):
        for x in range(w):
            if sdf_px[x, y] >= 246 and px[x, y][3] > 0:
                core_rgb[y][x] = px[x, y][:3]
                has_core = True

    if not has_core:
        for y in range(h):
            for x in range(w):
                if alpha_map[y][x] > 0:
                    core_rgb[y][x] = px[x, y][:3]

    for _ in range(6):
        next_rgb = [row[:] for row in core_rgb]
        changed = False
        for y in range(h):
            for x in range(w):
                if core_rgb[y][x] is not None:
                    continue
                rs = gs = bs = cnt = 0
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if dx == 0 and dy == 0:
                            continue
                        nx, ny = x + dx, y + dy
                        if 0 <= nx < w and 0 <= ny < h and core_rgb[ny][nx] is not None:
                            cr, cg, cb = core_rgb[ny][nx]  # type: ignore[misc]
                            rs += cr
                            gs += cg
                            bs += cb
                            cnt += 1
                if cnt > 0:
                    next_rgb[y][x] = (rs // cnt, gs // cnt, bs // cnt)
                    changed = True
        core_rgb = next_rgb
        if not changed:
            break

    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    opx = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b, _ = px[x, y]
            a_new = alpha_map[y][x]
            propagated = core_rgb[y][x]
            if a_new == 0:
                if propagated is not None:
                    opx[x, y] = (propagated[0], propagated[1], propagated[2], 0)
                else:
                    opx[x, y] = (0, 0, 0, 0)
            elif a_new < 245 and propagated is not None:
                opx[x, y] = (propagated[0], propagated[1], propagated[2], a_new)
            elif a_new <= 255 and propagated is not None:
                t = (a_new - 245) / 10.0
                nr = int(round(propagated[0] + (r - propagated[0]) * t))
                ng = int(round(propagated[1] + (g - propagated[1]) * t))
                nb = int(round(propagated[2] + (b - propagated[2]) * t))
                opx[x, y] = (nr, ng, nb, a_new)
            else:
                opx[x, y] = (r, g, b, a_new)

    if feather_radius > 0:
        rr, gg, bb, aa = out.split()
        aa = aa.filter(ImageFilter.GaussianBlur(feather_radius))
        out = Image.merge("RGBA", (rr, gg, bb, aa))
    return _bleed_transparent_rgb(out, radius=2)


def split_sprite_sheet(
    sheet_path: Path,
    out_dir: Path,
    mode: str = "auto",
    alpha_threshold: int = 8,
    bg_tolerance: int = 24,
    connect_gap: int = 2,
    min_area: int = 64,
    padding: int = 4,
    prefix: str = "element",
    names: list[str] | None = None,
    zip_path: Path | None = None,
) -> dict[str, Any]:
    """Split a sprite sheet into individual transparent PNGs and optional ZIP."""
    rgba = Image.open(sheet_path).convert("RGBA")
    alpha = rgba.getchannel("A")
    resolved_mode = mode
    if resolved_mode == "auto":
        min_a, _ = alpha.getextrema()
        resolved_mode = "alpha" if min_a < 255 else "background"

    if resolved_mode == "alpha":
        mask = alpha.point(lambda v: 255 if v > alpha_threshold else 0)
        clean_rgba = rgba.copy()
        clean_rgba.putalpha(ImageChops.multiply(alpha, mask))
    elif resolved_mode == "background":
        clean_rgba = _matte_background_rgba(rgba, bg_tolerance=bg_tolerance, feather_radius=0.5)
        mask = clean_rgba.getchannel("A").point(lambda v: 255 if v > alpha_threshold else 0)
    else:
        raise ValueError(f"Unsupported split mode: {mode}")

    if connect_gap > 0:
        detect_mask = mask.filter(ImageFilter.MaxFilter(connect_gap * 2 + 1))
    else:
        detect_mask = mask

    boxes = _connected_boxes(detect_mask, min_area=min_area)
    out_dir.mkdir(parents=True, exist_ok=True)

    items: list[dict[str, Any]] = []
    exported_files: list[Path] = []
    for idx, (x0, y0, x1, y1) in enumerate(boxes):
        crop = clean_rgba.crop((x0, y0, x1, y1))
        # Tighten to non-transparent pixels after dilation
        tight = crop.getbbox()
        if tight:
            crop = crop.crop(tight)
        cw, ch = crop.size
        canvas = Image.new("RGBA", (cw + padding * 2, ch + padding * 2), (0, 0, 0, 0))
        canvas.alpha_composite(crop, (padding, padding))

        stem = names[idx] if (names and idx < len(names)) else f"{prefix}-{idx + 1:02d}"
        out_file = out_dir / f"{stem}.png"
        canvas.save(out_file)
        exported_files.append(out_file)
        items.append({
            "name": stem,
            "file": out_file.name,
            "sourceBox": [x0, y0, x1 - x0, y1 - y0],
            "size": [canvas.width, canvas.height],
        })

    manifest = {
        "source": str(sheet_path),
        "mode": resolved_mode,
        "count": len(items),
        "items": items,
    }
    manifest_path = out_dir / "split-manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    exported_files.append(manifest_path)

    if zip_path is not None:
        zip_path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for f in exported_files:
                zf.write(f, arcname=f.name)

    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="UI Layout JSON v1.1 validator & renderer")
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Validate layout JSON schema, coordinates, drawOrder, and capsule zone")
    p_val.add_argument("layout", type=Path)
    p_val.add_argument("--capsule-width", type=float, default=222.0)
    p_val.add_argument("--capsule-height", type=float, default=160.0)
    p_val.add_argument("--no-capsule", action="store_true")
    p_val.add_argument("--tolerance", type=float, default=0.5)
    p_val.add_argument("--strict-warnings", action="store_true")
    p_val.add_argument("--has-bottom-ad", action="store_true")

    p_prev = sub.add_parser("preview", help="Render wireframe/greybox layout preview PNG")
    p_prev.add_argument("layout", type=Path)
    p_prev.add_argument("--out", type=Path, required=True)
    p_prev.add_argument("--capsule-width", type=float, default=222.0)
    p_prev.add_argument("--capsule-height", type=float, default=160.0)
    p_prev.add_argument("--no-capsule", action="store_true")

    p_asm = sub.add_parser("assemble", help="Composite real component assets and labels onto canvas")
    p_asm.add_argument("layout", type=Path)
    p_asm.add_argument("--out", type=Path, required=True)
    p_asm.add_argument("--base-dir", type=Path, default=Path("."))
    p_asm.add_argument("--allow-missing", action="store_true")

    p_pend = sub.add_parser("pending", help="List reusable existing assets vs pending missing assets")
    p_pend.add_argument("layout", type=Path)
    p_pend.add_argument("--base-dir", type=Path, default=Path("."))
    p_pend.add_argument("--json", action="store_true", dest="as_json")

    p_qa = sub.add_parser("qa", help="Verify actual PNG dimensions and alpha channels for all layout assets")
    p_qa.add_argument("layout", type=Path)
    p_qa.add_argument("--base-dir", type=Path, default=Path("."))
    p_qa.add_argument("--json", action="store_true", dest="as_json")
    p_qa.add_argument("--contact-sheet", type=Path, default=None, help="Output 1:1 Black/White/Green QA contact sheet PNG")

    p_atlas = sub.add_parser("atlas", help="Pack UI assets into a PNG atlas and export Cocos JSON manifest")
    p_atlas.add_argument("layout", type=Path)
    p_atlas.add_argument("--out-png", type=Path, required=True)
    p_atlas.add_argument("--out-json", type=Path, required=True)
    p_atlas.add_argument("--base-dir", type=Path, default=Path("."))
    p_atlas.add_argument("--max-width", type=int, default=2048)
    p_atlas.add_argument("--max-height", type=int, default=2048)
    p_atlas.add_argument("--padding", type=int, default=2)
    p_atlas.add_argument("--no-pot", action="store_true")
    p_atlas.add_argument("--include-background", action="store_true")

    p_split = sub.add_parser("split", help="Split a sprite sheet into transparent single-element PNGs")
    p_split.add_argument("sheet", type=Path)
    p_split.add_argument("--out-dir", type=Path, required=True)
    p_split.add_argument("--mode", choices=["auto", "alpha", "background"], default="auto")
    p_split.add_argument("--alpha-threshold", type=int, default=8)
    p_split.add_argument("--bg-tolerance", type=int, default=24)
    p_split.add_argument("--connect-gap", type=int, default=2)
    p_split.add_argument("--min-area", type=int, default=64)
    p_split.add_argument("--padding", type=int, default=4)
    p_split.add_argument("--prefix", default="element")
    p_split.add_argument("--names", default="")
    p_split.add_argument("--zip", type=Path, default=None, dest="zip_path")

    p_matte = sub.add_parser("matte", help="Remove solid background (with enclosed hole detection) and fit to target size")
    p_matte.add_argument("input_path", type=Path)
    p_matte.add_argument("--out", type=Path, required=True)
    p_matte.add_argument("--size", default="", help="Optional target WxH canvas size, e.g. 160x160")
    p_matte.add_argument("--padding", type=int, default=8)
    p_matte.add_argument("--bg-tolerance", type=int, default=24)
    p_matte.add_argument("--feather", type=float, default=0.0)
    p_matte.add_argument("--engine", choices=["auto", "pymatting", "rembg", "fallback"], default="auto")
    p_matte.add_argument("--model", default="isnet-general-use")

    args = parser.parse_args()
    if args.command == "matte":
        im = Image.open(args.input_path).convert("RGBA")
        engine = args.engine
        if engine == "auto":
            onnx_file = Path(os.environ.get("U2NET_HOME", "")) / f"{args.model}.onnx"
            has_rembg = False
            if onnx_file.is_file():
                try:
                    import rembg  # type: ignore # noqa: F401
                    has_rembg = True
                except ImportError:
                    has_rembg = False
            if has_rembg:
                engine = "rembg"
            else:
                try:
                    import pymatting  # type: ignore # noqa: F401
                    import scipy  # type: ignore # noqa: F401
                    engine = "pymatting"
                except ImportError:
                    engine = "fallback"

        if engine == "rembg":
            matted = _matte_with_rembg(im, model_name=args.model, bg_tolerance=args.bg_tolerance)
        elif engine == "pymatting":
            matted = _matte_with_pymatting(im, bg_tolerance=args.bg_tolerance)
        else:
            matted = _matte_background_rgba(im, bg_tolerance=args.bg_tolerance, feather_radius=args.feather)
        bbox = matted.getbbox()
        if bbox:
            matted = matted.crop(bbox)
        if args.size:
            tw_s, th_s = args.size.lower().split("x", 1)
            tw, th = int(tw_s), int(th_s)
            pad = max(0, args.padding)
            max_w, max_h = max(1, tw - pad * 2), max(1, th - pad * 2)
            scale = min(max_w / matted.width, max_h / matted.height)
            nw, nh = max(1, int(round(matted.width * scale))), max(1, int(round(matted.height * scale)))
            resized = matted.resize((nw, nh), Image.Resampling.BICUBIC)
            rr, gg, bb, aa = resized.split()
            aa = aa.point(lambda v: 0 if v <= 4 else v)
            resized = Image.merge("RGBA", (rr, gg, bb, aa))
            canvas = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
            canvas.alpha_composite(resized, ((tw - nw) // 2, (th - nh) // 2))
            matted = _bleed_transparent_rgb(canvas, radius=2)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        matted.save(args.out)
        print(f"Matted {args.input_path} -> {args.out} ({matted.width}x{matted.height})")
        return 0

    if args.command == "split":
        names_list = [n.strip() for n in args.names.split(",") if n.strip()] if args.names else None
        manifest = split_sprite_sheet(
            args.sheet,
            args.out_dir,
            mode=args.mode,
            alpha_threshold=args.alpha_threshold,
            bg_tolerance=args.bg_tolerance,
            connect_gap=args.connect_gap,
            min_area=args.min_area,
            padding=args.padding,
            prefix=args.prefix,
            names=names_list,
            zip_path=args.zip_path,
        )
        print(f"Split {manifest['count']} element(s) using mode '{manifest['mode']}' into {args.out_dir}")
        return 0

    with args.layout.open("r", encoding="utf-8-sig") as f:
        data = json.load(f)

    if args.command == "validate":
        errors, warnings, node_count, asset_count = validate_layout(
            data,
            capsule_width=args.capsule_width,
            capsule_height=args.capsule_height,
            check_capsule=not args.no_capsule,
            tolerance=args.tolerance,
            has_bottom_ad=args.has_bottom_ad,
        )
        print(f"Nodes: {node_count}, Assets: {asset_count}, Errors: {len(errors)}, Warnings: {len(warnings)}")
        for warn in warnings:
            print(f"  WARN:  {warn}")
        for err in errors:
            print(f"  ERROR: {err}")
        if errors or (args.strict_warnings and warnings):
            return 1
        return 0

    if args.command == "preview":
        render_preview(
            data,
            args.out,
            capsule_width=args.capsule_width,
            capsule_height=args.capsule_height,
            show_capsule=not args.no_capsule,
        )
        print(f"Preview written to {args.out}")
        return 0

    if args.command == "assemble":
        missing = assemble_layout(data, args.out, args.base_dir, allow_missing=args.allow_missing)
        if missing and not args.allow_missing:
            print(f"Missing {len(missing)} asset(s):")
            for m in sorted(set(missing)):
                print(f"  MISSING: {m}")
            return 1
        print(f"Assembled image written to {args.out}" + (f" (missing placeholders: {len(set(missing))})" if missing else ""))
        return 0

    if args.command == "pending":
        report = inspect_pending_assets(data, args.base_dir)
        if args.as_json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(f"Reusable: {len(report['reusable'])}, Pending: {len(report['pending'])}")
            for item in report["reusable"]:
                print(f"  [REUSE]   {item['assetId']} -> {item['path']} ({item['width']}x{item['height']})")
            for item in report["pending"]:
                s9 = " [slice9]" if item["hasSlice9"] else ""
                note = f" - {item['note']}" if item["note"] else ""
                print(f"  [PENDING] {item['assetId']} -> {item['path']} ({item['width']}x{item['height']}){s9}{note}")
        return 0

    if args.command == "qa":
        report = run_qa_checks(data, args.base_dir)
        if args.as_json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(f"Checked: {report['checked']}, Passed: {report['passed']}, Failed: {report['failed']}")
            for r in report["results"]:
                if not r["ok"]:
                    print(f"  FAIL {r['assetId']} ({r['path']}): {', '.join(r['issues'])}")
        if args.contact_sheet is not None:
            out_cs = render_qa_contact_sheet(data, args.base_dir, args.contact_sheet)
            print(f"QA contact sheet written to {out_cs}")
        return 1 if report["failed"] > 0 else 0

    if args.command == "atlas":
        manifest = build_cocos_atlas(
            data,
            args.base_dir,
            args.out_png,
            args.out_json,
            max_width=args.max_width,
            max_height=args.max_height,
            padding=args.padding,
            power_of_two=not args.no_pot,
            include_background=args.include_background,
        )
        print(f"Atlas {manifest['atlasSize'][0]}x{manifest['atlasSize'][1]} ({len(manifest['frames'])} frames) -> {args.out_png}, {args.out_json}")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
