"""Build the final A3 vector infographic (V2 revised edition) from traceable evidence."""

from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A3, landscape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "final/evidence"
OUT = ROOT / "final/infographic"
WIDTH, HEIGHT = landscape(A3)

INK = "#123F37"
MUTED = "#4E635E"
TEAL = "#1C7C6E"
ORANGE = "#D95D39"
BLUE = "#247BA0"
BG = "#F6F7F2"
LINE = "#D5DDD7"
AMBER = "#9A5B13"
SOFT_GREEN = "#EAF3EF"
SOFT_ORANGE = "#FFF2EC"


def register_fonts() -> None:
    pdfmetrics.registerFont(TTFont("JH", "C:/Windows/Fonts/msjh.ttc", subfontIndex=0))
    pdfmetrics.registerFont(TTFont("JHB", "C:/Windows/Fonts/msjhbd.ttc", subfontIndex=0))
    pdfmetrics.registerFont(TTFont("Numbers", "C:/Windows/Fonts/arialbd.ttf"))


def text(c, value, x, top, size=12, color=INK, font="JH", align="left"):
    c.setFillColor(colors.HexColor(color))
    c.setFont(font, size)
    draw = {"left": c.drawString, "right": c.drawRightString, "center": c.drawCentredString}[align]
    draw(x, HEIGHT - top - size, str(value))


def lines(c, value, x, top, width, size=12, leading=18, color=MUTED, font="JH"):
    result = []
    for paragraph in value.split("\n"):
        row = ""
        for char in paragraph:
            if row and pdfmetrics.stringWidth(row + char, font, size) > width:
                result.append(row)
                row = char
            else:
                row += char
        result.append(row)
    for index, row in enumerate(result):
        text(c, row, x, top + index * leading, size, color, font)
    return len(result) * leading


def box(c, x, top, width, height, fill="#FFFFFF", stroke=None, radius=12):
    c.setFillColor(colors.HexColor(fill))
    if stroke:
        c.setStrokeColor(colors.HexColor(stroke))
        c.setLineWidth(0.75)
    c.roundRect(x, HEIGHT - top - height, width, height, radius, fill=1, stroke=bool(stroke))


def rule(c, x1, x2, top, color=LINE):
    c.setStrokeColor(colors.HexColor(color))
    c.setLineWidth(0.75)
    c.line(x1, HEIGHT - top, x2, HEIGHT - top)


def header(c, cutoff: str) -> None:
    c.setFillColor(colors.HexColor(INK))
    c.rect(0, HEIGHT - 112, WIDTH, 112, fill=1, stroke=0)
    c.setFillColor(colors.HexColor(ORANGE))
    c.rect(0, HEIGHT - 112, WIDTH, 5, fill=1, stroke=0)
    text(c, "ParkLens", 36, 22, 36, "#FFFFFF", "Numbers")
    text(c, "一鍵停車 AI Agent × 抵達風險校準 × 隱性回饋閉環", 232, 24, 21, "#FFFFFF", "JHB")
    text(c, "臺中 POC 實證與新北 6,155 萬筆分桶基準比較", 232, 57, 17, "#FFCB77", "JHB")
    text(c, "物聯網應用與資料分析  |  第 7 組（V2 修訂版）", WIDTH - 36, 23, 11, "#DCE7E2", align="right")
    stamp = datetime.fromisoformat(cutoff).strftime("%Y-%m-%d %H:%M")
    text(c, f"資料截止 {stamp}｜系統修訂 2026-12-20", WIDTH - 36, 48, 10.5, "#FFFFFF", align="right")
    text(c, "POC 概念驗證｜邁向 POS/POB 之可追溯工程基礎", WIDTH - 36, 69, 9.8, "#B8D0C7", align="right")
    text(c, "從「繁瑣查詢 App」走向「極簡追問、遇滿改選、可持續演進的領域 AI Agent」。", 37, 86, 10.2, "#DCE7E2")


def argument(c) -> None:
    text(c, "DIC3 專案論述 A–F（2026-12-20 V2 同步版）", 36, 126, 12, INK, "JHB")
    cards = [
        ("A", "Attention / 痛點", "現在有位≠抵達有位；\n傳統 App 填 10 欄位太繁瑣。"),
        ("B", "But / 挑戰", "來源時間 UNVERIFIED；\n缺測與跨城單位差異。"),
        ("C", "Cure / 解法", "四級證據閘門＋校準風險；\n一鍵停車與單題追問。"),
        ("D", "Development / 實作", "五大模組＋可抽換接口；\n本機無個資隱性回饋閉環。"),
        ("E", "Experiments / 驗證", "75 後端＋11 前端 tests；\n1,140 查詢與 20 情境消融。"),
        ("F", "Findings / 成果", "臺中 +30m Top-1 96.28%；\n新北低變動基準、大變動 RF。"),
    ]
    gap = 10
    card_width = (WIDTH - 72 - gap * 5) / 6
    for index, (letter, title, body) in enumerate(cards):
        x = 36 + index * (card_width + gap)
        box(c, x, 149, card_width, 94, stroke=LINE, radius=9)
        badge_col = ORANGE if letter in ("A", "F") else TEAL
        box(c, x + 12, 161, 24, 24, fill=badge_col, radius=7)
        text(c, letter, x + 24, 162, 14.5, "#FFFFFF", "Numbers", "center")
        text(c, title, x + 43, 165, 9.1, INK, "JHB")
        lines(c, body, x + 12, 196, card_width - 24, 9.8, 15.5)


def taichung(c, source, topk, train) -> None:
    x, top, width = 36, 261, 554
    box(c, x, top, width, 346, stroke=LINE)
    text(c, "01  臺中 | 風險校準 AI Agent（POC）", x + 20, top + 16, 20, TEAL, "JHB")
    text(c, "一鍵定位 × 單題追問 × 遇滿改選 × 隱性回饋 × PDCA / Heartbeat QC", x + 20, top + 47, 10.2)

    top1_30 = topk["metrics"]["30/agent_with_risk/top1"]["success_rate_resolved"] * 100
    base_30 = topk["metrics"]["30/fixed_nearest/top1"]["success_rate_resolved"] * 100
    ece_30 = train["horizons"]["30"]["test_metrics"]["ece"]

    # KPI 1: Top-1 availability
    box(c, x + 20, top + 74, 250, 78, fill=SOFT_ORANGE, stroke="#F0CFC1", radius=8)
    text(c, "+30m 首選抵達有位率（可判定）", x + 32, top + 83, 10.2, MUTED)
    text(c, f"{top1_30:.2f}%", x + 32, top + 104, 29, ORANGE, "Numbers")
    text(c, f"較距離排序 {base_30:.2f}% ↑", x + 148, top + 119, 9.5, ORANGE, "JHB")

    # KPI 2: Calibration ECE
    box(c, x + 284, top + 74, 250, 78, fill=SOFT_GREEN, stroke="#C6DFD5", radius=8)
    text(c, "Isotonic 校準誤差 ECE（+30m）", x + 296, top + 83, 10.2, MUTED)
    text(c, f"{ece_30:.4f}", x + 296, top + 104, 29, TEAL, "Numbers")
    text(c, f"122.7 萬筆 · {train['entities']} 路段", x + 408, top + 119, 9.5, TEAL, "JHB")

    # Capture coverage progress bar
    window = source["roadside"]["selected_complete_day_window"]
    ratio = window["qa_valid_slot_coverage"]
    text(c, f"{ratio * 100:.2f}%", x + 20, top + 167, 23, TEAL, "Numbers")
    text(c, "路邊品質有效擷取覆蓋率（3,381 / 3,389 次成功）", x + 122, top + 170, 10.8, INK, "JHB")
    text(c, f"{window['qa_valid_time_slots']:,} / {window['expected_slots']:,} 時段 | 11/12–12/04（{window['days']} 完整日）· 熱快照 p95 0.255s", x + 122, top + 190, 9.5)
    box(c, x + 20, top + 214, width - 40, 6, fill="#DCE8E3", radius=3)
    box(c, x + 20, top + 214, (width - 40) * ratio, 6, fill=TEAL, radius=3)

    # 4-step V2 Agent pipeline
    steps = ["一鍵／單題追問", "品質閘門把關", "風險＋偏好排序", "隱性回饋閉環"]
    for index, label in enumerate(steps):
        sx = x + 20 + index * 131
        box(c, sx, top + 236, 118, 36, fill="#F1F5F3", stroke=LINE, radius=6)
        text(c, label, sx + 59, top + 247, 10.0, INK, "JHB", "center")
        if index < 3:
            text(c, ">", sx + 121.5, top + 244, 13, ORANGE, "Numbers")

    # Bottom POC badge & connector note
    box(c, x + 20, top + 288, 224, 34, fill=INK, radius=6)
    text(c, "POC 研究版 · production_go = false", x + 132, top + 298, 9.8, "#FFCB77", "JHB", "center")
    lines(
        c,
        "遇滿保留條件改選｜本機無個資隱性回饋（排除自動選中）\nPOC 限速受控輪詢 · 預留商轉 Push/MQTT Connector 介面",
        x + 256,
        top + 287,
        280,
        9.1,
        15.5,
    )


def new_taipei(c, data) -> None:
    x, top, width = 608, 261, WIDTH - 644
    box(c, x, top, width, 346, stroke=LINE)
    text(c, "02  新北 | 離線比較", x + 20, top + 16, 20, BLUE, "JHB")
    text(c, "30 分鐘分桶後 1 / 2 桶；所有方法共用 test rows（獨立驗證不混用）", x + 20, top + 47, 10.2)
    text(c, f"{data['raw_record_occurrences']:,}", x + 20, top + 76, 25, BLUE, "Numbers")
    text(c, "原始 JSONL 紀錄（363 日檔）", x + 20, top + 109, 9.8)
    text(c, f"{data['training']['data_scope']['test_rows']:,}", x + 286, top + 76, 25, BLUE, "Numbers")
    text(c, "共同測試樣本（可配對）", x + 286, top + 109, 9.8)

    text(c, "方法", x + 20, top + 144, 9.8, MUTED, "JHB")
    text(c, "MAE 長條（0 – 2.7 格）", x + 164, top + 144, 9.2, MUTED)
    text(c, "MAE（格）", x + width - 108, top + 144, 9.8, MUTED, "JHB", "right")
    text(c, "RMSE（格）", x + width - 20, top + 144, 9.8, MUTED, "JHB", "right")

    metrics = {row["model"]: row for row in data["training"]["overall_metrics"]}
    order = [
        ("persistence", "Persistence"),
        ("random_forest", "Random Forest"),
        ("hist_gradient_boosting", "HistGradientBoosting"),
        ("historical_mean", "Historical Mean"),
        ("historical_median", "Historical Median"),
    ]
    for index, (key, label) in enumerate(order):
        y = top + 175 + index * 27
        row = metrics[key]
        shade = TEAL if key == "persistence" else BLUE if key == "random_forest" else "#8B9AA4"
        text(c, label, x + 20, y, 9.4, INK, "JHB" if index < 2 else "JH")
        box(c, x + 164, y + 3, 138, 9, fill="#EEF2F5", radius=3)
        box(c, x + 164, y + 3, 138 * row["mae"] / 2.7, 9, fill=shade, radius=3)
        text(c, f"{row['mae']:.4f}", x + width - 108, y, 9.8, shade, "Numbers" if key == "persistence" else "JH", "right")
        text(c, f"{row['rmse']:.4f}", x + width - 20, y, 9.8, BLUE if key == "random_forest" else MUTED, "Numbers" if key == "random_forest" else "JH", "right")
    rule(c, x + 20, x + width - 20, top + 310)
    text(c, "Persistence 整體 MAE 最低（85% 零變化）；5+ 格大變動 RF 更準且 Purged 重訓一致。", x + 20, top + 319, 9.6, INK, "JHB")


def limitations(c, data, purged, tc_train) -> None:
    box(c, 36, 625, WIDTH - 72, 143, fill=SOFT_ORANGE, stroke="#E8C7B7")
    text(c, "結果必須連同誠實 POC 邊界閱讀", 56, 637, 15.5, ORANGE, "JHB")
    width = (WIDTH - 112) / 3
    ratio = data["test_period_observation_coverage"]["valid_ratio"]
    entries = [
        (
            f"{ratio * 100:.2f}%",
            "新北 test 網格有效觀測率",
            "僅評估有未來桶的可配對樣本；\n53.25% 缺測網格保留不補零。",
        ),
        (
            "Purged 複驗",
            "已清除跨期標籤並確認排名不變",
            f"新北清除 {purged['purged_train_labels']:,} / {purged['purged_validation_labels']:,} 筆；\n臺中清除 {tc_train['horizons']['30']['purged_rows']:,} / {tc_train['horizons']['60']['purged_rows']:,} 筆。",
        ),
        (
            "POC 邊界",
            "未滿 8 週｜來源時間 UNVERIFIED",
            "代理真值非實際駕駛停入；\n隱性回饋線上 A/B 列為 Future Work。",
        ),
    ]
    for index, (value, label, note) in enumerate(entries):
        x = 56 + index * width
        text(c, value, x, 668, 22, AMBER, "Numbers" if index == 0 else "JHB")
        text(c, label, x, 703, 10.6, INK, "JHB")
        lines(c, note, x, 723, width - 22, 10.0, 15.5)


def footer(c) -> None:
    text(
        c,
        "證據：final/evidence/summary.json、taichung_training_report.json、taichung_topk_comparison.json、new_taipei_metrics.csv、new_taipei_purged_training.json",
        36,
        784,
        8.7,
        MUTED,
    )
    text(
        c,
        "交接資產：GitHub（README.md / DESIGN.md / portable_model.json / src/domain_rules/ / tools/）；公開快照站 parklens-final-demo.onrender.com/",
        36,
        800,
        8.7,
        MUTED,
    )
    text(
        c,
        "本圖未含個人姓名；資料統計截至 2026-12-05，系統互動與文件已於 2026-12-20 依 12/16 課堂反饋更新為 V2 POC 修訂版。",
        36,
        816,
        8.7,
        MUTED,
    )
    text(c, "A3 | V2 修訂證據版（2026-12-20）", WIDTH - 36, 800, 9.8, INK, "JHB", "right")


def render_png(pdf: Path, png: Path, pdftoppm: Path | None) -> None:
    if pdftoppm and pdftoppm.exists():
        subprocess.run([str(pdftoppm), "-png", "-r", "180", "-singlefile", str(pdf), str(png.with_suffix(""))], check=True)
    else:
        import pymupdf

        doc = pymupdf.open(str(pdf))
        doc[0].get_pixmap(dpi=180).save(str(png))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdftoppm", required=False, type=Path, default=None)
    args = parser.parse_args()

    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    topk = json.loads((EVIDENCE / "taichung_topk_comparison.json").read_text(encoding="utf-8"))
    tc_train = json.loads((EVIDENCE / "taichung_training_report.json").read_text(encoding="utf-8"))
    purged = json.loads((EVIDENCE / "new_taipei_purged_training.json").read_text(encoding="utf-8"))

    OUT.mkdir(parents=True, exist_ok=True)
    register_fonts()
    pdf = OUT / "ParkLens_Infographic.pdf"
    png = OUT / "ParkLens_Infographic.png"
    c = canvas.Canvas(str(pdf), pagesize=(WIDTH, HEIGHT), pageCompression=1, invariant=1)
    c.setTitle("ParkLens V2 - 一鍵停車 AI Agent 與跨城基準比較資訊圖表")
    c.setAuthor("物聯網應用與資料分析 第 7 組")
    c.setSubject("DIC3 A-F V2 修訂版資訊圖表；資料截止 " + summary["data_cutoff_taipei"])
    c.setFillColor(colors.HexColor(BG))
    c.rect(0, 0, WIDTH, HEIGHT, fill=1, stroke=0)
    header(c, summary["data_cutoff_taipei"])
    argument(c)
    taichung(c, summary["taichung_capture"]["sources"], topk, tc_train)
    new_taipei(c, summary["new_taipei_experiment"])
    limitations(c, summary["new_taipei_experiment"], purged, tc_train)
    footer(c)
    c.showPage()
    c.save()

    render_png(pdf, png, args.pdftoppm)
    print(pdf)
    print(png)


if __name__ == "__main__":
    main()
