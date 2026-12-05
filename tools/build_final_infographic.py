"""Build the final A3 vector infographic from the frozen evidence snapshot."""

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
OUT = ROOT / "final/infographic"
WIDTH, HEIGHT = landscape(A3)
INK = "#132D40"
MUTED = "#526879"
TEAL = "#087E8B"
BLUE = "#2C64AD"
BG = "#F3F6F8"
LINE = "#D7E2E9"
AMBER = "#9B5E15"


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
        c.setLineWidth(0.7)
    c.roundRect(x, HEIGHT - top - height, width, height, radius,
                fill=1, stroke=bool(stroke))


def rule(c, x1, x2, top, color=LINE):
    c.setStrokeColor(colors.HexColor(color))
    c.setLineWidth(0.7)
    c.line(x1, HEIGHT - top, x2, HEIGHT - top)


def header(c, cutoff):
    c.setFillColor(colors.HexColor(INK))
    c.rect(0, HEIGHT - 112, WIDTH, 112, fill=1, stroke=0)
    text(c, "ParkLens", 36, 24, 37, "#FFFFFF", "Numbers")
    text(c, "臺中資訊型 Agent / GIS", 250, 25, 22, "#FFFFFF", "JHB")
    text(c, "新北分桶歷史預測比較", 250, 58, 19, "#A8DBE1", "JHB")
    text(c, "物聯網應用與資料分析  |  第 7 組", WIDTH - 36, 25, 11,
         "#D5E6EE", align="right")
    text(c, "固定資料截止", WIDTH - 36, 50, 10, "#A8C3D3", align="right")
    stamp = datetime.fromisoformat(cutoff).strftime("%Y-%m-%d %H:%M")
    text(c, stamp + "  Asia/Taipei", WIDTH - 36, 67, 12,
         "#FFFFFF", align="right")
    text(c, "從來源、品質到決策，讓停車資訊的依據看得見。", 37, 88, 10.5, "#D5E6EE")


def argument(c):
    text(c, "DIC3 專案論述 A-F", 36, 126, 12, INK, "JHB")
    cards = [
        ("A", "Attention / 痛點", "有停車資訊，\n不代表抵達時有位。"),
        ("B", "But / 挑戰", "來源時間未知；\n缺失與城市差異。"),
        ("C", "Cure / 解法", "品質閘門與證據；\n已知、估計、未知分開。"),
        ("D", "Development / 方法", "臺中 Agent / GIS；\n新北 1 / 2 桶比較。"),
        ("E", "Experiments / 評估", "53 Python + 2 前端 tests；\n8 個固定 replay 情境。"),
        ("F", "Findings / 結果", "Persistence 的 MAE 最佳；\n臺中預測維持停用。"),
    ]
    gap = 10
    card_width = (WIDTH - 72 - gap * 5) / 6
    for index, (letter, title, body) in enumerate(cards):
        x = 36 + index * (card_width + gap)
        box(c, x, 149, card_width, 94, stroke=LINE, radius=9)
        box(c, x + 12, 161, 24, 24, fill=TEAL, radius=7)
        text(c, letter, x + 24, 162, 15, "#FFFFFF", "Numbers", "center")
        text(c, title, x + 44, 165, 9.3, INK, "JHB")
        lines(c, body, x + 12, 197, card_width - 24, 10.5, 16)


def taichung(c, source):
    x, top, width = 36, 261, 534
    box(c, x, top, width, 346, stroke=LINE)
    text(c, "01  臺中 | 資訊服務", x + 20, top + 17, 21, TEAL, "JHB")
    text(c, "已觀測停車資源 + 品質 + 可解釋排序", x + 20, top + 49, 11)
    for dx, name in [(0, "roadside"), (248, "offstreet")]:
        sx = x + 20 + dx
        box(c, sx, top + 78, 236, 76, fill="#EDF7F8", radius=8)
        label = "路邊品質有效觀測" if name == "roadside" else "路外品質有效觀測"
        text(c, label, sx + 12, top + 87, 11, MUTED)
        text(c, f"{source[name]['qa_valid_observations']:,}", sx + 12, top + 109,
             29, TEAL, "Numbers")
        text(c, "次", sx + 212, top + 123, 11, TEAL)

    window = source["roadside"]["selected_complete_day_window"]
    ratio = window["qa_valid_slot_coverage"]
    text(c, f"{ratio * 100:.2f}%", x + 20, top + 169, 24, TEAL, "Numbers")
    text(c, "路邊品質有效擷取時段覆蓋率", x + 134, top + 173, 12, INK, "JHB")
    text(c, f"{window['qa_valid_time_slots']:,} / {window['expected_slots']:,} 時段  |  11/12 - 12/04，{window['days']} 個完整日",
         x + 134, top + 192, 10)
    box(c, x + 20, top + 217, width - 40, 6, fill="#DBE8EC", radius=3)
    box(c, x + 20, top + 217, (width - 40) * ratio, 6, fill=TEAL, radius=3)

    steps = ["選擇來源工具", "品質閘門", "領域排序", "GIS + Trace"]
    for index, label in enumerate(steps):
        sx = x + 20 + index * 126
        box(c, sx, top + 241, 112, 34, fill="#F2F5F7", radius=6)
        text(c, label, sx + 56, top + 250, 11, INK, "JHB", "center")
        if index < 3:
            text(c, ">", sx + 117, top + 247, 14, TEAL, "Numbers")

    box(c, x + 20, top + 291, 220, 31, fill=INK, radius=6)
    text(c, "臺中 prediction = DISABLED", x + 31, top + 299, 11,
         "#FFFFFF", "JHB")
    lines(c, "原始 RGB / 距離估計 / Unknown 費率\n擷取覆蓋率不代表來源 freshness 或 SLA",
          x + 253, top + 290, 260, 10, 17)


def new_taipei(c, data):
    x, top, width = 588, 261, WIDTH - 624
    box(c, x, top, width, 346, stroke=LINE)
    text(c, "02  新北 | 離線比較", x + 20, top + 17, 21, BLUE, "JHB")
    text(c, "30 分鐘分桶後 1 / 2 桶；所有方法共用 test rows", x + 20, top + 49, 11)
    text(c, f"{data['raw_record_occurrences']:,}", x + 20, top + 78, 25,
         BLUE, "Numbers")
    text(c, "原始 JSONL 紀錄", x + 20, top + 111, 10)
    text(c, f"{data['training']['data_scope']['test_rows']:,}", x + 293, top + 78,
         25, BLUE, "Numbers")
    text(c, "共同測試樣本（可配對）", x + 293, top + 111, 10)
    text(c, "方法", x + 20, top + 145, 10, MUTED, "JHB")
    text(c, "MAE 長條（0 - 2.7 格）", x + 170, top + 145, 9.5, MUTED)
    text(c, "MAE（格）", x + width - 109, top + 145, 10, MUTED, "JHB", "right")
    text(c, "RMSE（格）", x + width - 20, top + 145, 10, MUTED, "JHB", "right")
    metrics = {row["model"]: row for row in data["training"]["overall_metrics"]}
    order = [("persistence", "Persistence"), ("random_forest", "Random Forest"),
             ("hist_gradient_boosting", "HistGradientBoosting"),
             ("historical_mean", "Historical Mean"), ("historical_median", "Historical Median")]
    for index, (key, label) in enumerate(order):
        y = top + 176 + index * 28
        row = metrics[key]
        shade = TEAL if key == "persistence" else BLUE if key == "random_forest" else "#879BAC"
        text(c, label, x + 20, y, 9.6, INK, "JHB" if index < 2 else "JH")
        box(c, x + 172, y + 3, 143, 9, fill="#EEF2F5", radius=3)
        box(c, x + 172, y + 3, 143 * row["mae"] / 2.7, 9, fill=shade, radius=3)
        text(c, f"{row['mae']:.6f}", x + width - 109, y, 10, shade,
             "Numbers" if key == "persistence" else "JH", "right")
        text(c, f"{row['rmse']:.6f}", x + width - 20, y, 10,
             BLUE if key == "random_forest" else MUTED,
             "Numbers" if key == "random_forest" else "JH", "right")
    rule(c, x + 20, x + width - 20, top + 311)
    text(c, "Persistence 的 MAE 最低；RF 僅整體 RMSE 較低。", x + 20,
         top + 320, 10.5, INK, "JHB")


def limitations(c, data):
    box(c, 36, 625, WIDTH - 72, 143, fill="#FFF6E8", stroke="#EEDBBE")
    text(c, "結果必須連同限制閱讀", 56, 638, 16, AMBER, "JHB")
    width = (WIDTH - 112) / 3
    ratio = data["test_period_observation_coverage"]["valid_ratio"]
    entries = [
        (f"{ratio * 100:.2f}%", "新北 test 網格有效觀測率",
         "僅評估有未來桶的可配對樣本；\n缺測造成選擇偏差。"),
        ("4,966 / 5,047", "train / validation label 越過名義邊界",
         "保留 validation 未用 fit / 調參；\n尚未 purge，也未重新訓練。"),
        ("UNVERIFIED", "臺中來源更新時間仍未知",
         "快照不保證抵達有位；\n新北離線結果不外推臺中。"),
    ]
    for index, (value, label, note) in enumerate(entries):
        x = 56 + index * width
        text(c, value, x, 670, 23, AMBER, "Numbers")
        text(c, label, x, 704, 11, INK, "JHB")
        lines(c, note, x, 724, width - 22, 10.5, 16)


def footer(c):
    text(c, "證據：final/evidence/summary.json、new_taipei_metrics.csv、final/VALIDATION.md",
         36, 785, 9, MUTED)
    text(c, "DIC3 A-F 依課程作業頁截圖；本圖將 Findings 更新為已觀察結果。", 36, 801, 9, MUTED)
    text(c, "資料表示不可相加；觀測次數不等於獨立車格數。八週條件屬生產預測驗收，非本次學期交付前提。",
         36, 817, 9, MUTED)
    text(c, "A3  |  固定證據版", WIDTH - 36, 801, 10, INK, "JHB", "right")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdftoppm", required=True, type=Path)
    args = parser.parse_args()
    summary = json.loads((ROOT / "final/evidence/summary.json").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    register_fonts()
    pdf = OUT / "ParkLens_Infographic.pdf"
    c = canvas.Canvas(str(pdf), pagesize=(WIDTH, HEIGHT), pageCompression=1, invariant=1)
    c.setTitle("ParkLens - 臺中資訊型 Agent / GIS 與新北分桶歷史預測比較")
    c.setAuthor("物聯網應用與資料分析 第 7 組")
    c.setSubject("DIC3 A-F 專案解析資訊圖表；固定資料截止 " + summary["data_cutoff_taipei"])
    c.setFillColor(colors.HexColor(BG))
    c.rect(0, 0, WIDTH, HEIGHT, fill=1, stroke=0)
    header(c, summary["data_cutoff_taipei"])
    argument(c)
    taichung(c, summary["taichung_capture"]["sources"])
    new_taipei(c, summary["new_taipei_experiment"])
    limitations(c, summary["new_taipei_experiment"])
    footer(c)
    c.showPage()
    c.save()
    subprocess.run([str(args.pdftoppm), "-png", "-r", "180", "-singlefile",
                    str(pdf), str(OUT / "ParkLens_Infographic")], check=True)
    print(pdf)
    print(OUT / "ParkLens_Infographic.png")


if __name__ == "__main__":
    main()
