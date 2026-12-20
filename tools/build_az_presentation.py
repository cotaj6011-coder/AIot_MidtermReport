"""Build the 18-slide 2020 A-Z SOP presentation for ParkLens."""
from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_DIR = ROOT / "final" / "evidence"
SCREENSHOT_OLD = ROOT / "docs" / "screenshots" / "final_20261213_genui.png"
SCREENSHOT_NEW = ROOT / "docs" / "screenshots" / "final_20261218_onetap_agent.png"
BUILD_DIR = ROOT / "final" / "presentation" / ".build" / "az_charts"
PUBLIC_OUT = ROOT / "final" / "presentation" / "deliverables" / "智慧停車AI_Agent_期末報告.pptx"
CLASS_OUT = ROOT / "final" / "presentation" / "現場報告" / "ParkLens_第7組_A2Z重整版.pptx"
CLASS_META_PATH = ROOT / "final" / "presentation" / "現場報告" / "class_meta.json"


def _load_class_meta() -> dict[str, object]:
    if CLASS_META_PATH.exists():
        return json.loads(CLASS_META_PATH.read_text(encoding="utf-8"))
    env_forbidden = [x.strip() for x in os.getenv("PARKLENS_FORBIDDEN_NAMES", "").split(",") if x.strip()]
    return {
        "forbidden_names": env_forbidden,
        "class_author": os.getenv("PARKLENS_CLASS_AUTHOR", "第 7 組"),
        "class_meta": os.getenv("PARKLENS_CLASS_META", "第 7 組｜2026 年 12 月（2020 A–Z SOP 修訂版）"),
    }

FONT_NAME = "Microsoft JhengHei"
MONO_FONT = "Consolas"

# ParkLens Palette
BG_CREAM = RGBColor(0xF8, 0xF8, 0xF3)
DARK_GREEN = RGBColor(0x12, 0x3F, 0x37)
TEAL_MID = RGBColor(0x1C, 0x5C, 0x50)
ORANGE = RGBColor(0xE6, 0x5F, 0x32)
GOLD = RGBColor(0xFF, 0xCB, 0x77)
GOLD_DARK = RGBColor(0x8A, 0x57, 0x15)
INK = RGBColor(0x18, 0x36, 0x30)
MUTED = RGBColor(0x5B, 0x6E, 0x68)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BORDER = RGBColor(0xD5, 0xDD, 0xD7)
SOFT_GREEN = RGBColor(0xE4, 0xF0, 0xEB)
SOFT_ORANGE = RGBColor(0xFF, 0xF1, 0xE9)
SOFT_BLUE = RGBColor(0xE7, 0xF1, 0xF6)
SOFT_GOLD = RGBColor(0xFF, 0xF7, 0xE4)
BLUE_ACCENT = RGBColor(0x24, 0x7B, 0xA0)
PILL_BG = RGBColor(0xEA, 0xEF, 0xEB)

SECTIONS = [
    "I. Intro",
    "II. Related Work",
    "III. Proposed Agent",
    "IV. Experiments",
    "V. Conclusion",
]


def _setup_matplotlib() -> None:
    plt.rcParams["font.sans-serif"] = ["Microsoft JhengHei", "Noto Sans TC", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.facecolor"] = "#FFFFFF"
    plt.rcParams["axes.facecolor"] = "#FAFBF9"


def generate_charts() -> dict[str, Path]:
    """Generate crisp 300 DPI Matplotlib figures directly from final/evidence files."""
    _setup_matplotlib()
    BUILD_DIR.mkdir(parents=True, exist_ok=True)

    topk_data = json.loads((EVIDENCE_DIR / "taichung_topk_comparison.json").read_text(encoding="utf-8"))["metrics"]
    nt_metrics: dict[str, dict[str, float]] = {}
    with (EVIDENCE_DIR / "new_taipei_metrics.csv").open(encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            if row["scope"] == "overall":
                nt_metrics[row["model"]] = {"mae": float(row["mae"]), "rmse": float(row["rmse"])}
    nt_strat: dict[tuple[str, str], float] = {}
    with (EVIDENCE_DIR / "new_taipei_stratified_metrics.csv").open(encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            if row["horizon_minutes"] == "30" and row["dimension"] == "by_absolute_change":
                nt_strat[(row["group"], row["model"])] = float(row["mae"])

    # 1. Taichung Top-1 chart
    p1 = BUILD_DIR / "chart_taichung_topk.png"
    fig, ax = plt.subplots(figsize=(6.4, 4.1), dpi=300)
    horizons = ["+30 分鐘後抵達\n(n=511 可判定)", "+60 分鐘後抵達\n(n=492 可判定)"]
    methods = [
        ("fixed_nearest", "固定最近距離", "#9AA8A3"),
        ("agent_without_prediction", "當下空位＋距離排序", "#247BA0"),
        ("agent_with_risk", "加入校準滿位風險排序", "#E65F32"),
    ]
    x = np.arange(len(horizons))
    width = 0.25
    for idx, (key, label, color) in enumerate(methods):
        vals = [
            topk_data[f"30/{key}/top1"]["success_rate_resolved"] * 100,
            topk_data[f"60/{key}/top1"]["success_rate_resolved"] * 100,
        ]
        bars = ax.bar(x + (idx - 1) * width, vals, width, label=label, color=color, edgecolor="none", zorder=3)
        for bar, val in zip(bars, vals):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                val + 0.7,
                f"{val:.2f}%",
                ha="center",
                va="bottom",
                fontsize=8.5,
                fontweight="bold",
                color="#183630",
            )
    ax.set_ylim(75, 103)
    ax.set_xticks(x)
    ax.set_xticklabels(horizons, fontsize=10, fontweight="bold", color="#183630")
    ax.set_ylabel("首選抵達有位率 (%)", fontsize=10, fontweight="bold", color="#183630")
    ax.set_title("臺中 5 目的地歷史查詢：首選（Top-1）有位率比較", fontsize=11.5, fontweight="bold", color="#123F37", pad=10)
    ax.grid(axis="y", linestyle="--", alpha=0.45, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="lower right", frameon=True, facecolor="#FFFFFF", edgecolor="#D5DDD7", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(p1, dpi=300)
    plt.close(fig)

    # 2. New Taipei 2-panel chart
    p2 = BUILD_DIR / "chart_new_taipei.png"
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.6, 4.1), dpi=300)
    order = [
        ("persistence", "沿用現值\nPersistence", "#123F37"),
        ("random_forest", "隨機森林\nRandom Forest", "#247BA0"),
        ("hist_gradient_boosting", "HistGB", "#6B8E85"),
        ("historical_mean", "歷史平均", "#B0B9B5"),
        ("historical_median", "歷史中位數", "#CBD2CF"),
    ]
    labels = [lbl for _, lbl, _ in order][::-1]
    maes = [nt_metrics[k]["mae"] for k, _, _ in order][::-1]
    colors = [c for _, _, c in order][::-1]
    bars = ax1.barh(labels, maes, color=colors, height=0.58, zorder=3)
    for bar, val in zip(bars, maes):
        ax1.text(val + 0.06, bar.get_y() + bar.get_height() / 2, f"{val:.3f}", va="center", fontsize=8.5, fontweight="bold", color="#183630")
    ax1.set_xlim(0, 3.25)
    ax1.set_xlabel("整體 MAE（車格）", fontsize=9.5, fontweight="bold", color="#183630")
    ax1.set_title("917 萬測試集整體誤差", fontsize=10.5, fontweight="bold", color="#123F37", pad=8)
    ax1.tick_params(axis="y", labelsize=8.5)
    ax1.grid(axis="x", linestyle="--", alpha=0.45, zorder=0)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    groups = ["0\n(85.4%)", "1", "2-4", "5+"]
    raw_groups = ["0", "1", "2-4", "5+"]
    xg = np.arange(len(groups))
    p_vals = [nt_strat[(g, "persistence")] for g in raw_groups]
    rf_vals = [nt_strat[(g, "random_forest")] for g in raw_groups]
    w = 0.34
    b1 = ax2.bar(xg - w / 2, p_vals, w, label="Persistence", color="#123F37", zorder=3)
    b2 = ax2.bar(xg + w / 2, rf_vals, w, label="Random Forest", color="#E65F32", zorder=3)
    for bar, val in zip(b1, p_vals):
        ax2.text(bar.get_x() + bar.get_width() / 2, val + 0.16, f"{val:.2f}", ha="center", fontsize=7.5, fontweight="bold", color="#123F37")
    for bar, val in zip(b2, rf_vals):
        ax2.text(bar.get_x() + bar.get_width() / 2, val + 0.16, f"{val:.2f}", ha="center", fontsize=7.5, fontweight="bold", color="#B83C14")
    ax2.set_ylim(0, 9.4)
    ax2.set_xticks(xg)
    ax2.set_xticklabels(groups, fontsize=8.5, fontweight="bold", color="#183630")
    ax2.set_xlabel("+30 分鐘實際變動格數", fontsize=9.5, fontweight="bold", color="#183630")
    ax2.set_title("依變動幅度分層 MAE", fontsize=10.5, fontweight="bold", color="#123F37", pad=8)
    ax2.grid(axis="y", linestyle="--", alpha=0.45, zorder=0)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(loc="upper left", frameon=True, facecolor="#FFFFFF", edgecolor="#D5DDD7", fontsize=8)
    fig.tight_layout()
    fig.savefig(p2, dpi=300)
    plt.close(fig)

    # 3. Implicit feedback prototype ranking adaptation chart
    p3 = BUILD_DIR / "chart_implicit_feedback.png"
    fig, ax = plt.subplots(figsize=(6.4, 4.1), dpi=300)
    # Exact formula from rank_information_candidate for 0.8 km radius:
    # NEAR_FEW: d=0.11 km -> prox = 1 - 0.11/0.8 = 0.8625, avail = 1/10 = 0.10
    # MID_MANY: d=0.44 km -> prox = 1 - 0.44/0.8 = 0.4500, avail = 10/10 = 1.00
    biases = [
        ("偏好距離較近\n(closer 85/15)", 0.85, 0.15),
        ("均衡預設\n(balanced 70/30)", 0.70, 0.30),
        ("偏好空位多\n(more_spaces 50/50)", 0.50, 0.50),
    ]
    near_scores = [round(wp * 0.8625 + wa * 0.10, 3) for _, wp, wa in biases]
    many_scores = [round(wp * 0.4500 + wa * 1.00, 3) for _, wp, wa in biases]
    xb = np.arange(len(biases))
    wb = 0.33
    b_near = ax.bar(xb - wb / 2, near_scores, wb, label="近距少位路段 (0.11 km · 1/10 格)", color="#247BA0", zorder=3)
    b_many = ax.bar(xb + wb / 2, many_scores, wb, label="稍遠多位路段 (0.44 km · 10/10 格)", color="#E65F32", zorder=3)
    for bar, val in zip(b_near, near_scores):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 0.018, f"{val:.3f}", ha="center", fontsize=8.5, fontweight="bold", color="#1A5772")
    for bar, val in zip(b_many, many_scores):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 0.018, f"{val:.3f}", ha="center", fontsize=8.5, fontweight="bold", color="#B83C14")
    ax.set_ylim(0, 0.94)
    ax.set_xticks(xb)
    ax.set_xticklabels([lbl for lbl, _, _ in biases], fontsize=9, fontweight="bold", color="#183630")
    ax.set_ylabel("Agent 排序綜合分數（越高越優先）", fontsize=9.5, fontweight="bold", color="#183630")
    ax.set_title("隱性回饋推論偏好後之排序切換（硬性步行上限 0.8 km 內）", fontsize=10.5, fontweight="bold", color="#123F37", pad=10)
    ax.text(
        1.0,
        0.85,
        "硬性規則紅線：超出 0.8 km 之多空位場站（如 1.5 km 滿位場）在排序前已 100% 排除",
        ha="center",
        va="center",
        fontsize=8.2,
        color="#8A3B22",
        fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#FFF1E9", edgecolor="#E65F32"),
    )
    ax.grid(axis="y", linestyle="--", alpha=0.45, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="lower left", frameon=True, facecolor="#FFFFFF", edgecolor="#D5DDD7", fontsize=8.2)
    fig.tight_layout()
    fig.savefig(p3, dpi=300)
    plt.close(fig)

    return {"taichung_topk": p1, "new_taipei": p2, "implicit_feedback": p3}


def _set_slide_bg(slide, color: RGBColor = BG_CREAM) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_rect(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    fill_color: RGBColor | None = WHITE,
    line_color: RGBColor | None = BORDER,
    line_pt: float = 1.0,
    rounded: bool = True,
):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded:
        try:
            shape.adjustments[0] = 0.04
        except Exception:
            pass
    if fill_color is not None:
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill_color
    else:
        shape.fill.background()
    if line_color is not None:
        shape.line.color.rgb = line_color
        shape.line.width = Pt(line_pt)
    else:
        shape.line.fill.background()
    return shape


def _add_textbox(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str = "",
    font_size: float = 12,
    bold: bool = False,
    color: RGBColor = INK,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
    font_name: str = FONT_NAME,
    line_spacing: float = 1.18,
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    if text:
        p = tf.paragraphs[0]
        p.text = text
        p.alignment = align
        p.line_spacing = line_spacing
        p.font.name = font_name
        p.font.size = Pt(font_size)
        p.font.bold = bold
        p.font.color.rgb = color
    return box


def _add_bullets(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    items: list[tuple[str, str]],
    font_size: float = 11.5,
    lead_color: RGBColor = DARK_GREEN,
    body_color: RGBColor = INK,
    space_after: float = 6,
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.16
        if lead:
            r1 = p.add_run()
            r1.text = lead
            r1.font.name = FONT_NAME
            r1.font.size = Pt(font_size)
            r1.font.bold = True
            r1.font.color.rgb = lead_color
        r2 = p.add_run()
        r2.text = body
        r2.font.name = FONT_NAME
        r2.font.size = Pt(font_size)
        r2.font.bold = False
        r2.font.color.rgb = body_color
    return box


def _add_card(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str = "",
    title_color: RGBColor = DARK_GREEN,
    fill: RGBColor = WHITE,
    border: RGBColor = BORDER,
    accent_top: RGBColor | None = None,
    accent_left: RGBColor | None = None,
    title_size: float = 13.5,
):
    _add_rect(slide, x, y, w, h, fill_color=fill, line_color=border, line_pt=1.0, rounded=True)
    if accent_top is not None:
        _add_rect(slide, x + 0.08, y, w - 0.16, 0.06, fill_color=accent_top, line_color=None, rounded=False)
    if accent_left is not None:
        _add_rect(slide, x, y + 0.08, 0.07, h - 0.16, fill_color=accent_left, line_color=None, rounded=False)
    if title:
        tx = x + (0.18 if accent_left else 0.14)
        ty = y + (0.14 if accent_top else 0.10)
        _add_textbox(slide, tx, ty, w - 0.28, 0.34, title, font_size=title_size, bold=True, color=title_color)


def _add_chrome(
    slide,
    active_section: int,
    az_label: str,
    title: str,
    subtitle: str,
    source: str,
    page_num: int,
    total_pages: int = 18,
) -> None:
    _set_slide_bg(slide, BG_CREAM)
    # 5-step section wayfinding pills
    x_cursor = 0.55
    for idx, label in enumerate(SECTIONS):
        pw = 1.48 if idx != 2 else 1.78
        is_active = idx == active_section
        pill = _add_rect(
            slide,
            x_cursor,
            0.18,
            pw,
            0.29,
            fill_color=DARK_GREEN if is_active else PILL_BG,
            line_color=DARK_GREEN if is_active else BORDER,
            line_pt=0.75,
            rounded=True,
        )
        tf = pill.text_frame
        tf.word_wrap = False
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.text = label
        p.alignment = PP_ALIGN.CENTER
        p.font.name = FONT_NAME
        p.font.size = Pt(8.5)
        p.font.bold = is_active
        p.font.color.rgb = WHITE if is_active else MUTED
        x_cursor += pw + 0.08

    # Right A-Z SOP tag
    az_pill = _add_rect(slide, 8.95, 0.18, 3.83, 0.29, fill_color=SOFT_ORANGE, line_color=ORANGE, line_pt=0.75, rounded=True)
    tf = az_pill.text_frame
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.text = az_label
    p.alignment = PP_ALIGN.CENTER
    p.font.name = FONT_NAME
    p.font.size = Pt(8.8)
    p.font.bold = True
    p.font.color.rgb = ORANGE

    _add_textbox(slide, 0.55, 0.54, 12.23, 0.44, title, font_size=22, bold=True, color=DARK_GREEN)
    _add_textbox(slide, 0.55, 0.99, 12.23, 0.34, subtitle, font_size=11.5, bold=False, color=MUTED)
    _add_rect(slide, 0.55, 1.37, 12.23, 0.02, fill_color=BORDER, line_color=None, rounded=False)

    # Footer
    _add_rect(slide, 0.55, 6.98, 12.23, 0.015, fill_color=BORDER, line_color=None, rounded=False)
    _add_textbox(slide, 0.55, 7.04, 11.1, 0.28, f"資料來源：{source}", font_size=8.5, color=MUTED)
    _add_textbox(slide, 11.78, 7.04, 1.0, 0.28, f"{page_num} / {total_pages}", font_size=9, bold=True, color=DARK_GREEN, align=PP_ALIGN.RIGHT)


def _add_table(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float],
    font_size: float = 9.5,
    header_size: float = 10,
):
    table_shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(x), Inches(y), Inches(w), Inches(h))
    table = table_shape.table
    for ci, cw in enumerate(col_widths):
        table.columns[ci].width = Inches(cw)

    for ci, htext in enumerate(headers):
        cell = table.cell(0, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = DARK_GREEN
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.text = htext
        p.font.name = FONT_NAME
        p.font.size = Pt(header_size)
        p.font.bold = True
        p.font.color.rgb = WHITE

    for ri, rdata in enumerate(rows, start=1):
        bg = WHITE if ri % 2 == 1 else RGBColor(0xF3, 0xF6, 0xF3)
        for ci, val in enumerate(rdata):
            cell = table.cell(ri, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.06)
            cell.margin_right = Inches(0.06)
            cell.margin_top = Inches(0.03)
            cell.margin_bottom = Inches(0.03)
            p = cell.text_frame.paragraphs[0]
            p.text = val
            p.line_spacing = 1.12
            p.font.name = FONT_NAME
            p.font.size = Pt(font_size)
            p.font.bold = ci == 0
            p.font.color.rgb = DARK_GREEN if ci == 0 else INK
    return table_shape


def _set_notes(slide, text: str) -> None:
    notes_slide = slide.notes_slide
    notes_slide.notes_text_frame.text = text


def build_deck(output_path: Path, charts: dict[str, Path], include_names: bool) -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    class_meta = _load_class_meta()
    if not include_names:
        prs.core_properties.author = "ParkLens Team 7"
        prs.core_properties.title = "ParkLens 智慧停車 AI Agent 期末報告"
    else:
        prs.core_properties.author = str(class_meta.get("class_author", "第 7 組"))
        prs.core_properties.title = "ParkLens 智慧停車 AI Agent 期末報告（2020 A-Z SOP 重整版）"

    # P01: Cover / Abstract Hook
    s = prs.slides.add_slide(blank)
    _set_slide_bg(s, DARK_GREEN)
    _add_rect(s, 0.0, 0.0, 13.333, 0.14, fill_color=ORANGE, line_color=None, rounded=False)
    _add_rect(s, 0.72, 0.72, 3.6, 0.34, fill_color=TEAL_MID, line_color=GOLD, line_pt=1.0, rounded=True)
    _add_textbox(s, 0.72, 0.74, 3.6, 0.30, "物聯網應用與資料分析｜第 7 組期末報告", font_size=10.5, bold=True, color=GOLD, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    _add_textbox(s, 0.72, 1.38, 11.8, 0.88, "ParkLens｜智慧停車 AI Agent", font_size=38, bold=True, color=WHITE)
    _add_textbox(s, 0.72, 2.30, 11.8, 0.56, "一鍵停車互動 × 抵達風險校準 × 隱性回饋滿意度閉環", font_size=20, bold=True, color=GOLD)
    _add_textbox(
        s,
        0.72,
        2.96,
        11.2,
        0.72,
        "針對「現在有位 ≠ 抵達時有位」與傳統停車 App 填表繁瑣之痛點，打造能一鍵查詢、極簡追問、遇滿位保留條件改選，並從使用行為衡量模型滿意度的領域 AI Agent。",
        font_size=13.5,
        color=RGBColor(0xDC, 0xE7, 0xE2),
    )
    badges = [
        ("96.28%", "臺中 +30m 首選有位率", "較僅看距離 84.34% 提升，且 ECE < 0.006"),
        ("6,155 萬筆", "雙城開放資料與基準實證", "臺中 122 萬筆校準＋新北 917 萬筆測試集"),
        ("86 項全過", "前後端自動化測試驗證", "75 項後端 unittest + 11 項前端 Vitest"),
    ]
    for idx, (num, head, sub) in enumerate(badges):
        bx = 0.72 + idx * 4.02
        _add_rect(s, bx, 4.02, 3.80, 1.52, fill_color=TEAL_MID, line_color=RGBColor(0x3D, 0x7A, 0x6E), line_pt=1.0, rounded=True)
        _add_textbox(s, bx + 0.18, 4.14, 3.44, 0.48, num, font_size=26, bold=True, color=GOLD)
        _add_textbox(s, bx + 0.18, 4.65, 3.44, 0.30, head, font_size=12.5, bold=True, color=WHITE)
        _add_textbox(s, bx + 0.18, 4.98, 3.44, 0.44, sub, font_size=10, color=RGBColor(0xCA, 0xDC, 0xD5))

    meta_text = (
        str(class_meta.get("class_meta", "第 7 組｜2026 年 12 月（2020 A–Z SOP 修訂版）"))
        if include_names
        else "第 7 組期末專題｜臺中與新北公開停車研究實證（2020 A–Z SOP 簡報架構）"
    )
    _add_textbox(s, 0.72, 6.28, 11.8, 0.42, meta_text, font_size=12, bold=True, color=RGBColor(0xD8, 0xE5, 0xDF))
    if include_names:
        _set_notes(s, "大家好，我們是第 7 組。依老師建議，我們把系統從原本像 App 的表單介面重構成一鍵停車＋極簡追問＋隱性回饋 AI Agent，並依 A–Z 架構重整這份 18 頁報告。")

    # P02: I. Intro - Pain Points
    s = prs.slides.add_slide(blank)
    _add_chrome(
        s,
        0,
        "I. Introduction · A–C / G–H",
        "研究動機與三大真實痛點",
        "現有系統只告訴你「現在有位」且要填一堆表單，卻在抵達時滿位或遇滿無解。",
        "臺中市政府開放資料平臺（158166 / 83931）與本專題 2026-12-13 實測案例",
        2,
    )
    pains = [
        ("1. 移動時間差（Time-of-Arrival Gap）", "出發當下看有空位，開到現場可能已滿位；決策目標應對齊未來 +30 / +60 分鐘抵達時刻，而非只看現在。", ORANGE),
        ("2. 開放資料缺口與幻覺風險", "臺中路邊缺官方更新時間（UNVERIFIED），路外僅有 RGB 燈號；一般系統若直接猜車位數或把過期資料當即時，極易誤導駕駛。", BLUE_ACCENT),
        ("3. 傳統停車 App 互動門檻過高", "開頁就要填半徑、步行、車種、預算等多個欄位，且推薦首選若現場已滿，無法保留原條件自主改推下一個。", DARK_GREEN),
    ]
    for idx, (pt, pb, col) in enumerate(pains):
        py = 1.56 + idx * 1.72
        _add_card(s, 0.55, py, 7.15, 1.54, title=pt, title_color=col, accent_left=col)
        _add_textbox(s, 0.74, py + 0.48, 6.80, 0.96, pb, font_size=11.5)

    _add_card(s, 7.95, 1.56, 4.83, 5.00, title="實例對照：臺中市政府周邊", title_color=DARK_GREEN, fill=SOFT_GREEN, accent_top=ORANGE)
    _add_textbox(s, 8.15, 2.02, 4.43, 0.60, "兩路段距離只差約 20 公尺，\n30 分鐘後的滿位風險卻相差 10.9 個百分點。", font_size=11.5, bold=True, color=INK)
    # Two comparison mini-boxes inside right card
    _add_rect(s, 8.18, 2.75, 4.37, 1.25, fill_color=WHITE, line_color=BORDER)
    _add_textbox(s, 8.34, 2.84, 2.7, 0.30, "較近路段 6457401", font_size=12, bold=True, color=MUTED)
    _add_textbox(s, 8.34, 3.16, 2.7, 0.68, "距離約 300 m\n傳統距離優先易推此處", font_size=10.5, color=INK)
    _add_textbox(s, 11.05, 2.95, 1.35, 0.75, "17.3%\n滿位風險", font_size=15, bold=True, color=ORANGE, align=PP_ALIGN.RIGHT)

    _add_rect(s, 8.18, 4.18, 4.37, 1.25, fill_color=WHITE, line_color=DARK_GREEN, line_pt=1.5)
    _add_textbox(s, 8.34, 4.27, 2.7, 0.30, "ParkLens 首選 6457501", font_size=12, bold=True, color=DARK_GREEN)
    _add_textbox(s, 8.34, 4.59, 2.7, 0.68, "距離約 320 m（只多走 20m）\n校準後風險顯著更低", font_size=10.5, color=INK)
    _add_textbox(s, 11.05, 4.38, 1.35, 0.75, "6.4%\n滿位風險", font_size=15, bold=True, color=DARK_GREEN, align=PP_ALIGN.RIGHT)

    _add_textbox(s, 8.15, 5.64, 4.43, 0.78, "註：滿位風險為 Isotonic 校準模型估計值（2026-12-13 查詢案例），搭配品質閘門防止無根據猜測。", font_size=9.5, color=MUTED)

    # P03: I. Intro - Gap, 3 Contributions (K), Organization (L)
    s = prs.slides.add_slide(blank)
    _add_chrome(
        s,
        0,
        "I. Introduction · I–L",
        "研究缺口、三大核心貢獻與簡報導覽",
        "把「資料品質檢查、抵達風險、低摩擦追問與隱性滿意度」串成同一趟停車決策流程。",
        "依 2020 A–Z SOP (J/K/L) 與本專題系統實作整理",
        3,
    )
    _add_card(s, 0.55, 1.54, 12.23, 0.96, fill=SOFT_ORANGE, border=ORANGE, accent_left=ORANGE)
    _add_textbox(s, 0.76, 1.62, 11.85, 0.30, "研究缺口（J. Judgement / Research Gap）", font_size=12, bold=True, color=ORANGE)
    _add_textbox(s, 0.76, 1.94, 11.85, 0.48, "既有研究偏重單點預測精準度，既有停車 App 則淪為多欄位靜態篩選器；兩者皆缺乏「在開放資料缺漏下仍能一鍵啟動、極簡追問、遇滿自主改選並從行為學習滿意度」的端到端代理機制。", font_size=11)

    contribs = [
        ("貢獻一：低摩擦防幻覺停車 Agent", [
            ("• 一鍵＋語音入口：", "收合 10 欄位表單，一鍵定位直推 1 首選＋1 備選。"),
            ("• 必要時才問一題：", "缺地名或無解時僅拋 1 題單選按鈕確認。"),
            ("• 滿位保留條件改選：", "回報已滿後排除該路段，不擅改預算／車格。"),
        ], DARK_GREEN),
        ("貢獻二：雙城獨立實證與風險校準", [
            ("• 臺中校準模型：", "122 萬筆訓練＋Isotonic 校準，ECE < 0.006。"),
            ("• Top-1 有位率提升：", "5 目的地 1,140 次查詢，+30m 達 96.28%。"),
            ("• 新北 917 萬筆基準：", "Purged Split 驗證低變動路段 Persistence 優勢。"),
        ], BLUE_ACCENT),
        ("貢獻三：隱性回饋模型滿意度閉環", [
            ("• 無問卷行為監測：", "從導航採納、跳過改選、滿位重規劃算滿意度。"),
            ("• 防偏差機制：", "排除系統自動預選，僅比較有取捨的點選。"),
            ("• 動態權重調整：", "本機微調距離 vs 空位權重，絕不破硬性限制。"),
        ], ORANGE),
    ]
    for idx, (ct, items, col) in enumerate(contribs):
        cx = 0.55 + idx * 4.15
        _add_card(s, cx, 2.70, 3.93, 2.95, title=ct, title_color=col, accent_top=col)
        _add_bullets(s, cx + 0.14, 3.22, 3.65, 2.30, items, font_size=10.5, lead_color=col, space_after=7)

    _add_card(s, 0.55, 5.84, 12.23, 0.94, fill=WHITE, border=DARK_GREEN)
    _add_textbox(s, 0.75, 5.92, 11.8, 0.28, "簡報導覽（L. Organization）", font_size=11, bold=True, color=DARK_GREEN)
    nav_boxes = [
        ("II. Related Work (P04–P05)", "5 篇關鍵研究比較與 SWOT"),
        ("III. Proposed Agent (P06–P11)", "架構、流程、一鍵/追問/隱性回饋與案例"),
        ("IV. Experiments (P12–P16)", "臺中、新北、消融與回饋原型驗證"),
        ("V. Conclusion (P17–P18)", "W–Z 結論、限制與專案交付"),
    ]
    for idx, (nh, nb) in enumerate(nav_boxes):
        nx = 0.75 + idx * 3.00
        _add_rect(s, nx, 6.23, 2.86, 0.46, fill_color=SOFT_GREEN, line_color=BORDER, line_pt=0.75)
        _add_textbox(s, nx + 0.08, 6.25, 2.70, 0.42, f"{nh}\n{nb}", font_size=8.5, bold=False, color=INK, line_spacing=1.08)

    # P04: II. Related Work - Article Summary Table (M-N)
    s = prs.slides.add_slide(blank)
    _add_chrome(
        s,
        1,
        "II. Related Work · M–N",
        "相關研究比較（Article Summary Table）",
        "同時涵蓋「停車預測／數位分身」與「隱性回饋／點擊偏差修正」，明確界定本組取捨。",
        "Cao et al. (2025), Nezhadettehad et al. (2025), Piccialli et al. (2025), Hu et al. (2008), Joachims et al. (2017)",
        4,
    )
    rw_headers = ["研究與主題", "核心方法", "優勢", "限制 / 導入成本", "ParkLens 的取捨"]
    rw_rows = [
        ["Cao et al. (2025)\n路邊空位預測", "注意力機制＋動態圖預測路邊空位，並模擬尋位時間影響", "能學習相鄰路段空間連動，連結預測誤差與找車位成本", "在臺中重建需完整路段拓樸關係與長期連續觀測", "採輕量決策樹＋Isotonic 校準，易追查風險如何改寫排序"],
        ["Nezhadettehad et al. (2025)\n不確定性估計", "以貝氏神經網路估計模型與資料雙重不確定性", "能辨識低信心預測，減少高雜訊誤判風險", "拒絕低信心預測時可涵蓋的推薦範圍會縮小", "以時效、故障與車格類型作可解釋硬性閘門，規則透明"],
        ["Piccialli et al. (2025)\n城市數位分身", "整合感測與停車管理資料建立城市級數位分身", "可推估區域需求並模擬管理政策成效", "需整合在地硬體設備與跨系統營運資料", "聚焦臺中開放資料支援單次駕駛決策與預算／步行檢查"],
        ["Hu et al. (2008)\n隱性回饋協同過濾", "依隱性行為可信度加權，透過矩陣分解學習偏好", "無需使用者逐項打分數即可累積偏好", "面臨冷啟動問題，且未點選的負向原因不明", "採單機規則統計近期有效取捨，零資料外洩且冷啟動門檻低"],
        ["Joachims et al. (2017)\n反事實點擊偏差", "依各排序位置被看見的機率加權修正點擊偏差", "能校正「排第一就較常被點」的位置偏差", "須先可靠估計各曝光位置的觀察機率模型", "先記錄曝光與名次並排除系統自動選中，發現並控制偏差"],
    ]
    _add_table(s, 0.55, 1.54, 12.23, 5.20, rw_headers, rw_rows, [2.05, 2.55, 2.35, 2.50, 2.78], font_size=9.2, header_size=10)

    # P05: II. Related Work - SWOT (O)
    s = prs.slides.add_slide(blank)
    _add_chrome(
        s,
        1,
        "II. Related Work · O (SWOT)",
        "現有方法 SWOT 歸納與 ParkLens 定位",
        "單靠預測模型或單靠表單 App 都無法解決真實駕駛的「品質缺漏＋遇滿改選＋個人滿意度」問題。",
        "依 2020 A–Z SOP (O. Organize) 歸納四類方法家族",
        5,
    )
    swot_headers = ["方法類別", "Strength 優勢", "Weakness 限制", "Opportunity 機會", "Threat 風險"]
    swot_rows = [
        ["傳統基準統計\n(Persistence / 歷史平均)", "透明、推論極快、低變動情境基準極強", "無法反應突發滿位與外部空間波動", "做為可信度對照基準，守住過度複雜化底線", "過期或疏漏輸入會讓沿用現值直接失效"],
        ["樹與時空深度模型\n(RF / GBDT / GNN)", "可捕捉非線性時間特徵與跨路段連動", "高度依賴長期乾淨序列與嚴格防洩漏", "針對大變動時段或風險機率進行校準排序", "未經目標時間清除易洩漏，整體 MAE 未必勝基準"],
        ["不確定性與校準\n(BNN / Isotonic)", "將分數校準為可解釋的滿位機率風險", "校準表現仍受限於樣本代表性與標籤覆蓋", "把滿位風險直接轉為推薦排序懲罰項", "未校準分數易被誤讀為真實機率造成誤信"],
        ["整合系統與 AI Agent\n(ParkLens 定位)", "串聯選源、閘門、任務記憶與互動追問", "若介面過於繁瑣會退化回一般查詢 App", "以一鍵＋單題追問＋隱性回饋形成決策閉環", "自動預選偏差或盲目放寬限制會傷害信任"],
    ]
    _add_table(s, 0.55, 1.54, 12.23, 4.30, swot_headers, swot_rows, [2.35, 2.45, 2.45, 2.48, 2.50], font_size=9.5, header_size=10)

    _add_card(s, 0.55, 6.00, 12.23, 0.78, fill=SOFT_GREEN, border=DARK_GREEN, accent_left=DARK_GREEN)
    _add_textbox(s, 0.78, 6.08, 11.8, 0.62, "ParkLens 階段定位（POC 概念驗證）：聚焦臺中核心熱點與公開資料，先驗證【資料品質閘門 × 校準抵達風險 × 一鍵追問改選 × 隱性滿意度閉環】技術可行性，奠定邁向 POS（服務驗證）與 POB（商轉驗證）之工程基礎。", font_size=11, bold=True, color=DARK_GREEN, valign=MSO_ANCHOR.MIDDLE)

    # P06: III. Proposed Scheme - 5-Module System Architecture (PA-PG)
    s = prs.slides.add_slide(blank)
    _add_chrome(
        s,
        2,
        "III. Proposed Scheme · PA–PG",
        "系統總架構：五大編號模組與回饋閉環",
        "嚴格模組化為 ≤5 個職責群組，打通「極簡輸入 → 品質把關 → 風險決策 → 隱性滿意度學習」。",
        "對應程式模組：web/frontend/src/、web/backend/app.py、src/agent/、src/services/、tools/",
        6,
    )
    # Top 4 modules horizontal pipeline + bottom module 5 feedback & data loop
    mods = [
        ("① 一鍵／極簡互動前端", "React + Leaflet\n• 一鍵找附近車位\n• 語音／NL 與單題追問\n• 1 首選＋1 備選決策卡\n• 進階 10 欄位預設收合", ORANGE),
        ("② 任務狀態與 Agent 核心", "FastAPI + TaichungAgent\n• 任務條件＆排除清單記憶\n• 遇滿保留條件自主 Replan\n• 無解試算單項最小調整\n• 完整決策 Trace 稽核", DARK_GREEN),
        ("③ 多源擷取與品質閘門", "可抽換 Connector + SQLite\n• POC：限速受控輪詢防限流\n• 商轉介面：預留 Push/MQTT\n• 失敗重試、過期與異常攔截\n• 嚴格區分 Observed / Unknown", BLUE_ACCENT),
        ("④ 風險校準與規則引擎", "Portable JSON + Domain\n• 決策樹＋Isotonic 校準\n• 0 格過濾／專用車格隔離\n• 官方費率與 Valhalla 步行\n• 動態偏好權重排序", TEAL_MID),
    ]
    for idx, (mt, mb, col) in enumerate(mods):
        mx = 0.55 + idx * 3.12
        _add_card(s, mx, 1.56, 2.86, 3.25, title=mt, title_color=col, accent_top=col, title_size=12.5)
        _add_textbox(s, mx + 0.14, 2.08, 2.58, 2.58, mb, font_size=10.5, line_spacing=1.28)
        if idx < 3:
            _add_textbox(s, mx + 2.86, 2.90, 0.26, 0.40, "→", font_size=18, bold=True, color=DARK_GREEN, align=PP_ALIGN.CENTER)

    # Module 5 bottom loop spanning width
    _add_card(s, 0.55, 5.10, 12.23, 1.62, title="⑤ 隱性回饋與 Agent 自進化閉環（Implicit Feedback × PDCA / Heartbeat QC）", title_color=ORANGE, fill=SOFT_ORANGE, border=ORANGE, accent_left=ORANGE, title_size=12.5)
    _add_textbox(
        s,
        0.78,
        5.54,
        11.80,
        1.05,
        "• 即時互動層（本機無個資）：監測【首選導航採納 / 跳過改選 / 回報已滿重規劃 / 快速重查】，累積 3 次有效取捨後自動調整偏好權重（closer 85/15 ｜ balanced 70/30 ｜ more_spaces 50/50），絕不突破步行與預算硬性紅線。\n• 品質巡檢演進層（PDCA / Heartbeat QC）：定期檢核資料新鮮度與滿意度漂移；當滿位重規劃率升高或校準誤差偏移時，觸發離線重訓、規則審計與 86 項測試回歸驗證。",
        font_size=10.3,
        line_spacing=1.20,
    )
    _add_textbox(s, 1.85, 4.79, 2.0, 0.32, "↑ 回傳偏好權重", font_size=9.5, bold=True, color=ORANGE, align=PP_ALIGN.CENTER)
    _add_textbox(s, 8.80, 4.79, 2.4, 0.32, "↓ 記錄曝光與主動選擇", font_size=9.5, bold=True, color=ORANGE, align=PP_ALIGN.CENTER)

    # P07: III. Proposed Scheme - Flowchart & Pseudocode (PH-PI)
    s = prs.slides.add_slide(blank)
    _add_chrome(
        s,
        2,
        "III. Proposed Scheme · PH–PI",
        "Agent 自主決策流程與核心演算法（Pseudocode）",
        "將「缺資訊才追問、失敗重試、品質把關、遇滿位保留條件重規劃」寫入可稽核控制流程。",
        "src/agent/taichung_mvp.py, src/agent/nl_parser.py, web/backend/app.py",
        7,
    )
    # Left Flowchart
    _add_card(s, 0.55, 1.54, 5.75, 5.24, title="Flowchart：有狀態停車決策流程", title_color=DARK_GREEN, accent_top=DARK_GREEN)
    flow_steps = [
        ("1. 接收一鍵定位或一句話指令", "未授權定位／缺地名 → 僅問 1 題熱點按鈕，不猜預設地點", SOFT_GREEN, DARK_GREEN),
        ("2. 載入任務記憶（原條件 ＋ 已排除清單）", "鎖定預算、車種、特殊車格、步行上限與偏好權重", WHITE, BORDER),
        ("3. 工具挑選、失敗重試與品質閘門", "路邊／路外擇源；逾時重試；攔截過期與無效快照", SOFT_BLUE, BLUE_ACCENT),
        ("4. 硬性過濾（含現在 0 格）與校準風險排序", "排除已滿路段＆0 格路段；算滿位風險與偏好分數", WHITE, BORDER),
        ("5. 輸出首選＋備選 or 單項最小追問", "有解推 1+1 並記曝光；無解試算單項調整問 1 題", SOFT_GOLD, GOLD_DARK),
        ("6. 使用者隱性行為回饋迴圈", "「這裡滿了」→ 加排除清單回 Step 2；「改選」→ 更新偏好", SOFT_ORANGE, ORANGE),
    ]
    for idx, (ft, fb, fbg, fbd) in enumerate(flow_steps):
        fy = 1.98 + idx * 0.78
        _add_rect(s, 0.76, fy, 5.33, 0.59, fill_color=fbg, line_color=fbd, line_pt=1.0)
        _add_textbox(s, 0.88, fy + 0.03, 5.10, 0.24, ft, font_size=10, bold=True, color=DARK_GREEN)
        _add_textbox(s, 0.88, fy + 0.28, 5.10, 0.26, fb, font_size=8.8, color=INK)
        if idx < len(flow_steps) - 1:
            _add_textbox(s, 3.25, fy + 0.58, 0.35, 0.20, "↓", font_size=9.5, bold=True, color=DARK_GREEN, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    # Right Pseudocode
    _add_card(s, 6.50, 1.54, 6.28, 5.24, title="Algorithm 1: Stateful Evidence-Aware Parking Agent", title_color=WHITE, fill=DARK_GREEN, border=DARK_GREEN)
    pseudo = (
        "Input : Query Q, ExcludedSet E, PreferenceBias B\n"
        "Output: Top-1 + Alt R, Followup F, AuditTrace T\n\n"
        "01: intent ← ParseAndValidate(Q)\n"
        "02: if MissingLocation(intent) then\n"
        "03:     return AskSingleQuestion(HOTSPOT_BUTTONS)\n"
        "04: snapshots ← FetchWithRetry(SelectTools(intent))\n"
        "05: valid ← QualityGate(snapshots, max_age, schema)\n"
        "06: if Empty(valid) then return AbstainForHumanReview()\n"
        "07: pool ← FilterHardRules(valid, intent, E, avail_now)\n"
        "08: if Empty(pool) then\n"
        "09:     F ← ProbeMinimalSingleRelaxation(valid, intent)\n"
        "10:     return (NoCandidate, F, T)\n"
        "11: ranked ← SortByRiskAndPreference(pool, predictor, B)\n"
        "12: return (ranked[0:2], FollowupTimeOrNone, T)"
    )
    _add_textbox(s, 6.68, 2.02, 5.92, 4.62, pseudo, font_size=10.5, color=RGBColor(0xEC, 0xF3, 0xEF), font_name=MONO_FONT, line_spacing=1.32)

    # P08: III. Proposed Scheme - Before vs After (PD / PJ)
    s = prs.slides.add_slide(blank)
    _add_chrome(
        s,
        2,
        "III. Proposed Scheme · PD / PJ",
        "設計亮點一：從「多欄位 App」轉為「一鍵停車＋極簡追問」",
        "收合 10 個手動表單，改由 Agent 主動帶出預設查詢、單題追問與保留條件換下一個。",
        "左圖：docs/screenshots/final_20261213_genui.png；右圖：docs/screenshots/final_20261218_onetap_agent.png",
        8,
    )
    # Before card
    _add_card(s, 0.55, 1.54, 5.95, 4.46, title="Before｜舊版像 App：開頁攤開 10 個條件欄位", title_color=MUTED, border=BORDER, accent_top=MUTED)
    s.shapes.add_picture(str(SCREENSHOT_OLD), Inches(0.72), Inches(2.04), width=Inches(5.61))
    # After card
    _add_card(s, 6.83, 1.54, 5.95, 4.46, title="After｜新版像 Agent：一鍵找車位＋隱性回饋＋收合表單", title_color=ORANGE, border=ORANGE, accent_top=ORANGE)
    s.shapes.add_picture(str(SCREENSHOT_NEW), Inches(7.00), Inches(2.04), width=Inches(5.61))

    # Bottom 3 contrast pills
    diffs = [
        ("0 手填欄位啟動", "定位授權後點「一鍵找附近車位」直接出首選＋備選；拒定位才問 1 題「要去哪裡附近？」"),
        ("無解只問 1 題單選", "例：高鐵路邊無解時只問「改看路外停車場」或「擴大到 1.5 公里」，不擅改其餘限制"),
        ("遇滿保留條件改選", "點「這裡滿了，換下一個」將首選加入排除清單，保留預算／車種／步行上限重算下一解"),
    ]
    for idx, (dt, db) in enumerate(diffs):
        dx = 0.55 + idx * 4.15
        _add_card(s, dx, 6.12, 3.93, 0.78, fill=SOFT_GREEN, border=DARK_GREEN)
        _add_textbox(s, dx + 0.12, 6.17, 3.70, 0.24, dt, font_size=10.5, bold=True, color=DARK_GREEN)
        _add_textbox(s, dx + 0.12, 6.41, 3.70, 0.44, db, font_size=8.6, color=INK, line_spacing=1.08)

    # P09: III. Proposed Scheme - Implicit Feedback (PF / PH)
    s = prs.slides.add_slide(blank)
    _add_chrome(
        s,
        2,
        "III. Proposed Scheme · PF / PH",
        "設計亮點二：透過隱性回饋了解使用者對模型的滿意度",
        "不必每次彈出滿意度問卷，直接從使用者原本就會做的點擊與改選行為量測模型表現並自我調整。",
        "web/frontend/src/lib/implicitFeedback.ts, ImplicitFeedbackPanel.tsx, src/domain_rules/taichung_ranking.py",
        9,
    )
    signals = [
        ("正向採納｜點擊首選「就停這裡（導航）」", "代表模型 Top-1 命中駕駛需求，計入首選採納率（Top-1 Acceptance）。", DARK_GREEN, SOFT_GREEN),
        ("偏好差異｜跳過首選、主動改選備選", "兩者同場曝光且存在取捨時，辨識使用者偏「距離較近」或「空位多／風險低」。", BLUE_ACCENT, SOFT_BLUE),
        ("負向不滿意｜按「這裡滿了，換下一個」", "代表首選不可停或預測／即時資訊落差，計入滿位重規劃率並觸發排他重算。", ORANGE, SOFT_ORANGE),
        ("弱負向訊號｜60 秒內無採納即快速重查", "曝光後未點擊任何選項即重查，輔助識別建議信心不足或位置偏差。", GOLD_DARK, SOFT_GOLD),
    ]
    for idx, (st, sb, sc, sbg) in enumerate(signals):
        sx = 0.55 if idx % 2 == 0 else 6.78
        sy = 1.56 if idx < 2 else 3.24
        _add_card(s, sx, sy, 6.00, 1.50, title=st, title_color=sc, fill=sbg, border=sc, accent_left=sc)
        _add_textbox(s, sx + 0.22, sy + 0.52, 5.60, 0.85, sb, font_size=11)

    _add_card(s, 0.55, 4.94, 12.23, 1.84, title="偏差防護、隱私邊界與 PDCA 自進化閉環（實作契約）", title_color=DARK_GREEN, fill=WHITE, border=DARK_GREEN)
    _add_bullets(
        s,
        0.74,
        5.38,
        11.85,
        1.30,
        [
            ("• 排除系統自動預選：", "查詢完成時畫面自動 focus #1 絕不計為使用者點擊；只計算手動主動點選與導航動作。"),
            ("• 只比較有效取捨：", "僅當同畫面一個選項較近、另一個空位較多／風險較低時才更新偏好票數，重複點擊去重不灌水。"),
            ("• 本機匿名＆硬性優先：", "僅存瀏覽器 localStorage 計數（不存座標、語音、原句），隨時可關閉或一鍵清除；偏好權重絕不突破步行／預算限制。"),
            ("• PDCA 巡檢觸發演進：", "當滿位重規劃率持續升高或校準誤差漂移時，作為離線重訓、門檻調整與 A/B 檢驗的客觀觸發訊號（Heartbeat QC）。"),
        ],
        font_size=10.1,
        space_after=4,
    )

    # P10: III. Proposed Scheme - Data Audit, Evidence Levels, Risk Model (PE / PF)
    s = prs.slides.add_slide(blank)
    _add_chrome(
        s,
        2,
        "III. Proposed Scheme · PE / PF",
        "資料稽核、四級防幻覺標示與抵達風險校準模型",
        "先誠實盤點政府開放資料能說到哪裡，再設計可解釋、不造假的風險預測介面。",
        "final/evidence/summary.json, taichung_training_report.json, src/services/taichung_prediction.py",
        10,
    )
    _add_card(s, 0.55, 1.54, 6.00, 5.24, title="開放資料稽核與四級證據標示", title_color=DARK_GREEN, accent_top=DARK_GREEN)
    ev_rows = [
        ["Observed\n(實測觀測)", "路邊車格剩餘數（361 路段 / 10,186 格）、路外 RGB 燈號、Valhalla 實際步行路線"],
        ["Estimated\n(政策／幾何估計)", "路邊公有基準 20 元/時（08:00–20:00）、Haversine 直線估算距離"],
        ["Unknown\n(誠實保留未知)", "路外燈號代碼 B 不推算車格數；兩來源皆缺官方更新時間（標註 UNVERIFIED）"],
        ["Experimental\n(研究模型預測)", "僅限一般汽車路邊車格之 +30 / +60 分鐘滿位機率；過期或跨期立即拒推"],
    ]
    _add_table(s, 0.75, 2.04, 5.60, 4.52, ["證據等級", "欄位對照與防幻覺原則"], ev_rows, [1.65, 3.95], font_size=9.5, header_size=10)

    _add_card(s, 6.78, 1.54, 6.00, 5.24, title="臺中獨立預測與 Isotonic 風險校準模型", title_color=BLUE_ACCENT, accent_top=BLUE_ACCENT)
    _add_bullets(
        s,
        6.98,
        2.06,
        5.60,
        4.48,
        [
            ("• 訓練資料規模：", "2026/11/10–12/05 共 1,227,836 筆路邊有效觀測（361 路段）。"),
            ("• 嚴格時間切分：", "60% 訓練 / 10% 校準 / 10% 驗證選門檻 / 20% 測試（清除跨期標籤 2,866 / 5,721 筆）。"),
            ("• 分離預測策略：", "剩餘格數在驗證集以 Persistence MAE 最低故不硬套樹模型；滿位機率由決策樹搭配保序迴歸（Isotonic Regression）校準。"),
            ("• 可攜與高校準度：", "匯出 200 KB 純 JSON 可攜模型，測試集 ECE 僅 0.0045 (+30m) 與 0.0056 (+60m)。"),
            ("• 誠實 POC 邊界：", "因連續觀測未滿 8 週且缺官方來源時間戳，明確標示 production_go = false（POC 概念驗證版，聚焦臺中核心熱點，不越級宣稱商轉）。"),
            ("• 資料擷取演進設計：", "政府開放資料採 REST 介面，POC 以「限速受控輪詢＋本地快取」降低負載；已由 Connector 介面解耦，商轉可銜接付費 Push/MQTT 推播。"),
        ],
        font_size=10.3,
        lead_color=BLUE_ACCENT,
        space_after=7,
    )

    # P11: III. Proposed Scheme - Jump to an Example & Live Demo Script (PJ)
    s = prs.slides.add_slide(blank)
    _add_chrome(
        s,
        2,
        "III. Proposed Scheme · PJ (Jump to Example)",
        "端到端實例演練與 3 分鐘 Live Demo 動線",
        "以一中街與高鐵臺中站真實快照實測「一鍵找位 → 遇滿改選 → 單題追問 → 隱性回饋」完整閉環。",
        "2026-12-18 固定快照離線實測（TestClient(app)）與本機 127.0.0.1:8008 互動流程",
        11,
    )
    demo_steps = [
        ("Step 1 (0:00–0:45)", "一鍵找附近（一中街情境）", "點「一鍵找附近車位」，Agent 啟動 require_available_now=True，自動跳過近距但剩 0 格路段，直接首推有空位的路段 0544401（剩 6 格）與備選，免填 10 個表單。", DARK_GREEN, SOFT_GREEN),
        ("Step 2 (0:45–1:30)", "遇滿保留條件改選", "點擊「這裡滿了，換下一個」，Agent 記憶排除 0544401 且保留全部原條件，主動改推 302m 外路段 0544402（剩 9 格），並於摘要清楚交代改推原因。", ORANGE, SOFT_ORANGE),
        ("Step 3 (1:30–2:15)", "條件無解只問一題（高鐵情境）", "查詢「高鐵臺中站路邊車位」1 km 內無解時，Agent 試算後只拋出一題單選：「要改看路外停車場，或擴大到 1.5 公里嗎？」點一顆按鈕即保留預算重查。", BLUE_ACCENT, SOFT_BLUE),
        ("Step 4 (2:15–3:00)", "隱性回饋與 Trace 稽核", "展示點擊「模擬偏多空位 (3次)」後，模型滿意度面板切換為 more_spaces (50/50) 並重新排序；展開決策 Trace 檢視品質閘門與每步依據。", TEAL_MID, WHITE),
    ]
    for idx, (st_t, st_h, st_b, col, bg) in enumerate(demo_steps):
        sx = 0.55 if idx % 2 == 0 else 6.78
        sy = 1.56 if idx < 2 else 4.24
        _add_card(s, sx, sy, 6.00, 2.46, fill=bg, border=col, accent_top=col)
        _add_rect(s, sx + 0.18, sy + 0.22, 1.85, 0.30, fill_color=col, line_color=None)
        _add_textbox(s, sx + 0.18, sy + 0.23, 1.85, 0.28, st_t, font_size=9.5, bold=True, color=WHITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        _add_textbox(s, sx + 2.15, sy + 0.20, 3.65, 0.34, st_h, font_size=13, bold=True, color=col)
        _add_textbox(s, sx + 0.18, sy + 0.70, 5.64, 1.60, st_b, font_size=11, line_spacing=1.24)

    # P12: IV. Experiments - Experimental Setup & Metrics (Q-S)
    s = prs.slides.add_slide(blank)
    _add_chrome(
        s,
        3,
        "IV. Experiments · Q–S",
        "實驗設計、雙城驗證範圍與評估指標",
        "兩座城市各自獨立驗證，不把新北模型直接套用至臺中；所有基準與時間切分皆事先鎖定。",
        "final/evidence/summary.json, taichung_topk_comparison.json, new_taipei_purged_training.json",
        12,
    )
    _add_card(s, 0.55, 1.54, 6.00, 3.55, title="軌道 A｜臺中：Agent 推薦與抵達風險驗證", title_color=DARK_GREEN, accent_top=DARK_GREEN)
    _add_bullets(
        s,
        0.74,
        2.06,
        5.62,
        2.85,
        [
            ("• 資料範圍：", "2026/11/10–12/05 路邊 1,227,836 筆（361 路段）＋路外 1,436 場站。"),
            ("• Top-k 回測：", "5 目的地 × 114 時間 × 2 時距，合計 1,140 次查詢（各 570 次）。"),
            ("• 代理真值：", "抵達後 0–10 分鐘內第一筆有效觀測（不含駕駛實際停入）。"),
            ("• 消融測試：", "5 種資料異常情境 × 4 種 Agent 策略 ＝ 20 組對照結果。"),
            ("• 評估指標 (Q)：", "Top-1/3/5 有位率、ECE、Brier、PR-AUC、異常攔截率。"),
        ],
        font_size=10.5,
        space_after=6,
    )

    _add_card(s, 6.78, 1.54, 6.00, 3.55, title="軌道 B｜新北：6,155 萬筆大規模純預測基準", title_color=BLUE_ACCENT, accent_top=BLUE_ACCENT)
    _add_bullets(
        s,
        6.98,
        2.06,
        5.62,
        2.85,
        [
            ("• 資料範圍：", "2025/05/02–2026/11/02，363 日檔共 61,550,068 筆原始觀測（2,144 路段）。"),
            ("• 缺失原則：", "30 分鐘網格有 53.25% 缺值，嚴格保留缺失，不補零不插值。"),
            ("• 共同測試集：", "Purged Time Split 60/20/20，合併 +30/+60m 共 9,178,935 筆測試。"),
            ("• 比較方法 (R)：", "Persistence、歷史平均/中位數、Random Forest、HistGB。"),
            ("• 評估指標 (Q)：", "整體 MAE / RMSE、Purged 重訓誤差與變動幅度分層誤差。"),
        ],
        font_size=10.5,
        lead_color=BLUE_ACCENT,
        space_after=6,
    )

    _add_card(s, 0.55, 5.26, 12.23, 1.52, title="嚴格防洩漏與實驗邊界（S. Setup & Hygiene）", title_color=ORANGE, fill=SOFT_ORANGE, border=ORANGE, accent_left=ORANGE)
    _add_textbox(
        s,
        0.78,
        5.68,
        11.80,
        0.96,
        "1. 特徵只使用預測截點 t 以前已知資訊（lag_30/60/1d/7d、rolling 統計與時間週期）。\n2. Target-Time Purge：清除跨越訓練／驗證／測試時間邊界的目標標籤（新北清除 4,966 訓練與 5,047 驗證筆數），確保零時間洩漏。\n3. 雙軌獨立宣稱：V2 一鍵／追問／隱性回饋先完成自動化功能與模擬驗證，不將離線模擬成效混稱為真實駕駛上線成效。",
        font_size=10.2,
        line_spacing=1.22,
    )

    # P13: IV. Experiments - Exp 1 Taichung Top-k (U-V)
    s = prs.slides.add_slide(blank)
    _add_chrome(
        s,
        3,
        "IV. Experiments · U–V",
        "實驗一（臺中）：風險校準顯著提升首選抵達有位率",
        "在 1,140 次歷史查詢中，把校準後的滿位風險納入排序，+30m 首選有位率由 84.34% 升至 96.28%。",
        "final/evidence/taichung_topk_comparison.json & taichung_training_report.json",
        13,
    )
    _add_card(s, 0.55, 1.54, 7.25, 5.24, fill=WHITE, border=BORDER)
    s.shapes.add_picture(str(charts["taichung_topk"]), Inches(0.68), Inches(1.74), width=Inches(6.98))

    _add_card(s, 8.00, 1.54, 4.78, 2.50, title="關鍵量化成效（同批可判定查詢比較）", title_color=DARK_GREEN, fill=SOFT_GREEN, accent_top=DARK_GREEN)
    _add_bullets(
        s,
        8.18,
        2.02,
        4.42,
        1.90,
        [
            ("• +30m 首選有位：", "距離排序 84.34% → 無風險 Agent 93.54% (478/511) → 風險排序 96.28% (492/511，多 14 次)。"),
            ("• +60m 首選有位：", "距離排序 85.77% → 無風險 Agent 91.87% (452/492) → 風險排序 95.73% (471/492，多 19 次)。"),
            ("• 最保守下界：", "若將未知樣本全計失敗，+30m 下界仍達 86.32%。"),
        ],
        font_size=10,
        space_after=6,
    )

    _add_card(s, 8.00, 4.22, 4.78, 2.56, title="機率校準品質與代理邊界", title_color=ORANGE, fill=WHITE, accent_top=ORANGE)
    _add_bullets(
        s,
        8.18,
        4.70,
        4.42,
        1.96,
        [
            ("• 校準誤差 (ECE)：", "+30m = 0.0045，+60m = 0.0056（PR-AUC 0.799 / 0.750，Full Recall ~0.79）。"),
            ("• 解讀邊界：", "有位率代表抵達後 0–10 分鐘路段仍有空位觀測，無法直接證明駕駛實際停入。"),
            ("• 缺值覆蓋：", "+30m 有 59 筆、+60m 有 78 筆因當下缺觀測列為未知，未強行補值。"),
        ],
        font_size=10,
        lead_color=ORANGE,
        space_after=6,
    )

    # P14: IV. Experiments - Exp 2 Ablation + V2 Upgrade Verification (T-V)
    s = prs.slides.add_slide(blank)
    _add_chrome(
        s,
        3,
        "IV. Experiments · T–V",
        "實驗二（臺中）：20 情境故障消融與 V2 Agent 實測驗收",
        "重試可從短暫異常救回候選，品質閘門能擋下過期舊資料，且 V2 改版通過全部一鍵／追問驗收案例。",
        "final/evidence/taichung_agent_ablations.json, tests/test_agent_v2_upgrade.py, web/frontend/src/App.test.tsx",
        14,
    )
    ab_headers = ["故障情境", "完整 Agent (預設)", "拿掉重試 (without_retry)", "快速失敗 (fixed_fail_fast)", "拿掉品質閘門 (without_gate)"]
    ab_rows = [
        ["健康雙源 (Healthy)", "ok · 2 候選", "ok · 2 候選", "ok · 2 候選", "ok · 2 候選"],
        ["路邊短暫失效 (Transient)", "ok · 重試救回 2 候選", "ok · 僅剩 1 候選", "failed · 0 候選", "ok · 2 候選"],
        ["路邊永久失效 (Permanent)", "ok · 降級改推路外 1 候選", "ok · 路外 1 候選", "failed · 0 候選", "ok · 1 候選"],
        ["路邊資料過期 (Stale)", "ok · 擋下過期，只推 1 路外", "ok · 只推 1 路外", "ok · 只推 1 路外", "誤推過期路邊 (stale=true)"],
        ["雙源全失效 (All Failed)", "human_review · 誠實拒推", "human_review · 誠實拒推", "failed · 無引導", "human_review · 誠實拒推"],
    ]
    _add_table(s, 0.55, 1.54, 12.23, 2.75, ab_headers, ab_rows, [2.75, 2.38, 2.38, 2.32, 2.40], font_size=9.5, header_size=9.8)

    v2_cards = [
        ("一中街 0 格首選修正", "舊版曾推 107m 剩 0 格路段；V2 啟用 require_available_now 後避開 0 格，首推路段 0544401（6 格），回報滿位改推 0544402（9 格）。", DARK_GREEN),
        ("高鐵站路邊無解單題追問", "1 km 路邊無解時不擅自放寬預算或車格，Agent 試算後主動拋出單題「改看路外停車場」或「擴大到 1.5 公里」。", BLUE_ACCENT),
        ("86 項自動化測試全數通過", "後端 75 項 unittest（含 V2 升級 5 項新測試）＋前端 11 項 Vitest（含一鍵、改選、單題追問、隱性回饋）全過。", ORANGE),
    ]
    for idx, (vt, vb, vc) in enumerate(v2_cards):
        vx = 0.55 + idx * 4.15
        _add_card(s, vx, 4.52, 3.93, 2.26, title=vt, title_color=vc, accent_top=vc)
        _add_textbox(s, vx + 0.14, 5.04, 3.65, 1.60, vb, font_size=10.5, line_spacing=1.22)

    # P15: IV. Experiments - Exp 3 New Taipei Benchmark (R, U-V)
    s = prs.slides.add_slide(blank)
    _add_chrome(
        s,
        3,
        "IV. Experiments · R / U–V",
        "實驗三（新北）：6,155 萬筆基準比較與變動幅度分層發現",
        "整體 MAE 由 Persistence 勝出（0.327 格），主因超過 80% 樣本零變化；但大變動時隨機森林明顯更準。",
        "final/evidence/new_taipei_metrics.csv, new_taipei_stratified_metrics.csv, new_taipei_purged_training.json",
        15,
    )
    _add_card(s, 0.55, 1.54, 8.20, 5.24, fill=WHITE, border=BORDER)
    s.shapes.add_picture(str(charts["new_taipei"]), Inches(0.65), Inches(1.78), width=Inches(8.00))

    _add_card(s, 8.92, 1.54, 3.86, 5.24, title="關鍵實驗判讀", title_color=DARK_GREEN, fill=SOFT_GREEN, accent_top=DARK_GREEN)
    _add_bullets(
        s,
        9.10,
        2.06,
        3.50,
        4.55,
        [
            ("• 整體 MAE vs RMSE：", "917 萬測試集中 Persistence MAE 0.327 最低（RF 0.403），但 RF RMSE 1.257 優於 Persistence 1.295（大誤差較少）。"),
            ("• 零變化主導現象：", "+30m 有 85.35%、+60m 有 80.75% 前後車格數相同，Persistence 誤差必為 0。"),
            ("• 大變動時 ML 勝出：", "+30m 變動 2–4 格時 RF MAE 2.331 < 2.498；5+ 格時 RF 7.381 < 8.065。"),
            ("• Purged 重訓一致：", "清除 10,013 筆跨期樣本抽樣重訓 4 模型後，驗證誤差排序不變，證明結論穩健。"),
        ],
        font_size=10.2,
        space_after=8,
    )

    # P16: IV. Experiments - Exp 4 Implicit Feedback Prototype Validation (T-V)
    s = prs.slides.add_slide(blank)
    _add_chrome(
        s,
        3,
        "IV. Experiments · T–V",
        "實驗四（原型驗證）：隱性回饋滿意度與偏好排序適應",
        "累計 3 次有效取捨點擊後，系統自動調整權重切換首選，同時嚴格守住硬性步行與預算紅線。",
        "tests/test_agent_v2_upgrade.py, web/frontend/src/App.test.tsx（功能與模擬驗證）",
        16,
    )
    _add_card(s, 0.55, 1.54, 7.25, 5.24, fill=WHITE, border=BORDER)
    s.shapes.add_picture(str(charts["implicit_feedback"]), Inches(0.68), Inches(1.74), width=Inches(6.98))

    _add_card(s, 8.00, 1.54, 4.78, 3.10, title="自動化測試與模擬驗證結果", title_color=DARK_GREEN, fill=WHITE, accent_top=DARK_GREEN)
    _add_bullets(
        s,
        8.18,
        2.02,
        4.42,
        2.48,
        [
            ("• 防誤計驗證：", "查詢完成自動選中首選時，跳過首選計數維持 0 次，不污染偏好模型。"),
            ("• 兩極模擬對照：", "模擬 3 次點擊「稍遠但空位多」後，偏好自動切換 more_spaces，並確實改變推薦首選。"),
            ("• 硬性限制不妥協：", "範圍外 1.5 km（20/20 格）在 more_spaces 下仍 100% 被排除。"),
            ("• 可逆性驗證：", "點「清除紀錄」或關閉開關，立即恢復 balanced (70/30) 排序。"),
        ],
        font_size=10,
        space_after=6,
    )

    _add_card(s, 8.00, 4.82, 4.78, 1.96, title="誠實研究邊界（不誇大）", title_color=ORANGE, fill=SOFT_ORANGE, border=ORANGE, accent_left=ORANGE)
    _add_textbox(
        s,
        8.22,
        5.26,
        4.38,
        1.38,
        "本項目現階段已完成「前端無問卷行為收集、滿意度指標計算、權重調整與自動化模擬測試」；因尚未招募真實駕駛進行長期線上 A/B 實驗，真實人群之推薦命中率提升列為 Future Work。",
        font_size=10.2,
        line_spacing=1.22,
    )

    # P17: V. Conclusion - W, X, Y, Z
    s = prs.slides.add_slide(blank)
    _add_chrome(
        s,
        4,
        "V. Conclusion · W–Z",
        "結論、核心優勢、誠實限制與 Future Work",
        "以 2020 A–Z SOP 之 W–X–Y–Z 總結系統價值與下一步實證方向。",
        "本專題系統實作、實驗報告與可行性稽核彙總（2026-12-20）",
        17,
    )
    wxyz = [
        ("W · What Proposed（回顧核心解法）", "把停車輔助從「靜態表單查詢 App」重構為「一鍵啟動、極簡追問、遇滿位保留條件自主改選」的防幻覺領域 AI Agent，對齊抵達時刻風險，並以雙層隱性回饋閉環支援持續自進化。", DARK_GREEN, SOFT_GREEN),
        ("X · eXcel（專精情境與獨特優勢）", "專精開放資料品質不齊之真實都會 POC 場域：四級證據標示杜絕猜測、單題最小調整降低輸入負擔；擷取層預留可抽換 Connector，兼顧現階段受控輪詢與未來事件推播擴充性。", BLUE_ACCENT, SOFT_BLUE),
        ("Y · Yields（可重現關鍵產出）", "• 臺中：122 萬筆校準（ECE < 0.006），+30m Top-1 達 96.28%\n• 新北：917 萬測試集揭示零變化主導 vs 大變動 RF 更準\n• 工程交接：86 項測試全過、200 KB 可攜模型與完整 DESIGN.md", TEAL_MID, WHITE),
        ("Z · Zen（誠實限制與 POC → POS / POB 演進）", "• POC 限制：臺中連續觀測未滿 8 週、缺來源更新時間、代理真值非實際停入\n• 商轉演進（POS/POB）：累積跨季重驗 Go/No-Go，對接付費 Push/MQTT 即時推播，並以真實駕駛線上 A/B 驗證隱性回饋與 PDCA 重訓成效", ORANGE, SOFT_ORANGE),
    ]
    for idx, (zt, zb, zc, zbg) in enumerate(wxyz):
        zx = 0.55 if idx % 2 == 0 else 6.78
        zy = 1.56 if idx < 2 else 4.24
        _add_card(s, zx, zy, 6.00, 2.48, title=zt, title_color=zc, fill=zbg, border=zc, accent_top=zc)
        _add_textbox(s, zx + 0.16, zy + 0.54, 5.68, 1.80, zb, font_size=10.5, line_spacing=1.22)

    # P18: Appendix / Handover & References
    s = prs.slides.add_slide(blank)
    _add_chrome(
        s,
        4,
        "Appendix · Handover & Refs",
        "系統交付、可重現性與主要參考文獻",
        "所有程式碼、自動化測試、實驗證據與文獻皆可公開追溯驗證。",
        "GitHub 公開倉庫、Render 部署環境與同行評審原始文獻",
        18,
    )
    _add_card(s, 0.55, 1.54, 5.75, 5.24, title="專案交付、可重現性與 Agent Know-How 封裝", title_color=DARK_GREEN, accent_top=DARK_GREEN)
    _add_bullets(
        s,
        0.75,
        2.04,
        5.35,
        4.55,
        [
            ("• GitHub 專案倉庫：", "github.com/cotaj6011-coder/AIot_MidtermReport"),
            ("• 展示與互動站點：", "Render 公開快照站（parklens-final-demo.onrender.com/）＋本機 V2 即時站（127.0.0.1:8008）。"),
            ("• 交接核心文件：", "README.md ＋ DESIGN.md（完整記載架構、資料流、演算法與實作對照，確保原開發者不在也能接手）。"),
            ("• Agent Know-How 封裝：", "將領域經驗固化為 portable_model.json（200 KB 校準模型）、src/domain_rules/（可讀規則契約）與 tools/（一鍵重現實驗／建報腳本）。"),
            ("• 自動化驗證守門：", "後端 75 項 unittest ＋ 前端 11 項 Vitest ＋ tsc/vite 建置全過；熱快照 p95 回應 0.255 秒。"),
            ("• 背景擷取與備份：", "4 個排程寫入 SQLite WAL（約 5.6 MB）＋每日備份，誠實標註未做實體斷電 SLA 測試。"),
            ("• 官方資料集與圖資：", "臺中路邊 158166 / 路外 83931・116052；新北路邊歷史日檔；Valhalla OSM 步行引擎。"),
        ],
        font_size=9.7,
        space_after=6,
    )

    _add_card(s, 6.52, 1.54, 6.26, 5.24, title="主要參考文獻（已核對原始來源與 DOI）", title_color=BLUE_ACCENT, accent_top=BLUE_ACCENT)
    refs = (
        "[1] Cao, R., Chen, H., & Wang, D. Z. W. (2025). An attention-based dynamic graph model for on-street parking availability prediction. Transportation Research Part A, 193, 104391.\n\n"
        "[2] Nezhadettehad, A., Zaslavsky, A., Rakib, A., & Loke, S. W. (2025). Uncertainty-Aware Parking Prediction Using Bayesian Neural Networks. Sensors, 25(11), 3463.\n\n"
        "[3] Piccialli, F., et al. (2025). A digital twin framework for urban parking management and mobility forecasting. Nature Communications, 16, 9400.\n\n"
        "[4] Hu, Y., Koren, Y., & Volinsky, C. (2008). Collaborative Filtering for Implicit Feedback Datasets. IEEE ICDM 2008, 263–272.\n\n"
        "[5] Joachims, T., Swaminathan, A., & Schnabel, T. (2017). Unbiased Learning-to-Rank with Biased Feedback. WSDM 2017, 781–789."
    )
    _add_textbox(s, 6.72, 2.04, 5.86, 4.55, refs, font_size=9.8, line_spacing=1.22)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_path))


def verify_no_names(pptx_path: Path) -> None:
    prs = Presentation(str(pptx_path))
    forbidden = list(_load_class_meta().get("forbidden_names", []))
    if not forbidden:
        return
    hits: list[str] = []
    for idx, slide in enumerate(prs.slides, 1):
        for shape in slide.shapes:
            if shape.has_text_frame:
                txt = shape.text_frame.text
                for name in forbidden:
                    if name in txt:
                        hits.append(f"slide {idx}: {name}")
        if slide.has_notes_slide:
            nt = slide.notes_slide.notes_text_frame.text
            for name in forbidden:
                if name in nt:
                    hits.append(f"notes {idx}: {name}")
    for prop in (prs.core_properties.author or "", prs.core_properties.title or ""):
        for name in forbidden:
            if name in prop:
                hits.append(f"core_prop: {name}")
    if hits:
        raise RuntimeError(f"Privacy check failed on {pptx_path}: {hits}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build 18-slide 2020 A-Z SOP ParkLens presentation.")
    parser.add_argument("--only-public", action="store_true", help="Only build anonymized public deliverable.")
    parser.add_argument("--only-class", action="store_true", help="Only build class presentation with member names.")
    args = parser.parse_args()

    charts = generate_charts()
    if not args.only_public:
        build_deck(CLASS_OUT, charts, include_names=True)
        print(f"Built class PPTX: {CLASS_OUT}")
    if not args.only_class:
        build_deck(PUBLIC_OUT, charts, include_names=False)
        verify_no_names(PUBLIC_OUT)
        print(f"Built & privacy-verified public PPTX: {PUBLIC_OUT}")


if __name__ == "__main__":
    main()
