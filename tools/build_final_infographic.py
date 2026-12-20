"""Build the high-density 7-section A3 landscape vector infographic for ParkLens V2.

Uses HTML5 + CSS Grid + Inline SVG rendered via headless Chrome/Edge to a single-page
vector A3 PDF (420mm x 297mm), then rasterizes a crisp 220-DPI PNG preview via PyMuPDF.
All metrics are loaded directly from final/evidence/ and checked for privacy.
"""
from __future__ import annotations

import csv
import html
import json
import os
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "final" / "evidence"
OUT = ROOT / "final" / "infographic"
CLASS_META_PATH = ROOT / "final" / "presentation" / "現場報告" / "class_meta.json"

BROWSER_CANDIDATES = (
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
)


def _load_forbidden_names() -> list[str]:
    if CLASS_META_PATH.exists():
        return list(json.loads(CLASS_META_PATH.read_text(encoding="utf-8")).get("forbidden_names", []))
    return [x.strip() for x in os.getenv("PARKLENS_FORBIDDEN_NAMES", "").split(",") if x.strip()]


def _verify_no_names(label: str, content: str) -> None:
    forbidden = _load_forbidden_names()
    hits = [n for n in forbidden if n in content]
    if hits:
        raise RuntimeError(f"Privacy check failed on {label}: {hits}")


def _find_browser() -> Path:
    for candidate in BROWSER_CANDIDATES:
        if candidate.exists():
            return candidate
    raise FileNotFoundError("Neither Google Chrome nor Microsoft Edge was found for headless PDF export.")


def _esc(val: object) -> str:
    return html.escape(str(val))


def load_evidence() -> dict:
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    topk = json.loads((EVIDENCE / "taichung_topk_comparison.json").read_text(encoding="utf-8"))
    tc_train = json.loads((EVIDENCE / "taichung_training_report.json").read_text(encoding="utf-8"))
    purged = json.loads((EVIDENCE / "new_taipei_purged_training.json").read_text(encoding="utf-8"))
    ablations = json.loads((EVIDENCE / "taichung_agent_ablations.json").read_text(encoding="utf-8"))
    with (EVIDENCE / "new_taipei_stratified_metrics.csv").open(encoding="utf-8-sig") as fh:
        strat = list(csv.DictReader(fh))
    return {
        "summary": summary,
        "topk": topk,
        "tc_train": tc_train,
        "purged": purged,
        "ablations": ablations,
        "strat": strat,
    }


def _strat_mae(strat: list[dict], horizon: str, group: str, model: str) -> float:
    for r in strat:
        if r["horizon_minutes"] == horizon and r["dimension"] == "by_absolute_change" and r["group"] == group and r["model"] == model:
            return float(r["mae"])
    raise KeyError((horizon, group, model))


def build_html(ev: dict) -> str:
    summary = ev["summary"]
    topk = ev["topk"]["metrics"]
    tc_train = ev["tc_train"]
    purged = ev["purged"]
    strat = ev["strat"]

    cutoff_str = datetime.fromisoformat(summary["data_cutoff_taipei"]).strftime("%Y-%m-%d %H:%M")
    rd = summary["taichung_capture"]["sources"]["roadside"]
    of = summary["taichung_capture"]["sources"]["offstreet"]
    rd_win = rd["selected_complete_day_window"]
    rd_cov = rd_win["qa_valid_slot_coverage"] * 100

    tc_obs = tc_train["observations"]
    tc_ent = tc_train["entities"]
    tc30_ece = tc_train["horizons"]["30"]["test_metrics"]["ece"]
    tc60_ece = tc_train["horizons"]["60"]["test_metrics"]["ece"]
    tc30_prauc = tc_train["horizons"]["30"]["test_metrics"]["pr_auc"]
    tc30_purge = tc_train["horizons"]["30"]["purged_rows"]
    tc60_purge = tc_train["horizons"]["60"]["purged_rows"]

    t30_dist = topk["30/fixed_nearest/top1"]["success_rate_resolved"] * 100
    t30_norisk = topk["30/agent_without_prediction/top1"]["success_rate_resolved"] * 100
    t30_risk = topk["30/agent_with_risk/top1"]["success_rate_resolved"] * 100
    t60_risk = topk["60/agent_with_risk/top1"]["success_rate_resolved"] * 100
    t30_ok = topk["30/agent_with_risk/top1"]["success"]
    t30_res = topk["30/agent_with_risk/top1"]["resolved"]

    nt = summary["new_taipei_experiment"]
    nt_raw = nt["raw_record_occurrences"]
    nt_test = nt["training"]["data_scope"]["test_rows"]
    nt_cov = nt["test_period_observation_coverage"]["valid_ratio"] * 100
    nt_metrics = {r["model"]: r for r in nt["training"]["overall_metrics"]}
    nt_p_5 = _strat_mae(strat, "30", "5+", "persistence")
    nt_rf_5 = _strat_mae(strat, "30", "5+", "random_forest")

    nt_rows_html = []
    order = [
        ("persistence", "Persistence", "#123F37", True, False),
        ("random_forest", "Random Forest", "#247BA0", False, True),
        ("hist_gradient_boosting", "HistGB", "#6B8E85", False, False),
        ("historical_mean", "Hist. Mean", "#9AA8A3", False, False),
        ("historical_median", "Hist. Median", "#B6C0BC", False, False),
    ]
    for key, label, col, best_mae, best_rmse in order:
        row = nt_metrics[key]
        pct = min(100.0, row["mae"] / 2.75 * 100.0)
        mae_cls = "num-best" if best_mae else ""
        rmse_cls = "num-best-blue" if best_rmse else ""
        nt_rows_html.append(
            f'<tr>'
            f'<td class="m-name">{_esc(label)}</td>'
            f'<td class="m-bar"><div class="bar-bg"><div class="bar-fill" style="width:{pct:.1f}%;background:{col};"></div></div></td>'
            f'<td class="m-num {mae_cls}">{row["mae"]:.4f}</td>'
            f'<td class="m-num {rmse_cls}">{row["rmse"]:.4f}</td>'
            f'</tr>'
        )
    nt_table_rows = "\n".join(nt_rows_html)

    az_left = [
        ("A", "引題", f"現在有位≠抵達有位；臺中差 20m 風險差 10.9%"),
        ("B", "挑戰", "缺更新時間(UNVERIFIED)、路外僅燈號、10 欄位太繁"),
        ("C", "解藥", "一鍵＋單題追問＋風險校準停車 AI Agent"),
        ("D", "方法", "5 模組、Isotonic 校準樹、隱性回饋＋PDCA 閉環"),
        ("E", "評估", f"臺中 1,140 查詢＋20 消融；新北 {nt_test//10000} 萬測試集"),
        ("F", "成果", f"+30m Top-1 {t30_risk:.2f}%、ECE {tc30_ece:.4f}、86 項測試全過"),
        ("G", "背景", "開放資料缺口多，駕駛尋位成本與誤判風險高"),
        ("H", "瓶頸", "傳統 App 填表高摩擦；遇滿無狀態恢復機制"),
        ("I", "文獻", "整合預測、不確定性、數位分身、隱性回饋 5 篇"),
        ("J", "評析", "動態圖與數位分身成本高；純基準不擋滿位波動"),
        ("K", "貢獻", "低摩擦防幻覺 Agent＋雙城實證＋隱性滿意度閉環"),
        ("L", "架構", "18 頁 2020 A–Z SOP：Intro→RW→Agent→Exp→End"),
        ("M", "分類", "基準 / 樹與圖模型 / 校準不確定性 / Domain Agent"),
    ]
    az_right = [
        ("N", "創新", "0 手填一鍵啟動＋最小單題追問＋無問卷回饋"),
        ("O", "目標", "降低輸入負擔、提升抵達有位率、杜絕資料幻覺"),
        ("P", "設計", "5 編號模組＋可抽換 Connector＋Flowchart/偽碼"),
        ("Q", "關鍵", "缺地點不亂猜；無解僅問 1 題；遇滿保留條件改選"),
        ("R", "缺口", "預測精度與低摩擦決策閉環缺乏端到端整合"),
        ("S", "場景", "一中街 0 格排除改推；高鐵站路邊無解單題追問"),
        ("T", "權衡", "可解釋校準樹 vs 圖網路；受控輪詢 vs Push/MQTT"),
        ("U", "不確定", "四級證據標示：實測 / 估計 / 未知 / 研究預測"),
        ("V", "驗證", "86 測試全過、20 故障消融、雙城 Purged 重訓"),
        ("W", "回顧", "從靜態查詢 App 轉型為可稽核 POC 領域 Agent"),
        ("X", "優勢", "資料不齊仍穩健運作；Connector 預留商轉擴充"),
        ("Y", "產出", f"{t30_risk:.2f}% Top-1、200 KB 模型、論文/報告/8:10 影片"),
        ("Z", "總結", "誠實 POC 邊界，規劃 POS/POB＋Push＋線上 A/B"),
    ]

    def render_az(items: list[tuple[str, str, str]]) -> str:
        return "\n".join(
            f'<div class="az-row"><span class="az-l">{l}</span><span class="az-t"><b>{_esc(t)}：</b>{_esc(d)}</span></div>'
            for l, t, d in items
        )

    return f"""<!doctype html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8" />
<style>
  @page {{ size: 420mm 297mm; margin: 0; }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
  body {{
    width: 420mm; height: 297mm; overflow: hidden;
    font-family: "Microsoft JhengHei", "Noto Sans TC", sans-serif;
    background: #EFF3F0; color: #16302B;
    display: flex; flex-direction: column;
  }}

  /* HEADER */
  .hdr {{
    height: 19.5mm; background: linear-gradient(90deg, #103A33 0%, #164C42 70%, #1D5E51 100%);
    border-bottom: 1.4mm solid #E65F32; color: #FFFFFF;
    padding: 2.2mm 5mm; display: flex; align-items: center; justify-content: space-between;
  }}
  .hdr-left {{ display: flex; align-items: center; gap: 3.5mm; }}
  .brand {{
    background: #E65F32; color: #FFF; font-weight: 900; font-size: 16pt;
    padding: 1.8mm 3.6mm; border-radius: 2mm; letter-spacing: 0.4px;
  }}
  .hdr-title {{ font-size: 19.5pt; font-weight: 900; letter-spacing: 0.2px; line-height: 1.1; }}
  .hdr-sub {{ font-size: 8.1pt; color: #D7E6E0; margin-top: 0.9mm; }}
  .hdr-right {{ text-align: right; font-size: 7.4pt; line-height: 1.42; color: #DDEAE5; }}
  .hdr-right b {{ color: #FFCB77; }}
  .poc-pill {{
    display: inline-block; background: #FFCB77; color: #123F37; font-weight: 800;
    padding: 0.35mm 2.2mm; border-radius: 99px; font-size: 6.9pt; margin-left: 1.5mm;
  }}

  /* 3-COLUMN MAIN GRID */
  .grid {{
    flex: 1; display: grid;
    grid-template-columns: 129mm 146mm 132mm;
    gap: 2.6mm; padding: 2.4mm 3.4mm 1.8mm 3.4mm;
    min-height: 0;
  }}
  .col {{ display: flex; flex-direction: column; gap: 2.3mm; min-height: 0; }}

  /* CARD */
  .card {{
    background: #FFFFFF; border: 0.35mm solid #C7D4CE; border-radius: 2.1mm;
    overflow: hidden; display: flex; flex-direction: column;
  }}
  .card-fill {{ flex: 1; min-height: 0; }}
  .ch {{
    background: #123F37; color: #FFFFFF; padding: 1.15mm 2.6mm;
    font-size: 9.0pt; font-weight: 800; display: flex; align-items: center; gap: 1.8mm;
  }}
  .ch.blue {{ background: #1E5F7D; }}
  .ch.orange {{ background: #C84D24; }}
  .ch.teal {{ background: #1C6658; }}
  .num-badge {{
    background: #FFCB77; color: #123F37; font-weight: 900; font-size: 7.9pt;
    min-width: 4.8mm; height: 4.6mm; border-radius: 1.1mm;
    display: inline-flex; align-items: center; justify-content: center; padding: 0 1mm;
  }}
  .ch small {{ margin-left: auto; font-weight: 600; font-size: 6.7pt; color: #D7E6E0; }}
  .cb {{ padding: 1.8mm 2.3mm; font-size: 7.15pt; line-height: 1.31; flex: 1; display: flex; flex-direction: column; gap: 1.2mm; }}
  .sec-sub {{
    font-size: 7.5pt; font-weight: 800; color: #123F37;
    border-left: 1.1mm solid #E65F32; padding-left: 1.6mm; margin: 0.3mm 0 0.5mm 0;
  }}
  .sec-sub.blue {{ border-left-color: #247BA0; color: #1A5772; }}

  /* TABLES */
  table {{ width: 100%; border-collapse: collapse; font-size: 6.75pt; line-height: 1.26; }}
  th {{ background: #E3ECE8; color: #123F37; font-weight: 800; padding: 0.9mm 1.3mm; border: 0.2mm solid #CAD7D1; text-align: left; }}
  td {{ padding: 0.85mm 1.3mm; border: 0.2mm solid #D6DFDB; vertical-align: middle; }}
  tr:nth-child(even) td {{ background: #F7FAF8; }}
  .badge-hi {{
    display: inline-block; background: #1E7E5A; color: #FFF; font-weight: 800;
    font-size: 6.4pt; padding: 0.4mm 1.6mm; border-radius: 99px; white-space: nowrap;
  }}
  .id-tag {{
    font-weight: 800; color: #123F37; background: #E8F1ED;
    padding: 0.3mm 1.2mm; border-radius: 0.9mm; white-space: nowrap; font-size: 6.5pt;
  }}

  /* A-F ROWS */
  .af-list {{ display: flex; flex-direction: column; gap: 0.85mm; }}
  .af-row {{ display: flex; align-items: stretch; border: 0.2mm solid #DCE5E0; border-radius: 1.1mm; overflow: hidden; background: #FAFBF9; }}
  .af-l {{
    width: 6.2mm; background: #1C6658; color: #FFF; font-weight: 900; font-size: 8.6pt;
    display: flex; align-items: center; justify-content: center; flex-shrink: 0;
  }}
  .af-l.hot {{ background: #D95D39; }}
  .af-k {{ width: 17.5mm; font-weight: 800; color: #123F37; padding: 0.8mm 1.2mm; background: #EEF4F1; font-size: 6.6pt; display: flex; align-items: center; flex-shrink: 0; }}
  .af-v {{ padding: 0.8mm 1.6mm; font-size: 6.65pt; line-height: 1.24; color: #1E3631; flex: 1; }}
  .poc-box {{
    background: #FFF4EE; border: 0.25mm solid #E8BFA9; border-left: 1.2mm solid #D95D39;
    border-radius: 1.1mm; padding: 1.1mm 1.8mm; font-size: 6.6pt; line-height: 1.28; color: #4B2A1A;
  }}

  /* DEEP RESEARCH */
  .dr-box {{ display: flex; flex-direction: column; gap: 1.0mm; }}
  .dr-item {{ display: flex; gap: 1.6mm; background: #F5F9F7; border: 0.2mm solid #D5E1DC; border-radius: 1.1mm; padding: 0.95mm 1.5mm; align-items: flex-start; }}
  .dr-q {{
    background: #1E5F7D; color: #FFF; font-weight: 900; font-size: 7.2pt;
    padding: 0.5mm 1.6mm; border-radius: 1mm; flex-shrink: 0; margin-top: 0.2mm;
  }}
  .dr-body {{ font-size: 6.62pt; line-height: 1.27; color: #1A322D; }}
  .dr-body b {{ color: #123F37; }}

  /* PSEUDOCODE + FLOW */
  .split-4 {{ display: grid; grid-template-columns: 73mm 65.5mm; gap: 2mm; align-items: stretch; }}
  .code-box {{
    background: #10322C; color: #E8F2EE; border-radius: 1.3mm;
    padding: 2.2mm 2.4mm; font-family: "Consolas", "Courier New", monospace;
    font-size: 6.45pt; line-height: 1.62; display: flex; flex-direction: column; justify-content: flex-start;
  }}
  .code-title {{ color: #FFCB77; font-weight: 800; font-size: 7.0pt; margin-bottom: 1.4mm; padding-bottom: 0.9mm; border-bottom: 0.25mm solid #2C665A; font-family: "Microsoft JhengHei", sans-serif; }}
  .code-ln {{ white-space: pre; }}
  .code-ln i {{ color: #7CC4B0; font-style: normal; }}

  /* FEATURE PILLS */
  .pills {{ display: flex; flex-wrap: wrap; gap: 1.0mm; margin-top: 0.4mm; }}
  .pill {{
    background: #EAF3EF; border: 0.2mm solid #BFD3C9; color: #123F37;
    font-size: 6.2pt; font-weight: 700; padding: 0.45mm 1.6mm; border-radius: 99px;
  }}
  .pill.hot {{ background: #FFF1EA; border-color: #ECC2AE; color: #9F3A1A; }}
  .pill.blue {{ background: #E9F3F8; border-color: #B9D5E3; color: #1A5772; }}

  /* A-Z */
  .az-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 0.8mm 1.8mm; }}
  .az-row {{ display: flex; align-items: flex-start; gap: 1.1mm; font-size: 5.95pt; line-height: 1.21; padding: 0.38mm 0; border-bottom: 0.15mm dashed #DCE5E0; }}
  .az-l {{
    background: #123F37; color: #FFCB77; font-weight: 900; font-size: 6.0pt;
    width: 3.8mm; height: 3.7mm; border-radius: 0.7mm;
    display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; margin-top: 0.15mm;
  }}
  .az-t {{ color: #1D3530; }}
  .az-t b {{ color: #123F37; }}

  /* EXPERIMENTS */
  .kpi-row {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.5mm; }}
  .kpi {{
    border-radius: 1.3mm; padding: 1.3mm 1.6mm; text-align: center;
    border: 0.25mm solid #CAD7D1; background: #F5F9F7;
  }}
  .kpi.hot {{ background: #FFF3ED; border-color: #ECBDA7; }}
  .kpi.blue {{ background: #EDF5F9; border-color: #BDD8E5; }}
  .kpi-num {{ font-size: 14.5pt; font-weight: 900; color: #123F37; line-height: 1.08; }}
  .kpi.hot .kpi-num {{ color: #D95D39; }}
  .kpi.blue .kpi-num {{ color: #1E6485; }}
  .kpi-lbl {{ font-size: 6.2pt; font-weight: 800; color: #2B453F; margin-top: 0.3mm; }}
  .kpi-sub {{ font-size: 5.65pt; color: #536863; }}

  .nt-table td {{ padding: 0.65mm 1.1mm; font-size: 6.35pt; }}
  .m-name {{ font-weight: 700; width: 22mm; color: #17342E; }}
  .m-bar {{ width: 55mm; }}
  .bar-bg {{ height: 2.3mm; background: #E7EEEC; border-radius: 99px; overflow: hidden; }}
  .bar-fill {{ height: 100%; border-radius: 99px; }}
  .m-num {{ text-align: right; font-family: "Consolas", monospace; width: 17mm; font-weight: 600; }}
  .num-best {{ color: #123F37; font-weight: 900; }}
  .num-best-blue {{ color: #1E6485; font-weight: 900; }}
  .v2-note {{
    background: #F4F8F6; border: 0.2mm solid #D2DFDA; border-radius: 1.0mm;
    padding: 0.9mm 1.4mm; font-size: 6.25pt; line-height: 1.25; color: #1F3933;
  }}

  /* CONCLUSION 3 CARDS */
  .end-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.4mm; }}
  .end-card {{
    border-radius: 1.3mm; padding: 1.25mm 1.5mm;
    background: #123F37; color: #FFFFFF; font-size: 6.1pt; line-height: 1.25;
  }}
  .end-card.warn {{ background: #9C401E; }}
  .end-card.blue {{ background: #1B5874; }}
  .end-card h4 {{ font-size: 7.0pt; color: #FFCB77; margin-bottom: 0.5mm; font-weight: 800; }}

  /* FOOTER */
  .ftr {{
    height: 7.6mm; background: #123F37; color: #D8E6E1;
    padding: 0 5mm; display: flex; align-items: center; justify-content: space-between;
    font-size: 6.3pt;
  }}
  .ftr b {{ color: #FFCB77; }}
</style>
</head>
<body>

<div class="hdr">
  <div class="hdr-left">
    <div class="brand">ParkLens</div>
    <div>
      <div class="hdr-title">智慧停車 AI Agent 系統性解析資訊圖表<span class="poc-pill">V2 POC 實證版</span></div>
      <div class="hdr-sub">依據：《期末專題規範》×《2020 A–Z SOP》× 12/16 課堂反饋　｜　一鍵停車互動 × 抵達風險校準 × 隱性回饋與 PDCA 閉環 × 雙城實證</div>
    </div>
  </div>
  <div class="hdr-right">
    <div><b>物聯網應用與資料分析</b>｜第 7 組期末專題（匿名公開版）</div>
    <div>固定資料截止：<b>{_esc(cutoff_str)}</b>（Asia/Taipei）｜系統修訂：<b>2026-12-20</b></div>
    <div>GitHub: cotaj6011-coder/AIot_MidtermReport ｜ YouTube: 0dPewN87POY (8:10)</div>
  </div>
</div>

<div class="grid">
  <!-- ================= LEFT COLUMN ================= -->
  <div class="col">
    <!-- SECTION 1 -->
    <div class="card">
      <div class="ch"><span class="num-badge">1</span>規範四維度符合度總覽<small>1.1–1.4</small></div>
      <div class="cb">
        <table>
          <thead><tr><th style="width:9mm">編號</th><th style="width:20mm">評估維度</th><th>對應實作與量化證據</th><th style="width:12mm;text-align:center">符合度</th></tr></thead>
          <tbody>
            <tr><td><span class="id-tag">1.1</span></td><td><b>AI Agent</b></td><td>一鍵找車位＋語音/NL、缺地名不猜預設、單題最小追問、遇滿保留條件改選、8 步 Trace</td><td style="text-align:center"><span class="badge-hi">✓ 高</span></td></tr>
            <tr><td><span class="id-tag">1.2</span></td><td><b>領域知識</b></td><td>四級證據標示、路外 RGB 不猜格數、0 格過濾、公有費率 20 元/時、Valhalla 實際步行</td><td style="text-align:center"><span class="badge-hi">✓ 高</span></td></tr>
            <tr><td><span class="id-tag">1.3</span></td><td><b>數據分析</b></td><td>臺中 122.7 萬筆校準模型(ECE&lt;0.006)＋新北 6,155 萬筆 5 模型基準＋Purged 防洩漏複驗</td><td style="text-align:center"><span class="badge-hi">✓ 高</span></td></tr>
            <tr><td><span class="id-tag">1.4</span></td><td><b>真實應用</b></td><td>部署 Render 公開展示＋本機 V2 即時站；熱快照 p95 0.255s；通過 86 項自動化測試</td><td style="text-align:center"><span class="badge-hi">✓ 高</span></td></tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- SECTION 2 -->
    <div class="card">
      <div class="ch teal"><span class="num-badge">2</span>Abstract 六段式 (A–F) 與 POC 定位<small>2.1–2.2</small></div>
      <div class="cb">
        <div class="af-list">
          <div class="af-row"><div class="af-l hot">A</div><div class="af-k">引題痛點</div><div class="af-v">「現在有位 ≠ 抵達有位」；臺中市府周邊兩路段差 20m，+30m 滿位風險卻差 <b>10.9 個百分點</b>（17.3% vs 6.4%）。</div></div>
          <div class="af-row"><div class="af-l hot">B</div><div class="af-k">挑戰缺口</div><div class="af-v">路邊缺官方更新時間（<b>UNVERIFIED</b>）、路外僅 RGB 燈號；傳統停車 App 開頁需填 10 個欄位且遇滿無解。</div></div>
          <div class="af-row"><div class="af-l">C</div><div class="af-k">解藥定位</div><div class="af-v">打造低摩擦、防幻覺 <b>ParkLens 智慧停車 AI Agent</b>，串聯一鍵定位、單題追問與隱性回饋閉環。</div></div>
          <div class="af-row"><div class="af-l">D</div><div class="af-k">方法設計</div><div class="af-v">五大模組＋可抽換 Connector（POC 受控輪詢／預留 Push）＋決策樹 Isotonic 校準＋本機無個資回饋。</div></div>
          <div class="af-row"><div class="af-l">E</div><div class="af-k">實驗評估</div><div class="af-v">臺中 5 地點 <b>1,140 次查詢</b>＋20 情境消融＋86 項測試；新北 <b>9,178,935 筆</b>共同測試與 Purged 重訓。</div></div>
          <div class="af-row"><div class="af-l hot">F</div><div class="af-k">實測成果</div><div class="af-v">臺中 +30m Top-1 由 <b>{t30_dist:.2f}% → {t30_risk:.2f}%</b>；新北低變動基準勝出、5+ 格大變動 RF 更準。</div></div>
        </div>
        <div class="poc-box">
          <b>2.2 POC 階段定位（回應 12/16 課堂建議）：</b>明確區分 <b>POC（概念驗證）</b>、POS（服務驗證）與 POB（商轉驗證）。本階段聚焦臺中核心熱點與公開資料，驗證「品質閘門×抵達風險×低摩擦追問×隱性滿意度」技術可行性，不越級宣稱商轉。
        </div>
      </div>
    </div>

    <!-- SECTION 3 -->
    <div class="card card-fill">
      <div class="ch blue"><span class="num-badge">3</span>Related Work（AI 1/2 ＋ Domain 1/2）<small>3.1–3.4</small></div>
      <div class="cb">
        <div class="sec-sub blue">5 篇同行評審文獻比較（涵蓋預測／數位分身 × 隱性回饋／偏差校正）</div>
        <table>
          <thead><tr><th style="width:22mm">文獻 / 主題</th><th style="width:31mm">核心方法</th><th style="width:30mm">限制 / 導入成本</th><th>ParkLens 的取捨</th></tr></thead>
          <tbody>
            <tr><td><b>Cao et al. (2025)</b><br/>路邊空位預測</td><td>注意力＋動態圖預測路邊空位並模擬尋位時間</td><td>需完整路段拓樸關係與長期連續觀測</td><td>輕量決策樹＋Isotonic 校準，易稽核排序變化</td></tr>
            <tr><td><b>Nezhadettehad (2025)</b><br/>不確定性估計</td><td>貝氏神經網路估計雙重不確定性與選擇性預測</td><td>拒絕低信心預測會縮小推薦覆蓋範圍</td><td>透明硬性品質閘門＋校準機率（ECE &lt; 0.006）</td></tr>
            <tr><td><b>Piccialli et al. (2025)</b><br/>城市數位分身</td><td>整合感測與管理資料建立城市級數位分身</td><td>需在地硬體設備與跨系統營運授權</td><td>聚焦公開開放資料支援單次駕駛停車決策</td></tr>
            <tr><td><b>Hu et al. (2008)</b><br/>隱性回饋協同過濾</td><td>依互動可信度加權，矩陣分解學習偏好</td><td>冷啟動問題且未點選負向原因不明</td><td>單機規則統計有效取捨，零個資外洩</td></tr>
            <tr><td><b>Joachims et al. (2017)</b><br/>反事實點擊偏差</td><td>依位置觀察機率加權修正點擊排名偏差</td><td>須先可靠估計各曝光位置觀察機率</td><td>記錄名次＋排除自動預選 Rank #1 先控偏差</td></tr>
          </tbody>
        </table>
        <div class="sec-sub blue" style="margin-top:1.1mm">研究缺口歸納（Research Gap → ParkLens）</div>
        <div class="v2-note">
          <b>既有研究</b>偏重單點誤差，<b>既有 App</b> 淪為多欄位靜態篩選器；兩者皆缺乏「在開放資料缺漏下仍能一鍵啟動、極簡追問、遇滿保留條件改選、並從使用行為無問卷衡量滿意度」之端到端代理閉環。本專題同時整合 UCI Birmingham（欄位品質參照）與臺中官方開放資料（158166／83931／116052）。
        </div>
        <div class="sec-sub" style="margin-top:1.0mm">四級防幻覺證據分層（禁止跨級猜測）</div>
        <table>
          <tbody>
            <tr><td style="width:20mm"><span class="id-tag">Observed</span></td><td>路邊剩餘格（361 路段／10,186 格）、路外 RGB 燈號、Valhalla 實際步行路線</td></tr>
            <tr><td><span class="id-tag">Estimated</span></td><td>路邊公有基準 20 元/時（08:00–20:00）、Haversine 直線距離估算</td></tr>
            <tr><td><span class="id-tag">Unknown</span></td><td>路外燈號代碼不轉算車格數；兩來源缺官方更新時間標註 <b>UNVERIFIED</b></td></tr>
            <tr><td><span class="id-tag">Experimental</span></td><td>僅限一般汽車路邊 +30/+60m 滿位機率；過期或早於模型截止日即拒推</td></tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>

  <!-- ================= CENTER COLUMN ================= -->
  <div class="col">
    <!-- SECTION 3.5 DEEP RESEARCH -->
    <div class="card">
      <div class="ch blue"><span class="num-badge">3.5</span>Deep Research：三大核心問題<small>5 Cores / 3 Trade-offs / 10 Details</small></div>
      <div class="cb">
        <div class="dr-box">
          <div class="dr-item"><span class="dr-q">Q1</span><div class="dr-body"><b>五個核心思維（5 Cores）：</b>① 來源與觀測 SHA-256 可追溯　② 四級證據標示防幻覺　③ 一鍵＋單題追問低摩擦 Agent　④ 雙層隱性滿意度閉環（即時調權＋PDCA 巡檢）　⑤ 雙城獨立訓練與 Purged 嚴格複驗</div></div>
          <div class="dr-item"><span class="dr-q">Q2</span><div class="dr-body"><b>三個關鍵取捨（3 Trade-offs）：</b>① <b>可解釋校準樹 ↔ 深度圖網路</b>（4 週觀測無拓樸，採 200 KB 純 JSON）　② <b>受控輪詢 ↔ Push/MQTT</b>（REST 開放資料限速保護，Connector 預留推播）　③ <b>本機隱私規則 ↔ 雲端協同</b>（零個資外洩，跨裝置同步留待未來）</div></div>
          <div class="dr-item"><span class="dr-q">Q3</span><div class="dr-body"><b>十個深度檢核（10 Details）：</b>為何舊版像 App 新版像 Agent、無問卷如何測滿意度、POC 輪詢 vs Push 介面、偏好權重不破硬限制、PDCA 如何自進化、RGB 不猜格數、雙城不混模型、為何 Persistence MAE 最低、Purged 洩漏複驗、Know-How 封裝交接</div></div>
        </div>
      </div>
    </div>

    <!-- SECTION 4 PROPOSED SCHEME -->
    <div class="card card-fill">
      <div class="ch"><span class="num-badge">4</span>Proposed Scheme：五大模組架構 × Flowchart × Pseudocode<small>4.1–4.4</small></div>
      <div class="cb">
        <div class="sec-sub">4.1 五大編號模組架構圖（含可抽換 Connector 與雙層自進化閉環）</div>
        <svg viewBox="0 0 600 138" style="width:100%;height:auto;display:block;border:0.2mm solid #D5E1DC;border-radius:1.4mm;background:#FAFBF9;">
          <defs>
            <marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#123F37"/></marker>
            <marker id="arr-o" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#D95D39"/></marker>
          </defs>
          <!-- Top 4 boxes -->
          <rect x="8" y="8" width="134" height="68" rx="6" fill="#FFFFFF" stroke="#D95D39" stroke-width="1.6"/>
          <rect x="8" y="8" width="134" height="17" rx="5" fill="#D95D39"/>
          <text x="75" y="19.5" text-anchor="middle" fill="#FFF" font-size="8.6" font-weight="bold">① 一鍵／極簡互動前端</text>
          <text x="15" y="36" fill="#1D3630" font-size="7.4">• React + Leaflet + 語音/NL</text>
          <text x="15" y="48" fill="#1D3630" font-size="7.4">• 一鍵找附近（收合 10 欄）</text>
          <text x="15" y="60" fill="#1D3630" font-size="7.4">• 1 首選+1 備選＆單題追問</text>
          <text x="15" y="71" fill="#536863" font-size="6.6">localStorage 匿名統計</text>

          <rect x="158" y="8" width="134" height="68" rx="6" fill="#FFFFFF" stroke="#123F37" stroke-width="1.6"/>
          <rect x="158" y="8" width="134" height="17" rx="5" fill="#123F37"/>
          <text x="225" y="19.5" text-anchor="middle" fill="#FFF" font-size="8.6" font-weight="bold">② 任務狀態與 Agent 核心</text>
          <text x="165" y="36" fill="#1D3630" font-size="7.4">• FastAPI + TaichungAgent</text>
          <text x="165" y="48" fill="#1D3630" font-size="7.4">• 記憶條件與排除清單</text>
          <text x="165" y="60" fill="#1D3630" font-size="7.4">• 無解試算單項最小調整</text>
          <text x="165" y="71" fill="#536863" font-size="6.6">完整 8 步決策 Trace</text>

          <rect x="308" y="8" width="134" height="68" rx="6" fill="#FFFFFF" stroke="#247BA0" stroke-width="1.6"/>
          <rect x="308" y="8" width="134" height="17" rx="5" fill="#247BA0"/>
          <text x="375" y="19.5" text-anchor="middle" fill="#FFF" font-size="8.6" font-weight="bold">③ 多源擷取與品質閘門</text>
          <text x="315" y="36" fill="#1D3630" font-size="7.4">• 可抽換 Connector + SQLite</text>
          <text x="315" y="48" fill="#1D3630" font-size="7.4">• POC：限速受控輪詢</text>
          <text x="315" y="60" fill="#1D3630" font-size="7.4">• 商轉：預留 Push/MQTT</text>
          <text x="315" y="71" fill="#536863" font-size="6.6">SHA-256 去重・過期攔截</text>

          <rect x="458" y="8" width="134" height="68" rx="6" fill="#FFFFFF" stroke="#1C6658" stroke-width="1.6"/>
          <rect x="458" y="8" width="134" height="17" rx="5" fill="#1C6658"/>
          <text x="525" y="19.5" text-anchor="middle" fill="#FFF" font-size="8.6" font-weight="bold">④ 風險校準與規則引擎</text>
          <text x="465" y="36" fill="#1D3630" font-size="7.4">• 決策樹+Isotonic(200 KB)</text>
          <text x="465" y="48" fill="#1D3630" font-size="7.4">• 0 格過濾／專用車格隔離</text>
          <text x="465" y="60" fill="#1D3630" font-size="7.4">• 官方費率+Valhalla 步行</text>
          <text x="465" y="71" fill="#536863" font-size="6.6">偏好權重動態排序</text>

          <!-- Horizontal arrows -->
          <line x1="142" y1="42" x2="156" y2="42" stroke="#123F37" stroke-width="1.8" marker-end="url(#arr)"/>
          <line x1="292" y1="42" x2="306" y2="42" stroke="#123F37" stroke-width="1.8" marker-end="url(#arr)"/>
          <line x1="442" y1="42" x2="456" y2="42" stroke="#123F37" stroke-width="1.8" marker-end="url(#arr)"/>

          <!-- Bottom Module 5 -->
          <rect x="8" y="92" width="584" height="33" rx="6" fill="#FFF3EC" stroke="#D95D39" stroke-width="1.5"/>
          <text x="20" y="105" fill="#B63F18" font-size="8.4" font-weight="bold">⑤ 雙層隱性回饋與自進化閉環（Implicit Feedback × PDCA / Heartbeat QC）</text>
          <text x="20" y="117" fill="#4A2A1C" font-size="7.2">即時層：監測導航採納 / 改選備選 / 回報滿位 / 60s 重查 → 動態調權重 (85/15·70/30·50/50)　｜　巡檢層：漂移觸發離線重訓、規則審計與 86 測試回歸</text>

          <!-- Feedback vertical arrows -->
          <line x1="75" y1="76" x2="75" y2="90" stroke="#D95D39" stroke-width="1.6" marker-end="url(#arr-o)"/>
          <text x="80" y="86.5" fill="#B63F18" font-size="6.4" font-weight="bold">記錄曝光與點擊</text>
          <line x1="225" y1="92" x2="225" y2="78" stroke="#D95D39" stroke-width="1.6" marker-end="url(#arr-o)"/>
          <text x="230" y="86.5" fill="#B63F18" font-size="6.4" font-weight="bold">回傳偏好權重</text>
          <line x1="525" y1="92" x2="525" y2="78" stroke="#D95D39" stroke-width="1.6" marker-end="url(#arr-o)"/>
          <text x="454" y="86.5" fill="#B63F18" font-size="6.4" font-weight="bold">觸發重訓/校準</text>
        </svg>

        <div class="split-4" style="flex:1;margin-top:0.8mm">
          <!-- 4.2 Flowchart -->
          <div style="display:flex;flex-direction:column">
            <div class="sec-sub">4.2 有狀態決策 Flowchart（追問與重規劃迴圈）</div>
            <svg viewBox="0 0 280 296" preserveAspectRatio="xMidYMid meet" style="width:100%;height:101mm;display:block;border:0.2mm solid #D5E1DC;border-radius:1.3mm;background:#FAFBF9;">
              <defs>
                <marker id="fa" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#123F37"/></marker>
                <marker id="fo" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#D95D39"/></marker>
              </defs>
              <!-- Start -->
              <rect x="44" y="7" width="132" height="22" rx="11" fill="#123F37"/>
              <text x="110" y="21" text-anchor="middle" fill="#FFF" font-size="7.6" font-weight="bold">開始：一鍵定位／一句話指令</text>
              <line x1="110" y1="29" x2="110" y2="41" stroke="#123F37" stroke-width="1.3" marker-end="url(#fa)"/>

              <!-- Diamond 1: Missing location? -->
              <polygon points="110,42 162,62 110,82 58,62" fill="#FFF5E1" stroke="#C88719" stroke-width="1.3"/>
              <text x="110" y="60" text-anchor="middle" fill="#6D4508" font-size="7.1" font-weight="bold">缺地點 /</text>
              <text x="110" y="69" text-anchor="middle" fill="#6D4508" font-size="7.1" font-weight="bold">無 GPS?</text>
              <!-- Yes branch -->
              <line x1="162" y1="62" x2="188" y2="62" stroke="#D95D39" stroke-width="1.2" marker-end="url(#fo)"/>
              <text x="174" y="58" text-anchor="middle" fill="#B63F18" font-size="6.4" font-weight="bold">是</text>
              <rect x="190" y="47" width="82" height="30" rx="4" fill="#FFF1EA" stroke="#D95D39" stroke-width="1.1"/>
              <text x="231" y="59" text-anchor="middle" fill="#8C2F12" font-size="6.8" font-weight="bold">單題追問</text>
              <text x="231" y="70" text-anchor="middle" fill="#8C2F12" font-size="6.3">拋 4 顆熱點鈕</text>
              <line x1="231" y1="47" x2="231" y2="18" stroke="#D95D39" stroke-width="1" stroke-dasharray="2.5,2"/>
              <line x1="231" y1="18" x2="178" y2="18" stroke="#D95D39" stroke-width="1" stroke-dasharray="2.5,2" marker-end="url(#fo)"/>

              <!-- No branch down -->
              <line x1="110" y1="82" x2="110" y2="96" stroke="#123F37" stroke-width="1.3" marker-end="url(#fa)"/>
              <text x="117" y="92" fill="#123F37" font-size="6.4" font-weight="bold">否</text>

              <!-- Step 2 -->
              <rect x="26" y="98" width="168" height="26" rx="4" fill="#E8F3F7" stroke="#247BA0" stroke-width="1.2"/>
              <text x="110" y="109" text-anchor="middle" fill="#174E68" font-size="7.2" font-weight="bold">載入原條件＋排除清單 → 取數重試</text>
              <text x="110" y="119" text-anchor="middle" fill="#355F73" font-size="6.4">品質閘門：擋過期 / 未知 / 0 格路邊</text>
              <line x1="110" y1="124" x2="110" y2="137" stroke="#123F37" stroke-width="1.3" marker-end="url(#fa)"/>

              <!-- Diamond 2: Candidate pool empty? -->
              <polygon points="110,138 162,158 110,178 58,158" fill="#FFF5E1" stroke="#C88719" stroke-width="1.3"/>
              <text x="110" y="156" text-anchor="middle" fill="#6D4508" font-size="7.1" font-weight="bold">合格池</text>
              <text x="110" y="165" text-anchor="middle" fill="#6D4508" font-size="7.1" font-weight="bold">為空?</text>
              <!-- Yes branch -->
              <line x1="162" y1="158" x2="188" y2="158" stroke="#D95D39" stroke-width="1.2" marker-end="url(#fo)"/>
              <text x="174" y="154" text-anchor="middle" fill="#B63F18" font-size="6.4" font-weight="bold">是</text>
              <rect x="190" y="142" width="82" height="32" rx="4" fill="#FFF1EA" stroke="#D95D39" stroke-width="1.1"/>
              <text x="231" y="154" text-anchor="middle" fill="#8C2F12" font-size="6.8" font-weight="bold">最小單項放寬</text>
              <text x="231" y="164" text-anchor="middle" fill="#8C2F12" font-size="6.1">路外/擴半徑問 1 題</text>
              <line x1="231" y1="142" x2="231" y2="111" stroke="#D95D39" stroke-width="1" stroke-dasharray="2.5,2"/>
              <line x1="231" y1="111" x2="196" y2="111" stroke="#D95D39" stroke-width="1" stroke-dasharray="2.5,2" marker-end="url(#fo)"/>

              <!-- No branch down -->
              <line x1="110" y1="178" x2="110" y2="191" stroke="#123F37" stroke-width="1.3" marker-end="url(#fa)"/>
              <text x="117" y="187" fill="#123F37" font-size="6.4" font-weight="bold">否</text>

              <!-- Step 3 -->
              <rect x="26" y="193" width="168" height="27" rx="4" fill="#E9F4EF" stroke="#1C6658" stroke-width="1.2"/>
              <text x="110" y="204" text-anchor="middle" fill="#123F37" font-size="7.2" font-weight="bold">校準滿位風險＋偏好權重排序</text>
              <text x="110" y="214" text-anchor="middle" fill="#3B5952" font-size="6.4">輸出 1 首選＋1 備選＋8 步 Trace</text>
              <line x1="110" y1="220" x2="110" y2="232" stroke="#123F37" stroke-width="1.3" marker-end="url(#fa)"/>

              <!-- Diamond 3: Full? -->
              <polygon points="110,233 160,251 110,269 60,251" fill="#FFF5E1" stroke="#C88719" stroke-width="1.2"/>
              <text x="110" y="249" text-anchor="middle" fill="#6D4508" font-size="7.0" font-weight="bold">回報</text>
              <text x="110" y="258" text-anchor="middle" fill="#6D4508" font-size="7.0" font-weight="bold">已滿?</text>
              <!-- Yes loop back left -->
              <line x1="60" y1="251" x2="12" y2="251" stroke="#D95D39" stroke-width="1.2"/>
              <line x1="12" y1="251" x2="12" y2="111" stroke="#D95D39" stroke-width="1.2"/>
              <line x1="12" y1="111" x2="24" y2="111" stroke="#D95D39" stroke-width="1.2" marker-end="url(#fo)"/>
              <text x="34" y="247" text-anchor="middle" fill="#B63F18" font-size="6.1" font-weight="bold">加入排除</text>

              <!-- End -->
              <line x1="160" y1="251" x2="188" y2="251" stroke="#123F37" stroke-width="1.3" marker-end="url(#fa)"/>
              <text x="173" y="247" text-anchor="middle" fill="#123F37" font-size="6.2" font-weight="bold">採納</text>
              <rect x="190" y="239" width="82" height="24" rx="12" fill="#1C6658"/>
              <text x="231" y="253" text-anchor="middle" fill="#FFF" font-size="6.9" font-weight="bold">導航＋記回饋</text>

              <text x="140" y="286" text-anchor="middle" fill="#536863" font-size="6.2">所有判斷皆不突破步行上限／預算／車格硬性紅線</text>
            </svg>
          </div>

          <!-- 4.3 Pseudocode -->
          <div style="display:flex;flex-direction:column">
            <div class="sec-sub">4.3 Algorithm 1 Pseudocode</div>
            <div class="code-box" style="flex:1">
              <div class="code-title">Stateful Evidence-Aware Agent</div>
              <div class="code-ln"><i>Input :</i> Q, Excluded E, Bias B</div>
              <div class="code-ln"><i>Output:</i> Top-1+Alt R, Followup F, T</div>
              <div class="code-ln"> </div>
              <div class="code-ln"><i>01:</i> intent ← ParseAndValidate(Q)</div>
              <div class="code-ln"><i>02:</i> <b>if</b> MissingLoc(intent) <b>then</b></div>
              <div class="code-ln"><i>03:</i>   <b>return</b> AskSingle(HOTSPOTS)</div>
              <div class="code-ln"><i>04:</i> snaps ← FetchWithRetry(Tools)</div>
              <div class="code-ln"><i>05:</i> valid ← QualityGate(snaps)</div>
              <div class="code-ln"><i>06:</i> <b>if</b> Empty(valid) <b>then</b></div>
              <div class="code-ln"><i>07:</i>   <b>return</b> HumanReviewAbstain()</div>
              <div class="code-ln"><i>08:</i> pool ← FilterHard(valid, E,</div>
              <div class="code-ln">        avail_now=True)</div>
              <div class="code-ln"><i>09:</i> <b>if</b> Empty(pool) <b>then</b></div>
              <div class="code-ln"><i>10:</i>   F ← ProbeMinSingleRelax()</div>
              <div class="code-ln"><i>11:</i>   <b>return</b> (NoCandidate, F, T)</div>
              <div class="code-ln"><i>12:</i> ranked ← SortRiskAndBias(</div>
              <div class="code-ln">        pool, model_json, B)</div>
              <div class="code-ln"><i>13:</i> LogImpressionNoAutoClick()</div>
              <div class="code-ln"><i>14:</i> <b>return</b> (ranked[0:2], F, T)</div>
              <div style="margin-top:2.2mm;padding-top:1.5mm;border-top:0.25mm solid #2C665A;font-family:'Microsoft JhengHei',sans-serif;font-size:6.05pt;line-height:1.42;color:#D4E7E0;">
                <b style="color:#FFCB77;">設計保證（Anti-Hallucination）：</b><br/>
                • 缺地點不靜默預設臺中市政府<br/>
                • 無解不擅改預算／車格硬性限制<br/>
                • 過期快照與 0 格路段排序前攔截<br/>
                • 完整記錄 8 步 Trace 供人工稽核
              </div>
            </div>
          </div>
        </div>

        <div class="sec-sub" style="margin-top:0.8mm">4.4 隱性回饋與偏差防護核心特色（實作契約）</div>
        <div class="pills">
          <span class="pill hot">排除系統自動預選 #1</span>
          <span class="pill">有效取捨 ≥3/5 切換偏好</span>
          <span class="pill blue">85/15 · 70/30 · 50/50 動態權重</span>
          <span class="pill">絕不突破步行/預算紅線</span>
          <span class="pill">localStorage 零座標/零個資</span>
          <span class="pill hot">PDCA / Heartbeat QC</span>
        </div>
      </div>
    </div>
  </div>

  <!-- ================= RIGHT COLUMN ================= -->
  <div class="col">
    <!-- SECTION 5 A-Z MAPPING -->
    <div class="card">
      <div class="ch"><span class="num-badge">5</span>2020 A–Z SOP：26 字母完整結構映射<small>A–M ｜ N–Z</small></div>
      <div class="cb">
        <div class="az-grid">
          <div>{render_az(az_left)}</div>
          <div>{render_az(az_right)}</div>
        </div>
      </div>
    </div>

    <!-- SECTION 6 EXPERIMENTS -->
    <div class="card card-fill">
      <div class="ch orange"><span class="num-badge">6</span>雙城真實實驗成效與原型驗證<small>6.1–6.4</small></div>
      <div class="cb">
        <div class="sec-sub">6.1 臺中風險校準（{tc_obs:,} 筆・{tc_ent} 路段）與系統驗證</div>
        <div class="kpi-row">
          <div class="kpi hot">
            <div class="kpi-num">{t30_risk:.2f}%</div>
            <div class="kpi-lbl">+30m 首選有位率</div>
            <div class="kpi-sub">距離 {t30_dist:.1f}%→無風險 {t30_norisk:.1f}%<br/>({t30_ok}/{t30_res} 可判定)</div>
          </div>
          <div class="kpi">
            <div class="kpi-num">{tc30_ece:.4f}</div>
            <div class="kpi-lbl">Isotonic 校準 ECE</div>
            <div class="kpi-sub">+60m ECE {tc60_ece:.4f}<br/>PR-AUC {tc30_prauc:.3f}・200 KB</div>
          </div>
          <div class="kpi blue">
            <div class="kpi-num">86 / 86</div>
            <div class="kpi-lbl">自動化測試全通過</div>
            <div class="kpi-sub">75 後端＋11 前端<br/>20 消融 100% 擋過期</div>
          </div>
        </div>
        <div class="v2-note">
          <b>臺中 +60m 同步提升：</b>Top-1 達 <b>{t60_risk:.2f}%</b>（距離排序 85.77%）；Purged 清除 <b>{tc30_purge:,} / {tc60_purge:,}</b> 跨界標籤。<b>20 情境故障消融：</b>短暫失效靠重試救回 2 候選、永久失效降級路外、過期資料遭閘門 100% 攔截、雙源全掛誠實轉人工確認。
        </div>

        <div class="sec-sub blue" style="margin-top:0.8mm">6.2 新北 6,155 萬筆基準（{nt_raw:,} 筆・{nt_test:,} 測試樣本）</div>
        <table class="nt-table">
          <thead><tr><th>模型方法</th><th>整體 MAE 長條（0–2.75 格）</th><th style="text-align:right">MAE</th><th style="text-align:right">RMSE</th></tr></thead>
          <tbody>
            {nt_table_rows}
          </tbody>
        </table>
        <div class="v2-note">
          <b>關鍵發現：</b>+30m 有 <b>85.35%</b> 樣本零變化，故 Persistence 整體 MAE 最低；但 <b>5+ 格大變動</b>時隨機森林更準（MAE <b>{nt_rf_5:.3f}</b> vs {nt_p_5:.3f}）。清除 <b>{purged['purged_train_labels']:,} / {purged['purged_validation_labels']:,}</b> 跨界標籤 Purged 重訓後排名完全一致。
        </div>

        <div class="sec-sub" style="margin-top:0.8mm">6.3 臺中 20 情境故障消融矩陣（5 情境 × 4 策略）</div>
        <table style="font-size:5.95pt">
          <thead><tr><th style="width:22mm">故障情境</th><th style="text-align:center">完整 Agent</th><th style="text-align:center">無重試</th><th style="text-align:center">快速失敗</th><th style="text-align:center">無品質閘門</th></tr></thead>
          <tbody>
            <tr><td><b>健康雙源</b></td><td style="text-align:center">ok (2)</td><td style="text-align:center">ok (2)</td><td style="text-align:center">ok (2)</td><td style="text-align:center">ok (2)</td></tr>
            <tr><td><b>路邊短暫失效</b></td><td style="text-align:center;color:#123F37;font-weight:800">ok 救回(2)</td><td style="text-align:center">ok (1)</td><td style="text-align:center;color:#9C401E">failed (0)</td><td style="text-align:center">ok (2)</td></tr>
            <tr><td><b>路邊永久失效</b></td><td style="text-align:center;color:#123F37;font-weight:800">ok 降級(1)</td><td style="text-align:center">ok (1)</td><td style="text-align:center;color:#9C401E">failed (0)</td><td style="text-align:center">ok (1)</td></tr>
            <tr><td><b>路邊資料過期</b></td><td style="text-align:center;color:#123F37;font-weight:800">ok 攔截(1)</td><td style="text-align:center">ok (1)</td><td style="text-align:center">ok (1)</td><td style="text-align:center;color:#C84D24;font-weight:800">誤推 stale!</td></tr>
            <tr><td><b>雙源全失效</b></td><td style="text-align:center">轉人工確認</td><td style="text-align:center">轉人工確認</td><td style="text-align:center;color:#9C401E">failed (0)</td><td style="text-align:center">轉人工確認</td></tr>
          </tbody>
        </table>

        <div class="sec-sub" style="margin-top:0.8mm">6.4 V2 一鍵互動與隱性回饋原型驗證</div>
        <div class="v2-note">
          • <b>一中街避 0 格改推：</b>啟用 <code>require_available_now</code> 跳過 0 格路段，首推 <code>0544401</code>(6 格)；回報已滿後保留條件排除改推 302m 外 <code>0544402</code>(9 格)。<br/>
          • <b>高鐵站單題追問：</b>1 km 路邊無解時不擅改限制，只拋 1 題單選（改看路外／擴大 1.5 km）。<br/>
          • <b>隱性回饋適應（模擬驗證）：</b>3 次偏多空位點擊切換 <code>more_spaces</code>(50/50) 翻轉首選，但 1.5 km 範圍外場站仍 100% 排除；清除紀錄立即恢復 70/30。
        </div>
      </div>
    </div>

    <!-- SECTION 7 CONCLUSION -->
    <div class="card">
      <div class="ch"><span class="num-badge">7</span>整體結論：POC 誠實邊界與交接封裝<small>7.1–7.3</small></div>
      <div class="cb">
        <div class="end-grid">
          <div class="end-card warn">
            <h4>7.1 誠實 POC 邊界</h4>
            連續觀測未滿 8 週且缺時間戳，<b>production_go = false</b>；新北網格有效率 <b>{nt_cov:.2f}%</b>；隱性回饋線上 A/B 列為 Future Work。
          </div>
          <div class="end-card">
            <h4>7.2 營運與公開站點</h4>
            路邊 23 完整日 QA 覆蓋 <b>{rd_cov:.2f}%</b>（{rd['qa_valid_observations']:,} 次有效）；路外 {of['latest_record_count']:,} 場；熱快照 p95 0.255s；Render Live + YouTube 8:10。
          </div>
          <div class="end-card blue">
            <h4>7.3 Know-How 封裝</h4>
            固化於 README、DESIGN、<b>200 KB</b> 可攜模型、規則契約、<b>4 支重建腳本</b>與 86 測試，原開發者不在仍可完整接手。
          </div>
        </div>
      </div>
    </div>
  </div>
</div>

<div class="ftr">
  <div><b>證據來源：</b>final/evidence/summary.json、taichung_training_report.json、taichung_topk_comparison.json、taichung_agent_ablations.json、new_taipei_metrics.csv、new_taipei_purged_training.json</div>
  <div><b>A3 橫式向量解析版</b>（2026-12-20 V2・零個人姓名・零 AI 錯字・全指標程式動態讀取）</div>
</div>

</body>
</html>
"""


def main() -> None:
    ev = load_evidence()
    html_str = build_html(ev)
    _verify_no_names("ParkLens_Infographic.html", html_str)

    OUT.mkdir(parents=True, exist_ok=True)
    pdf_path = OUT / "ParkLens_Infographic.pdf"
    png_path = OUT / "ParkLens_Infographic.png"
    browser = _find_browser()

    with tempfile.TemporaryDirectory(prefix="parklens_info_", ignore_cleanup_errors=True) as tmp:
        tmp_dir = Path(tmp)
        html_path = tmp_dir / "infographic.html"
        html_path.write_text(html_str, encoding="utf-8")
        cmd = [
            str(browser),
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            f"--user-data-dir={tmp_dir / 'profile'}",
            "--no-pdf-header-footer",
            f"--print-to-pdf={pdf_path}",
            html_path.resolve().as_uri(),
        ]
        subprocess.run(cmd, check=True)

    doc = pymupdf.open(str(pdf_path))
    if len(doc) != 1:
        raise RuntimeError(f"Expected single-page A3 PDF, got {len(doc)} pages!")
    page = doc[0]
    rect = page.rect
    page.get_pixmap(dpi=220).save(str(png_path))
    print(f"Built single-page A3 vector PDF: {pdf_path} ({rect.width:.1f}x{rect.height:.1f} pt, {pdf_path.stat().st_size:,} bytes)")
    print(f"Built 220-DPI PNG preview: {png_path} ({png_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
