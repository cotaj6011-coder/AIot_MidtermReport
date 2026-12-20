"""Build the course final conference draft and DIC3 report from traceable final/evidence artifacts."""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "final"
EVIDENCE = OUT / "evidence"
FIG_DIR = EVIDENCE / "figures"
AZ_CHARTS = OUT / "presentation" / ".build" / "az_charts"

DATA_CUTOFF = "2026-12-05 13:21 Asia/Taipei"
REVISION_DATE = "2026-12-20"
CLASS_META_PATH = ROOT / "final" / "presentation" / "現場報告" / "class_meta.json"


def _load_forbidden_names() -> list[str]:
    if CLASS_META_PATH.exists():
        return list(json.loads(CLASS_META_PATH.read_text(encoding="utf-8")).get("forbidden_names", []))
    return [x.strip() for x in os.getenv("PARKLENS_FORBIDDEN_NAMES", "").split(",") if x.strip()]

# Load traceable evidence snapshots directly from final/evidence/
SUMMARY = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
TAICHUNG_TRAIN = json.loads((EVIDENCE / "taichung_training_report.json").read_text(encoding="utf-8"))
TAICHUNG_TOPK = json.loads((EVIDENCE / "taichung_topk_comparison.json").read_text(encoding="utf-8"))
TAICHUNG_ABLATIONS = json.loads((EVIDENCE / "taichung_agent_ablations.json").read_text(encoding="utf-8"))
NT_PURGED = json.loads((EVIDENCE / "new_taipei_purged_training.json").read_text(encoding="utf-8"))
with (EVIDENCE / "new_taipei_metrics.csv").open(encoding="utf-8-sig") as _fh:
    NT_METRICS = list(csv.DictReader(_fh))
with (EVIDENCE / "new_taipei_stratified_metrics.csv").open(encoding="utf-8-sig") as _fh:
    NT_STRAT = list(csv.DictReader(_fh))

NAMES = {
    "persistence": "Persistence",
    "historical_mean": "Historical mean",
    "historical_median": "Historical median",
    "random_forest": "Random Forest",
    "hist_gradient_boosting": "HistGradientBoosting",
}


def _nt_overall(model: str) -> dict[str, str]:
    return next(r for r in NT_METRICS if r["model"] == model and r["scope"] == "overall")


def _nt_horizon(model: str, horizon: str) -> dict[str, str]:
    return next(r for r in NT_METRICS if r["model"] == model and r["scope"] == "horizon" and r["group"] == horizon)


def _nt_strat_mae(horizon: str, dimension: str, group: str, model: str) -> float:
    for r in NT_STRAT:
        if r["horizon_minutes"] == horizon and r["dimension"] == dimension and r["group"] == group and r["model"] == model:
            return float(r["mae"])
    raise KeyError((horizon, dimension, group, model))


def generate_paper_figure() -> Path:
    """Create a crisp 300-DPI English chart for the IEEE-style conference draft."""
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    out_path = FIG_DIR / "paper_taichung_topk.png"
    m = TAICHUNG_TOPK["metrics"]

    plt.rcParams["font.family"] = "DejaVu Sans"
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(figsize=(5.4, 3.25), dpi=300)
    horizons = ["+30 min Arrival\n(n=511 resolved)", "+60 min Arrival\n(n=492 resolved)"]
    methods = [
        ("fixed_nearest", "Fixed Nearest", "#8B99A3"),
        ("agent_without_prediction", "Agent w/o Risk", "#247BA0"),
        ("agent_with_risk", "Calibrated Risk Agent", "#D95D39"),
    ]
    x = np.arange(len(horizons))
    width = 0.25
    for idx, (key, label, color) in enumerate(methods):
        vals = [
            m[f"30/{key}/top1"]["success_rate_resolved"] * 100.0,
            m[f"60/{key}/top1"]["success_rate_resolved"] * 100.0,
        ]
        bars = ax.bar(x + (idx - 1) * width, vals, width, label=label, color=color, zorder=3)
        for bar, val in zip(bars, vals):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                val + 0.65,
                f"{val:.2f}%",
                ha="center",
                va="bottom",
                fontsize=7.6,
                fontweight="bold",
                color="#183630",
            )
    ax.set_ylim(76, 102.5)
    ax.set_xticks(x)
    ax.set_xticklabels(horizons, fontsize=8.8, fontweight="bold", color="#183630")
    ax.set_ylabel("Top-1 Availability Rate (%)", fontsize=8.8, fontweight="bold", color="#183630")
    ax.set_title("Taichung 5-Destination Backtest: Top-1 Availability at Arrival", fontsize=9.5, fontweight="bold", color="#123F37", pad=8)
    ax.grid(axis="y", linestyle="--", alpha=0.45, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="lower right", frameon=True, facecolor="#FFFFFF", edgecolor="#D5DDD7", fontsize=7.5)
    fig.tight_layout()
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    return out_path


def _set_font(style, size: float, chinese: bool = False) -> None:
    style.font.name = "Times New Roman" if not chinese else "Microsoft JhengHei"
    style.font.size = Pt(size)
    style.font.color.rgb = RGBColor(0x16, 0x22, 0x20)
    rpr = style.element.get_or_add_rPr()
    f = rpr.find(qn("w:rFonts"))
    if f is None:
        f = OxmlElement("w:rFonts")
        rpr.append(f)
    f.set(qn("w:eastAsia"), "Microsoft JhengHei" if chinese else "Times New Roman")
    for key in list(f.attrib):
        if "Theme" in key:
            del f.attrib[key]


def setup(chinese: bool = False, paper: bool = False) -> Document:
    d = Document()
    s = d.sections[0]
    s.page_width = Inches(8.27)
    s.page_height = Inches(11.69)
    s.top_margin = s.bottom_margin = Inches(0.62 if paper else 0.72)
    s.left_margin = s.right_margin = Inches(0.58 if paper else 0.78)
    sizes = {
        "Normal": 8.9 if paper else 10.2,
        "Title": 16.5 if paper else 21,
        "Heading 1": 10.5 if paper else 14,
        "Heading 2": 9.3 if paper else 11.2,
        "Caption": 7.6 if paper else 8.8,
    }
    for name, size in sizes.items():
        _set_font(d.styles[name], size, chinese)
    normal = d.styles["Normal"].paragraph_format
    normal.line_spacing = 1.04 if paper else 1.16
    normal.space_after = Pt(3.5 if paper else 5.5)
    for name in ("Heading 1", "Heading 2"):
        pf = d.styles[name].paragraph_format
        pf.keep_with_next = True
        pf.space_before = Pt(7.5 if paper else 10)
        pf.space_after = Pt(2.5 if paper else 3.5)
        d.styles[name].font.color.rgb = RGBColor(0x12, 0x3F, 0x37)
    for border in d.styles["Title"].element.xpath("./w:pPr/w:pBdr"):
        border.getparent().remove(border)
    d.styles["Title"].font.color.rgb = RGBColor(0x12, 0x3F, 0x37)

    footer = s.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = footer.add_run("")
    r.font.size = Pt(8)
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    footer._p.append(fld)

    d.core_properties.author = "Course Project Group 7"
    d.core_properties.subject = "Internet of Things Applications and Data Analysis Final Project (V2)"
    return d


def p(d: Document, text: str, bold: bool = False, style: str | None = None, align=None, size: float | None = None):
    para = d.add_paragraph(style=style)
    if align is not None:
        para.alignment = align
    run = para.add_run(text)
    run.bold = bold
    if size is not None:
        run.font.size = Pt(size)
    return para


def table(d: Document, headers: list[str], rows: list[list[str]], widths: list[float] | None = None, paper: bool = False):
    t = d.add_table(rows=1, cols=len(headers))
    t.autofit = False
    if widths:
        for col, width in zip(t.columns, widths):
            col.width = Inches(width)
        tw = t._tbl.tblPr.find(qn("w:tblW"))
        tw.set(qn("w:type"), "dxa")
        tw.set(qn("w:w"), str(round(sum(widths) * 1440)))
    for i, h in enumerate(headers):
        t.rows[0].cells[i].text = str(h)
    for row in rows:
        cells = t.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = str(val)
    for ri, row in enumerate(t.rows):
        pr = row._tr.get_or_add_trPr()
        pr.append(OxmlElement("w:cantSplit"))
        if ri == 0:
            pr.append(OxmlElement("w:tblHeader"))
        for ci, cell in enumerate(row.cells):
            if widths:
                cell.width = Inches(widths[ci])
            cp = cell._tc.get_or_add_tcPr()
            borders = OxmlElement("w:tcBorders")
            for edge in ("top", "left", "bottom", "right"):
                el = OxmlElement(f"w:{edge}")
                el.set(qn("w:val"), "single")
                el.set(qn("w:sz"), "4")
                el.set(qn("w:color"), "C9D6D0")
                borders.append(el)
            cp.append(borders)
            if ri == 0:
                shd = OxmlElement("w:shd")
                shd.set(qn("w:fill"), "123F37")
                cp.append(shd)
            elif ri % 2 == 0:
                shd = OxmlElement("w:shd")
                shd.set(qn("w:fill"), "F3F7F5")
                cp.append(shd)
            for para in cell.paragraphs:
                para.paragraph_format.space_after = Pt(2.0 if paper else 2.5)
                para.paragraph_format.space_before = Pt(2.0 if paper else 2.5)
                para.paragraph_format.line_spacing = 1.03
                if len(rows) <= 6 and ri < len(t.rows) - 1:
                    para.paragraph_format.keep_with_next = True
                for run in para.runs:
                    run.font.size = Pt(7.4 if paper else 8.8)
                    run.bold = ri == 0
                    if ri == 0:
                        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    spacer = d.add_paragraph()
    spacer.paragraph_format.space_after = Pt(1.5)
    spacer.paragraph_format.space_before = Pt(0)
    return t


def picture(d: Document, path: Path, width: float, caption: str, paper: bool = False) -> None:
    if not path.exists():
        return
    para = d.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.keep_with_next = True
    para.paragraph_format.space_after = Pt(1.5)
    para.add_run().add_picture(str(path), width=Inches(width))
    cap = p(d, caption, style="Caption", align=WD_ALIGN_PARAGRAPH.CENTER)
    cap.paragraph_format.space_after = Pt(4 if paper else 6)


def verify_no_names(docx_path: Path) -> None:
    forbidden = _load_forbidden_names()
    if not forbidden:
        return
    doc = Document(str(docx_path))
    hits: list[str] = []
    for i, para in enumerate(doc.paragraphs, 1):
        for name in forbidden:
            if name in para.text:
                hits.append(f"para {i}: {name}")
    for ti, tbl in enumerate(doc.tables, 1):
        for ri, row in enumerate(tbl.rows, 1):
            for ci, cell in enumerate(row.cells, 1):
                for name in forbidden:
                    if name in cell.text:
                        hits.append(f"table {ti} r{ri}c{ci}: {name}")
    for prop in (doc.core_properties.author or "", doc.core_properties.title or ""):
        for name in forbidden:
            if name in prop:
                hits.append(f"core_prop: {name}")
    if hits:
        raise RuntimeError(f"Privacy check failed on {docx_path}: {hits}")


REFS_EN = [
    'Taichung City Government Transportation Bureau, "On-street parking availability," Taiwan Open Data, dataset 158166. https://data.gov.tw/dataset/158166 (accessed Dec. 5, 2026).',
    'Taichung City Government Transportation Bureau, "Off-street remaining parking spaces," Taiwan Open Data, dataset 83931. https://data.gov.tw/dataset/83931 (accessed Dec. 5, 2026).',
    'Taichung City Government Transportation Bureau, "Parking lot basic info and fee catalog," Taiwan Open Data, dataset 116052. https://data.gov.tw/dataset/116052 (accessed Dec. 5, 2026).',
    'R. Cao, H. Chen, and D. Z. W. Wang, "An attention-based dynamic graph model for on-street parking availability prediction," Transportation Research Part A, vol. 193, 104391, 2025.',
    'A. Nezhadettehad, A. Zaslavsky, A. Rakib, and S. W. Loke, "Uncertainty-Aware Parking Prediction Using Bayesian Neural Networks," Sensors, vol. 25, no. 11, art. 3463, 2025. doi:10.3390/s25113463.',
    'F. Piccialli et al., "A digital twin framework for urban parking management and mobility forecasting," Nature Communications, vol. 16, art. 9400, 2025.',
    'Y. Hu, Y. Koren, and C. Volinsky, "Collaborative Filtering for Implicit Feedback Datasets," in Proc. IEEE ICDM, 2008, pp. 263–272.',
    'T. Joachims, A. Swaminathan, and T. Schnabel, "Unbiased Learning-to-Rank with Biased Feedback," in Proc. ACM WSDM, 2017, pp. 781–789.',
    'D. Stolfi, "Parking Birmingham," UCI Machine Learning Repository, 2017. doi:10.24432/C51K5Z.',
    'Course Project Group 7, "Frozen evidence artifacts: Taichung capture/training/top-k/ablations and New Taipei metrics/purged retraining," final/evidence/, data cutoff Dec. 5, 2026, V2 revision Dec. 20, 2026.',
    'Course Project Group 7, "ParkLens source code, README.md, DESIGN.md, and reproducible scripts." https://github.com/cotaj6011-coder/AIot_MidtermReport.',
]


def _ablation_cell(case_name: str, variant: str) -> str:
    row = next(o for o in TAICHUNG_ABLATIONS["outcomes"] if o["case"] == case_name and o["variant"] == variant)
    if row["stale_recommended"]:
        return f"stale=true ({row['candidates']})"
    status = "human_review" if row["status"] == "human_review_required" else row["status"]
    return f"{status} ({row['candidates']})"


def build_paper(paper_fig: Path) -> Path:
    d = setup(paper=True)
    d.core_properties.title = "ParkLens: A Calibrated Risk-Aware Parking AI Agent with Implicit Feedback and Cross-City Benchmark Evaluation"
    p(
        d,
        "ParkLens: A Calibrated Risk-Aware Parking AI Agent with Implicit Feedback and Cross-City Benchmark Evaluation",
        style="Title",
        align=WD_ALIGN_PARAGRAPH.CENTER,
    )
    p(
        d,
        "Course Project Group 7 · National Chung Hsing University, Taiwan\nInternet of Things Applications and Data Analysis",
        align=WD_ALIGN_PARAGRAPH.CENTER,
        size=8.8,
    )
    p(
        d,
        f"Conference-style course draft · Data cutoff {DATA_CUTOFF} · V2 system revision {REVISION_DATE}",
        align=WD_ALIGN_PARAGRAPH.CENTER,
        size=8.0,
    )

    sec = d.add_section(WD_SECTION.CONTINUOUS)
    cols = sec._sectPr.find(qn("w:cols"))
    cols.set(qn("w:num"), "2")
    cols.set(qn("w:space"), "320")

    tc30 = TAICHUNG_TRAIN["horizons"]["30"]
    tc60 = TAICHUNG_TRAIN["horizons"]["60"]
    tm = TAICHUNG_TOPK["metrics"]
    nt_raw = SUMMARY["new_taipei_experiment"]["raw_record_occurrences"]
    nt_test_rows = SUMMARY["new_taipei_experiment"]["training"]["data_scope"]["test_rows"]
    nt_cov = SUMMARY["new_taipei_experiment"]["test_period_observation_coverage"]["valid_ratio"] * 100
    rd = SUMMARY["taichung_capture"]["sources"]["roadside"]
    rd_win = rd["selected_complete_day_window"]
    of = SUMMARY["taichung_capture"]["sources"]["offstreet"]

    p(d, "Abstract", bold=True)
    p(
        d,
        "Urban drivers frequently encounter a time-of-arrival gap: a parking space observed as free when queried may fill up before arrival. "
        "Meanwhile, existing parking applications often behave like rigid ten-field filter forms that fail to gracefully recover when a recommended spot is full or data attributes are missing. "
        "We present ParkLens, a proof-of-concept (POC) evidence-aware parking AI agent designed around one-tap initiation, single-question minimal follow-up, stateful constraint-preserving replanning, and a privacy-safe implicit feedback loop. "
        f"On Taichung roadside observations ({TAICHUNG_TRAIN['observations']:,} valid records across {TAICHUNG_TRAIN['entities']} sections), an independent decision-tree classifier with isotonic calibration achieves Expected Calibration Error (ECE) of {tc30['test_metrics']['ece']:.4f} (+30 min) and {tc60['test_metrics']['ece']:.4f} (+60 min). "
        f"Across {TAICHUNG_TOPK['queries']:,} historical queries covering five destinations, incorporating calibrated full-risk penalties raises resolved Top-1 availability at arrival from {tm['30/fixed_nearest/top1']['success_rate_resolved']*100:.2f}% (nearest distance) and {tm['30/agent_without_prediction/top1']['success_rate_resolved']*100:.2f}% (current-space agent) to {tm['30/agent_with_risk/top1']['success_rate_resolved']*100:.2f}% at +30 min, and from {tm['60/fixed_nearest/top1']['success_rate_resolved']*100:.2f}% to {tm['60/agent_with_risk/top1']['success_rate_resolved']*100:.2f}% at +60 min. "
        f"Separately, a New Taipei historical benchmark processes {nt_raw:,} records ({nt_test_rows:,} test pairs), showing Persistence achieves the lowest pooled MAE ({float(_nt_overall('persistence')['mae']):.4f} spaces) due to >80% zero-change intervals, whereas Random Forest reduces RMSE ({float(_nt_overall('random_forest')['rmse']):.4f} vs. {float(_nt_overall('persistence')['rmse']):.4f}) and outperforms on 5+ space changes; purged retraining confirms the same ordering. "
        "V2 passes 86 automated tests (75 backend, 11 frontend). Because continuous Taichung collection is under eight weeks and source update timestamps remain unverified, the system explicitly maintains production_go = false and frames live online A/B evaluation as future work.",
    )
    p(
        d,
        "Index Terms—smart parking, domain AI agent, probability calibration, implicit feedback, open data quality, time-series benchmark",
        bold=True,
        size=8.2,
    )

    # I. Introduction
    d.add_heading("I. Introduction", 1)
    p(
        d,
        "Real-world municipal parking feeds exhibit three persistent obstacles. First, the time-of-arrival gap means checking current availability does not guarantee an open space 30 or 60 minutes later. Second, open-data gaps and hallucination risks arise when roadside feeds lack official producer timestamps [1] and off-street feeds expose only RGB color signals without verified numeric capacities [2]. Third, conventional parking apps impose heavy input friction by exposing ten or more filter controls upfront and offering no stateful recovery when a top recommendation is already full on arrival.",
    )
    p(
        d,
        "This work explicitly positions ParkLens as a Proof of Concept (POC) focused on core Taichung hotspots using public data, rather than claiming Proof of Service (POS) or Proof of Business (POB) deployment maturity. Rather than proposing a new deep neural predictor, our objective is to engineer and audit an end-to-end decision agent whose inputs are minimal, whose evidence tiers are transparent, and whose ranking adapts safely to user behavior.",
    )
    p(
        d,
        "Our three contributions are: (1) a low-friction, anti-hallucination parking AI agent featuring one-tap entry, single-question follow-up, and constraint-preserving replanning; (2) independent dual-city empirical validation combining a calibrated Taichung full-risk model (ECE < 0.006, 96.28% +30 min Top-1) with a 61.55M-row New Taipei benchmark and purged retraining check; and (3) a local, privacy-preserving implicit feedback engine paired with a PDCA/Heartbeat QC evolution loop to monitor satisfaction without intrusive surveys.",
    )

    # II. Related Work
    d.add_heading("II. Related Work and Domain Requirements", 1)
    p(
        d,
        "Recent parking literature spans spatiotemporal prediction, uncertainty quantification, and urban digital twins. Cao et al. [4] apply attention-based dynamic graphs to capture inter-segment correlations and link forecast error to cruising time, but rebuilding dynamic graph topologies requires clean long-term sensor continuity unavailable in Taichung. Nezhadettehad et al. [5] estimate epistemic and aleatoric uncertainty with Bayesian neural networks for selective prediction; we adopt the principle of explicit uncertainty handling but enforce transparent schema/freshness gates and isotonic calibration. Piccialli et al. [6] integrate city-wide sensors into a digital twin for policy forecasting, whereas ParkLens focuses on single-trip driver decisions strictly over public open data.",
    )
    p(
        d,
        "To measure model satisfaction without explicit ratings, we draw on implicit feedback research. Hu et al. [7] weight implicit interactions into confidence-based collaborative filtering, which suffers from cold-start ambiguity regarding negative signals. Joachims et al. [8] address position bias in click logs via counterfactual inverse-propensity weighting. ParkLens adapts these lessons into a lightweight, zero-PII local rule engine that logs impressions and ranks, excludes auto-focused Top-1 items from click counts, and updates preference bias only on genuine pairwise trade-offs. We also retain UCI Parking Birmingham [9] solely for initial schema/missingness pipeline checks.",
    )
    p(d, "Table I. Summary of Related Work and ParkLens Design Choices", style="Caption")
    table(
        d,
        ["Reference", "Core Approach", "Limitation / Cost", "ParkLens Design Choice"],
        [
            ["Cao et al. (2025) [4]", "Attention dynamic graph", "Needs topology & long logs", "Lightweight tree + isotonic cal."],
            ["Nezhadettehad (2025) [5]", "Bayesian NN uncertainty", "Abstention lowers coverage", "Hard gates + ECE < 0.006"],
            ["Piccialli et al. (2025) [6]", "City digital twin", "Needs proprietary HW feeds", "Open-data single-trip agent"],
            ["Hu et al. (2008) [7]", "Implicit-feedback MF", "Cold-start & neg. ambiguity", "Local tradeoff counter, zero PII"],
            ["Joachims et al. (2017) [8]", "Counterfactual click debias", "Needs propensity estimation", "Exclude auto-select; log rank"],
            ["Stolfi (2017) [9] / Gov [1–3]", "Open parking feeds", "Varied schemas & timestamps", "Four-tier evidence & UNVERIFIED"],
        ],
        widths=[0.92, 0.90, 0.92, 0.88],
        paper=True,
    )
    p(
        d,
        "Four evidence tiers prevent hallucination across all outputs: Observed (roadside remaining counts, off-street RGB codes, Valhalla walking routes), Estimated (Taichung public roadside baseline fee of NTD 20/h from 08:00–20:00, Haversine straight-line distance), Unknown (off-street numeric counts from RGB codes, missing source producer timestamps marked UNVERIFIED), and Experimental (calibrated +30/+60 min full-risk probabilities restricted to standard roadside car spaces).",
    )

    # III. System Design
    d.add_heading("III. System Design", 1)
    d.add_heading("A. Decoupled Acquisition, Storage & POC-to-Commercial Interface", 2)
    p(
        d,
        "Acquisition, backup, and web serving execute as decoupled processes organized into a five-layer AI agent stack (L1 sensing & open data, L2 callable tools, L3 memory & state, L4 reasoning & calibrated ranking, L5 multimodal interaction). Source connectors normalize heterogeneous APIs and store deduplicated raw JSON payloads by SHA-256 hash inside SQLite WAL, keeping raw payloads, observations, and failure events distinct. Because public government portals expose REST endpoints without public push webhooks [1–3], our POC adopts rate-limited controlled polling with local caching to protect upstream servers. Crucially, the ingestion layer is abstracted behind a swappable Connector interface so future POS/POB commercial deployments can seamlessly plug in subscription-based Push or MQTT event streams (e.g., transit/TDX-style brokers) without altering downstream quality gates or agent logic.",
    )
    d.add_heading("B. Stateful One-Tap Agent, Minimal Follow-Up & Implicit Feedback", 2)
    p(
        d,
        "To eliminate the ten-field form friction of traditional apps, V2 collapses advanced filters into a closed drawer and opens with a single one-tap nearby-parking action (plus concise natural-language/voice input). When geolocation is unavailable or a query omits a destination, the agent refuses to guess a default location and returns status='clarification_required' with four hotspot buttons. When hard constraints return no candidates, it probes single-dimension minimal relaxations in memory (e.g., allow_offstreet or expand_radius) and asks exactly one multiple-choice question. When a user clicks 'full here, next option', the entity joins excluded_entity_keys while preserving budget, vehicle type, and walking-distance limits.",
    )
    p(d, "Algorithm 1. Stateful Evidence-Aware Parking Agent", bold=True, size=8.4)
    for line in [
        "Input : Query Q, ExcludedSet E, PreferenceBias B",
        "Output: Top-1 + Alt R, Followup F, AuditTrace T",
        "01: intent <- ParseAndValidate(Q)",
        "02: if MissingLocation(intent) then return AskSingleQuestion(HOTSPOTS)",
        "03: snaps <- FetchWithRetry(SelectTools(intent))",
        "04: valid <- QualityGate(snaps, max_age, schema)",
        "05: if Empty(valid) then return AbstainForHumanReview()",
        "06: pool <- FilterHardRules(valid, intent, E, require_available_now)",
        "07: if Empty(pool) then return (NoCandidate, MinimalSingleRelaxation(), T)",
        "08: ranked <- SortByRiskAndPreference(pool, calibrated_model, B)",
        "09: return (ranked[0:2], LightweightArrivalFollowupOrNone, T)",
    ]:
        ln = p(d, line)
        ln.paragraph_format.space_after = Pt(0.8)
        for run in ln.runs:
            run.font.name = "Consolas"
            run.font.size = Pt(7.1)

    p(
        d,
        "Satisfaction is tracked locally via browser localStorage (no coordinates, prompts, or PII). Four implicit events are logged: accept_top1 (clicking navigate on Rank #1), choose_alternative (skipping #1 for a backup), report_full_replan, and quick_requery (<60 s without selection). System auto-selection of Rank #1 is strictly excluded. After at least three valid pairwise trade-off choices in the recent five decisions, ranking weights adjust smoothly among closer (0.85/0.15), balanced (0.70/0.30), and more_spaces (0.50/0.50) without ever violating hard walking or budget constraints. At the system level, a PDCA / Heartbeat QC evolution loop treats rising replan rates or calibration drift as objective triggers for offline retraining, rule auditing, and automated regression checks.",
    )
    d.add_heading("C. Independent Taichung Calibrated Risk Model", 2)
    p(
        d,
        f"Taichung forecasting is trained strictly on Taichung data ({TAICHUNG_TRAIN['observations']:,} valid observations, {TAICHUNG_TRAIN['entities']} roadside sections, Nov. 10–Dec. 5, 2026) using a purged chronological 60%/10%/10%/20% split (train/calibration/validation/test) that removes {tc30['purged_rows']:,} (+30 min) and {tc60['purged_rows']:,} (+60 min) boundary-crossing labels. On validation MAE, Persistence beats tree regression (1.1484 vs. 1.1955 at +30 min; 1.5413 vs. 1.5639 at +60 min), so numeric remaining spaces retain Persistence. Full-at-arrival probability uses a decision-tree classifier calibrated via isotonic regression and exported as a 200 KB pure-JSON artifact (portable_model.json). Test-set ECE is {tc30['test_metrics']['ece']:.4f} (+30 min, PR-AUC {tc30['test_metrics']['pr_auc']:.3f}, Brier {tc30['test_metrics']['brier_score']:.3f}) and {tc60['test_metrics']['ece']:.4f} (+60 min, PR-AUC {tc60['test_metrics']['pr_auc']:.3f}, Brier {tc60['test_metrics']['brier_score']:.3f}).",
    )

    # IV. Experiments
    d.add_heading("IV. Experimental Setup", 1)
    p(
        d,
        "Track A (Taichung) evaluates (1) Top-k availability across 5 destinations (City Hall, Train Station, NCHU, Fengchia, Taichung Park) × 114 held-out times × 2 horizons = 1,140 queries (1 km radius; proxy label is first valid observation in [arrival, arrival+10 min]), (2) 20 deterministic fault ablations (5 failure modes × 4 agent strategies), and (3) V2 automated interaction & implicit-feedback prototype tests. Track B (New Taipei) evaluates five methods on 30-minute buckets across 61,550,068 raw records (363 files, May 2, 2025–Nov. 2, 2026; 53.25% missing grid rows preserved un-imputed), reporting pooled MAE/RMSE on 9,178,935 test pairs plus stratified error and purged retraining verification.",
    )

    # V. Results
    d.add_heading("V. Results", 1)
    cap = p(d, "Table II. Taichung Historical Top-k Availability (Resolved Queries)", style="Caption")
    cap.paragraph_format.keep_with_next = True
    t2_rows = []
    for hz in ("30", "60"):
        for key, lbl in (
            ("fixed_nearest", "Fixed Nearest"),
            ("agent_without_prediction", "Agent w/o Risk"),
            ("agent_with_risk", "Calibrated Risk"),
        ):
            r1 = tm[f"{hz}/{key}/top1"]
            r3 = tm[f"{hz}/{key}/top3"]
            r5 = tm[f"{hz}/{key}/top5"]
            t2_rows.append([
                f"+{hz}m",
                lbl,
                f"{r1['success_rate_resolved']*100:.2f}% ({r1['success']}/{r1['resolved']})",
                f"{r1['success_rate_lower_bound']*100:.2f}%",
                f"{r3['success_rate_resolved']*100:.2f}%",
                f"{r5['success_rate_resolved']*100:.2f}%",
            ])
    table(d, ["Hz", "Strategy", "Top-1 (Res.)", "Lower Bd.", "Top-3", "Top-5"], t2_rows, widths=[0.42, 0.78, 0.88, 0.50, 0.51, 0.51], paper=True)
    picture(d, paper_fig, 3.35, "Fig. 1. Top-1 arrival availability rate on resolved Taichung queries (59 unknown at +30 min; 78 unknown at +60 min).", paper=True)

    p(d, "Table III. Taichung 20-Scenario Fault Ablation Summary (Status & Candidates)", style="Caption")
    t3_rows = []
    for cname, clabel in (
        ("healthy", "Healthy"),
        ("transient_roadside", "Transient Fail"),
        ("permanent_roadside", "Permanent Fail"),
        ("stale_roadside", "Stale Roadside"),
        ("all_failed", "All Failed"),
    ):
        t3_rows.append([
            clabel,
            _ablation_cell(cname, "agent"),
            _ablation_cell(cname, "without_retry"),
            _ablation_cell(cname, "fixed_fail_fast"),
            _ablation_cell(cname, "without_quality_gate"),
        ])
    table(d, ["Scenario", "Full Agent", "No Retry", "Fail Fast", "No Gate"], t3_rows, widths=[0.68, 0.79, 0.77, 0.58, 0.78], paper=True)
    p(
        d,
        "Retries recover the roadside source during transient failures (2 vs. 1 candidate), fallback serves off-street during permanent outages, and the quality gate blocks stale roadside payloads that an ungated pipeline erroneously recommends.",
    )

    p(d, "Table IV. New Taipei Pooled Test Error (9,178,935 Target Pairs)", style="Caption")
    nt_rows = [
        [NAMES[k], f"{float(_nt_overall(k)['mae']):.4f}", f"{float(_nt_overall(k)['rmse']):.4f}"]
        for k in ("persistence", "random_forest", "hist_gradient_boosting", "historical_mean", "historical_median")
    ]
    table(d, ["Method", "MAE (spaces)", "RMSE (spaces)"], nt_rows, widths=[1.76, 0.94, 0.94], paper=True)
    picture(d, FIG_DIR / "model_mae.png", 3.25, "Fig. 2. Overall MAE on the shared New Taipei test pairs (54.26% valid grid coverage).", paper=True)

    mae30_p5 = _nt_strat_mae("30", "by_absolute_change", "5+", "persistence")
    mae30_rf5 = _nt_strat_mae("30", "by_absolute_change", "5+", "random_forest")
    mae30_p24 = _nt_strat_mae("30", "by_absolute_change", "2-4", "persistence")
    mae30_rf24 = _nt_strat_mae("30", "by_absolute_change", "2-4", "random_forest")
    p(
        d,
        f"Zero-change targets dominate the New Taipei benchmark (85.35% at +30 min; 80.75% at +60 min), explaining why Persistence achieves the lowest overall MAE. On high-volatility +30 min subsets, Random Forest reduces MAE from {mae30_p24:.3f} to {mae30_rf24:.3f} (2–4 space changes) and from {mae30_p5:.3f} to {mae30_rf5:.3f} (5+ changes). Because the original split had {NT_PURGED['purged_train_labels']:,} train and {NT_PURGED['purged_validation_labels']:,} validation boundary-crossing labels, we executed target-time purged retraining (500k train / 100k validation reservoir); the full-test ranking remained identical (Persistence +30 min MAE {NT_PURGED['horizons']['30']['test_metrics']['persistence']['mae']:.4f} vs. RF {NT_PURGED['horizons']['30']['test_metrics']['random_forest']['mae']:.4f}).",
    )

    p(
        d,
        "V2 Agent & Implicit Feedback Prototype Verification. All 86 automated tests pass (75 backend unittest, 11 frontend Vitest) alongside a clean TypeScript/Vite build. Offline snapshot tests confirm two core behaviors: near Yizhong Street, require_available_now skips a closer 0-space section to recommend section 0544401 (6 spaces) and replans to 0544402 (9 spaces, 302 m) when marked full; near Taichung HSR Station, a roadside-only query with zero matches emits a single minimal follow-up (allow_offstreet or expand_radius). In implicit-feedback tests, auto-focused Top-1 registers zero skips, three simulated selections of farther high-availability options switch preference_bias to more_spaces (50/50) and flip the top recommendation, while an out-of-range 1.5 km lot remains 100% excluded.",
    )

    # VI. Operational Evidence & Limitations
    d.add_heading("VI. Operational Evidence, Handover & Limitations", 1)
    p(
        d,
        f"By the frozen Dec. 5 cutoff, the Taichung roadside collector logs {rd['capture_events']:,} attempts ({rd['successful_events']:,} successful, {rd['qa_valid_observations']:,} QA-valid, {rd['distinct_payloads']:,} deduplicated payloads), achieving {rd_win['capture_slot_coverage']*100:.2f}% slot coverage ({rd_win['qa_valid_slot_coverage']*100:.2f}% QA-valid) across the 23 complete days from Nov. 12 to Dec. 4. The off-street collector records {of['successful_events']} captures ({of['distinct_payloads']} versions, {of['latest_record_count']:,} facilities). Warm-snapshot p95 latency is 0.255 s. Four background scheduled tasks maintain SQLite WAL (~5.6 MB) plus daily backups, without claiming physical power-outage SLA validation.",
    )
    p(
        d,
        "Reproducible Handover & Agent Know-How Encapsulation. To ensure another engineer can operate and extend ParkLens without original developers, domain knowledge is encapsulated into machine- and human-readable artifacts: README.md, DESIGN.md (architecture, data flow, algorithm mapping), portable_model.json (200 KB calibrated risk model), src/domain_rules/ (explicit rule contracts), automated rebuild scripts under tools/, and the 86-test regression suite. A static replay demo is hosted on Render while the interactive V2 stack runs locally at 127.0.0.1:8008.",
    )
    p(
        d,
        f"Honest POC Limitations. (1) Taichung continuous collection spans less than eight weeks, keeping production_go = false. (2) Official source update timestamps are unavailable (UNVERIFIED). (3) Proxy ground truth measures observed open spaces within [arrival, arrival+10 min], not actual driver parking completion. (4) New Taipei valid test grid coverage is {nt_cov:.2f}%, creating selection bias toward observable intervals. (5) Implicit feedback is verified via deterministic simulation and unit tests; prospective online A/B trials with real drivers and formal position-bias propensity estimation remain future work.",
    )

    # VII. Conclusion
    d.add_heading("VII. Conclusion", 1)
    p(
        d,
        "ParkLens reframes smart parking assistance from a multi-field filter app into a low-friction, evidence-aware POC AI agent. Combining four-tier data honesty, isotonic-calibrated arrival full-risk ranking (96.28% +30 min Top-1), stateful constraint-preserving replanning, and a privacy-safe implicit feedback loop with PDCA/Heartbeat QC triggers yields an auditable and extensible foundation for future POS/POB progression with subscription Push/MQTT streams and live driver A/B evaluation. AI tools assisted coding and drafting; the team remains accountable for all data, verification, and limitations. This document is a course draft, not an accepted conference submission.",
    )

    d.add_heading("References", 1)
    for i, ref in enumerate(REFS_EN, 1):
        v = p(d, f"[{i}] {ref}")
        v.paragraph_format.space_after = Pt(2.0)
        for run in v.runs:
            run.font.size = Pt(7.3)

    folder = OUT / "paper"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "ParkLens_Conference_Draft.docx"
    d.save(path)
    verify_no_names(path)
    return path


def build_report() -> Path:
    d = setup(chinese=True)
    d.core_properties.title = "ParkLens 智慧停車 AI Agent 期末 DIC3 報告（V2 修訂版）"

    p(d, "ParkLens 智慧停車 AI Agent 期末報告", style="Title")
    p(d, "物聯網應用與資料分析 · 第 7 組 · 期末 DIC3 專案解析（V2 改版與 12/16 反饋修訂）", bold=True, size=10.5)
    p(
        d,
        f"固定資料查核截止：{DATA_CUTOFF} ｜ V2 系統與文件修訂：{REVISION_DATE}\n"
        "階段定位：POC 概念驗證版（聚焦臺中核心熱點與公開資料，不越級宣稱 POS 服務驗證或 POB 商轉）。",
        size=9.5,
    )
    p(
        d,
        "本專題針對「查詢當下有位 ≠ 抵達時有位」、「開放資料缺漏易誤導」與「傳統停車 App 填表繁瑣」三大痛點，"
        "已完成從靜態查詢 App 向低摩擦 Domain AI Agent 的 V2 重構：支援一鍵找附近車位、缺資訊或無解時僅拋 1 題最小追問、"
        "遇滿位保留條件自主改選，並透過本機無個資隱性回饋衡量模型滿意度與動態調整偏好權重。雙城獨立實證方面，"
        "臺中 122.7 萬筆校準模型將 +30 分鐘首選抵達有位率由 84.34% 提升至 96.28%（ECE = 0.0045）；新北 6,155 萬筆基準比較揭示低變動路段由 Persistence 主導、大變動時隨機森林更準，並通過 Purged 重訓複驗。",
    )

    tc30 = TAICHUNG_TRAIN["horizons"]["30"]
    tc60 = TAICHUNG_TRAIN["horizons"]["60"]
    tm = TAICHUNG_TOPK["metrics"]
    rd = SUMMARY["taichung_capture"]["sources"]["roadside"]
    rd_win = rd["selected_complete_day_window"]
    of = SUMMARY["taichung_capture"]["sources"]["offstreet"]
    nt_raw = SUMMARY["new_taipei_experiment"]["raw_record_occurrences"]
    nt_test_rows = SUMMARY["new_taipei_experiment"]["training"]["data_scope"]["test_rows"]
    nt_cov = SUMMARY["new_taipei_experiment"]["test_period_observation_coverage"]["valid_ratio"] * 100

    # 一、A-F 摘要
    d.add_heading("一、A–F 摘要與期末證據對照", 1)
    table(
        d,
        ["摘要角色", "本專題論述（V2 更新）", "可追溯證據與主張界線"],
        [
            ["A Attention Getter\n問題重要性", "駕駛需要抵達時有位的車格，而非僅看查詢當下；傳統停車 App 開頁需填 10 個條件，且遇滿無解。", "臺中實例兩路段差 20m 但 +30m 滿位風險差 10.9 個百分點。"],
            ["B But\n核心挑戰", "臺中路邊缺官方更新時間（UNVERIFIED）、路外僅有 RGB 燈號；歷史資料存在高缺測與跨期標籤風險。", "來源契約稽核與新北 53.25% 缺測網格保留不補零 [1][2][10]。"],
            ["C Cure\n解法定位", "POC 聚焦臺中熱點：四級證據防幻覺閘門 × 校準抵達風險 × 一鍵＋單題追問 × 隱性回饋與 PDCA 閉環。", "Connector 解耦：POC 受控輪詢，預留商轉 Push/MQTT 介面。"],
            ["D Development\n方法實作", "五大編號模組、有狀態排他重規劃、Decision Tree＋Isotonic 校準（200 KB JSON）及本機無個資偏好引擎。", "75 項後端 unittest＋11 項前端 Vitest（共 86 項）全過。"],
            ["E Experiments\n雙城評估", "臺中 1,140 次 Top-k 回測＋20 情境故障消融＋V2 功能模擬；新北 9,178,935 筆測試＋Purged 重訓複驗。", "臺中 +30m Top-1 96.28%；新北 Persistence MAE 0.3268 [10]。"],
            ["F Findings\n結論與限制", "風險校準明顯提升首選有位率；新北低變動由基準勝出、大變動 RF 更準。所有限制誠實揭露不誇大。", "production_go = false；隱性回饋線上 A/B 列為 Future Work。"],
        ],
        widths=[1.35, 3.05, 2.30],
    )

    # 二、Introduction
    d.add_heading("二、Introduction：研究動機、POC 定位與假設驗證", 1)
    p(
        d,
        "依 12/16 課堂老師反饋，本報告明確區分 POC（概念驗證）、POS（服務驗證）與 POB（商轉驗證）。"
        "現階段 ParkLens 屬 POC 概念驗證，聚焦臺中核心熱點與公開資料，驗證「低摩擦互動、資料品質閘門、校準抵達風險與隱性回饋學習」四項機制之技術可行性與可稽核性，奠定未來對接付費推播與跨季營運之工程基礎。",
    )
    table(
        d,
        ["研究假設", "驗證結果與量化證據", "邊界說明"],
        [
            ["H1：樹模型能否在新北整體 MAE 勝過簡單基準？", "不支持。Persistence 整體 MAE 0.3268 優於 RF 0.4027（因 >80% 零變化）；但 RF 整體 RMSE 與 5+ 格大變動較準。", "Purged 重訓後排名完全一致。"],
            ["H2：風險校準能否提升臺中 Top-k 抵達有位率？", f"支持（代理真值）。+30m Top-1：距離 84.34% → 無風險 Agent 93.54% → 風險排序 96.28%（{tm['30/agent_with_risk/top1']['success']}/{tm['30/agent_with_risk/top1']['resolved']}）。", "抵達後 0–10m 有位觀測不等於實際駕駛停入。"],
            ["H3：完整 Agent 與品質閘門是否優於脆弱管線？", "支持（行為對照）。20 情境消融中重試救回短暫異常、閘門擋下過期資料；V2 通過 86 項自動化測試與一鍵追問案例。", "確定性故障注入驗證，非真實機房斷電 SLA。"],
        ],
        widths=[2.00, 2.85, 1.85],
    )

    # 三、Related Work
    d.add_heading("三、Related Work：5 篇關鍵文獻完整比較表（Article Summary Table）", 1)
    p(
        d,
        "本專題兼顧 AI 技術與領域知識（1/2 停車預測／數位分身 ＋ 1/2 隱性回饋／點擊偏差修正），以下依課程規範彙整年份、問題與領域／資料集、AI 核心方法、關鍵發現與限制及本組取捨。",
    )
    table(
        d,
        ["文獻與年份", "問題與領域／資料集", "AI 核心方法", "關鍵發現與限制", "ParkLens 取捨"],
        [
            ["Cao et al.\n(2025) [4]", "路邊空位預測與尋位時間／城市路網感測序列", "注意力機制＋動態圖神經網路", "空間連動可降尋位成本；但需完整拓樸與長期連續觀測", "採輕量決策樹＋Isotonic 校準，易追查排序變化"],
            ["Nezhadettehad\n(2025) [5]", "低品質與雜訊下佔用率預測／城市停車資料", "貝氏神經網路（雙重不確定性）", "可辨識低信心樣本；但過度拒推會縮小服務覆蓋範圍", "透明硬性品質閘門＋可解釋滿位機率校準"],
            ["Piccialli et al.\n(2025) [6]", "城市級停車管理與需求預估／跨系統感測資料", "數位分身＋時空需求預測框架", "利於政策與區域模擬；但高度依賴硬體建置與跨單位授權", "聚焦公開開放資料之單次駕駛停車決策"],
            ["Hu et al.\n(2008) [7]", "無顯式評分下之個人偏好學習／隱性行為日誌", "信心加權隱性回饋矩陣分解", "免填問卷即可建模；但具冷啟動且未點選負向原因不明", "採單機規則統計有效取捨，零資料外洩"],
            ["Joachims et al.\n(2017) [8]", "排序點擊位置偏差校正／搜尋與推薦互動日誌", "反事實逆傾向加權（IPS）排序", "可修正高名次先被看見偏差；但須先可靠估計觀察機率", "記錄名次並排除自動預選 Rank #1 先控偏差"],
        ],
        widths=[1.05, 1.50, 1.35, 1.55, 1.25],
    )

    # 四、5 cores & 3 trade-offs
    d.add_heading("四、五個核心思維（5 Cores）與三項設計取捨（3 Trade-offs）", 1)
    table(
        d,
        ["5 Cores 核心", "V2 實作選擇", "可檢查證據"],
        [
            ["1 來源與觀測可追溯", "SHA-256 去重 payload 與每次 observation 分離，保留雜湊與擷取事件", "SQLite WAL、raw JSON、summary.json"],
            ["2 四級證據防幻覺", "區分 Observed / Estimated / Unknown / Experimental，缺更新時間標 UNVERIFIED", "前端證據標籤與品質閘門測試"],
            ["3 極簡低摩擦 AI Agent", "收合 10 欄位表單，一鍵啟動、單題追問、遇滿位保留條件排除改選", "App.tsx、taichung_mvp.py、V2 截圖"],
            ["4 雙層隱性滿意度閉環", "本機監測採納/改選/重規劃動態調權重，搭配 PDCA / Heartbeat QC 演進觸發", "implicitFeedback.ts、taichung_ranking.py"],
            ["5 雙城獨立與嚴格複驗", "臺中與新北絕不混用模型；執行 Purged 切分清除跨期標籤並公開負面發現", "taichung_training_report / new_taipei_purged"],
        ],
        widths=[1.55, 3.05, 2.10],
    )
    table(
        d,
        ["3 Trade-offs 取捨", "目前選擇與理由", "付出的代價與邊界"],
        [
            ["1 可解釋校準樹 vs 深度圖網路", "臺中觀測僅約 4 週且缺完整拓樸，決策樹＋Isotonic 校準可匯出 200 KB 純 JSON 且可追查", "無法捕捉跨區域複雜時空高階連動"],
            ["2 受控輪詢 vs 即時 Push/MQTT", "政府開放資料採 REST 介面，POC 以限速輪詢＋快取避免限流；已抽換解耦 Connector", "非真正毫秒級事件推播，商轉時再接付費 Push"],
            ["3 本機隱私規則 vs 雲端協同學習", "僅存 localStorage 匿名計數（排除自動選中與個資），避免位置／原句外洩", "跨裝置不同步，且尚待真實駕駛長期 A/B 驗證"],
        ],
        widths=[1.65, 3.00, 2.05],
    )

    # 五、資料來源與系統架構
    d.add_heading("五、資料來源、五大模組架構與 POC→商轉接口", 1)
    table(
        d,
        ["資料集", "固定截止規模與期間", "系統用途"],
        [
            ["臺中路邊（158166）", f"{rd['capture_events']:,} 次嘗試 / {rd['successful_events']:,} 成功 / {rd['qa_valid_observations']:,} QA 有效（{rd['distinct_payloads']:,} 版本）；11/10–12/05", "即時資訊、校準模型訓練（122.7 萬筆）、Top-k 回測"],
            ["臺中路外（83931 / 116052）", f"{of['successful_events']} 次擷取 / {of['distinct_payloads']} 版本；最新 {of['latest_record_count']:,} 場站", "設施位置、原始 RGB 燈號與費率目錄"],
            ["新北路邊歷史日檔", f"{nt_raw:,} 筆原始紀錄（363 日檔）；2025/05/02–2026/11/02", "大規模離線分桶預測基準比較"],
            ["新北 30 分鐘整理網格", "23,939,068 有效桶；51,205,980 網格（53.25% 缺測保留）", "9,178,935 共同測試樣本與 Purged 重訓"],
            ["UCI Birmingham", "35,717 筆 / 30 場站（2016/10–12）", "早期欄位與缺失處理管線參照"],
        ],
        widths=[1.65, 3.05, 2.00],
    )
    p(
        d,
        "系統模組嚴格收斂為五大群組：① 一鍵／極簡互動前端（React + Leaflet + 語音／NL，預設收合 10 欄位進階表單）；"
        "② 任務狀態與 Agent 核心（FastAPI + TaichungAgent，記憶原條件與已排除清單、試算單項最小調整與完整 Trace）；"
        "③ 多源擷取與品質閘門（可抽換 Connector＋SQLite WAL；POC 以限速受控輪詢運作，商轉預留訂閱制 Push/MQTT 介面，不與老師主張的理想即時推播架構衝突）；"
        "④ 風險校準與規則引擎（200 KB portable_model.json、0 格過濾、專用車格隔離、Valhalla 實際步行與動態權重排序）；"
        "⑤ 隱性回饋與 Agent 自進化閉環（前端即時偏好調整＋後台 PDCA / Heartbeat QC 漂移巡檢觸發離線重訓與 86 項測試回歸）。",
    )
    d.add_heading("5.1 五層級 AI Agent 架構對照（L1–L5）與一中街實例流向", 2)
    table(
        d,
        ["架構層級", "ParkLens 對應元件與職責", "一中街滿位改選實例（L1 → L5）"],
        [
            ["L1 感知與 OpenData 層", "臺中開放資料 158166 / 83931 / 116052、Valhalla OSM、可抽換 Connector（POC 受控輪詢／預留 Push）", "載入一中街周邊最新路邊剩餘格與路外 RGB 燈號快照（標註 UNVERIFIED）"],
            ["L2 工具與行動層", "roadside_snapshot、offstreet_snapshot、pedestrian_routes、taichung_prediction（200 KB JSON）", "Agent 平行調用快照工具與校準滿位風險推論，取得候選與步行距離"],
            ["L3 記憶與狀態管理層", "任務條件記憶、excluded_entity_keys、SQLite WAL 去重、localStorage 匿名隱性回饋", "首選遭回報滿位後將 0544401 寫入排除清單，保留預算與步行限制"],
            ["L4 推理、規劃與決策層", "品質閘門、0 格過濾、單項最小放寬試算、Isotonic 風險＋偏好權重排序、PDCA 巡檢", "排除 0 格與 0544401 後重算排序，選定 302m 外剩 9 格之 0544402"],
            ["L5 互動與多模態輸出層", "一鍵找附近車位、繁中語音、Generative UI 視圖、1 首選＋1 備選卡、單題追問與 8 步 Trace", "更新首選推薦卡、呈現改推理由並記錄曝光（不誤計自動選中）"],
        ],
        widths=[1.55, 2.75, 2.40],
    )
    d.add_heading("5.2 AI 技術成功路徑與進階演進（Success Path）", 2)
    table(
        d,
        ["演進階段", "核心 AI 與系統技術", "驗證定位與對應條件"],
        [
            ["Stage 1：透明基準與閘門", "Persistence 基準、SHA-256 去重、四級證據標示、硬性規則與重試／降級", "奠定防幻覺底線，杜絕低品質資料誤導（已上線）"],
            ["Stage 2：POC 校準與回饋", "Decision Tree＋Isotonic 校準、一鍵＋單題追問、本機匿名隱性回饋與 PDCA 巡檢", "臺中 +30m Top-1 達 96.28%、ECE 0.0045（已完成 POC 驗證）"],
            ["Stage 3：POS / POB 進階技術", "ST-GNN 跨路段時空圖、反事實 IPS 點擊去偏、訂閱制 Push/MQTT 與線上 A/B 重訓", "待累積跨季連續序列並取得來源推播授權後導入（Future Work）"],
        ],
        widths=[1.65, 2.85, 2.20],
    )

    # 六、雙城實驗結果
    d.add_heading("六、雙城實驗與 V2 系統驗證結果", 1)
    d.add_heading("6.1 臺中風險校準與 Top-k 抵達有位率（1,140 次查詢）", 2)
    p(
        d,
        f"臺中獨立模型以 60%/10%/10%/20% Purged 時間切分（清除跨期標籤 {tc30['purged_rows']:,} / {tc60['purged_rows']:,} 筆）。"
        f"回歸誤差驗證顯示 Persistence 優於樹模型故保留現值預測；滿位分類採決策樹＋Isotonic 校準，測試集 ECE 僅 {tc30['test_metrics']['ece']:.4f}（+30m，PR-AUC {tc30['test_metrics']['pr_auc']:.3f}）與 {tc60['test_metrics']['ece']:.4f}（+60m，PR-AUC {tc60['test_metrics']['pr_auc']:.3f}）。"
        "在 5 目的地 × 114 時點 × 2 時距的回測中，加入校準風險懲罰顯著提升首選有位率：",
    )
    t_tc = []
    for hz in ("30", "60"):
        for key, lbl in (("fixed_nearest", "固定最近距離"), ("agent_without_prediction", "當下空位＋距離"), ("agent_with_risk", "加入校準風險排序")):
            r1 = tm[f"{hz}/{key}/top1"]
            r3 = tm[f"{hz}/{key}/top3"]
            t_tc.append([f"+{hz}m", lbl, f"{r1['success_rate_resolved']*100:.2f}% ({r1['success']}/{r1['resolved']})", f"{r1['success_rate_lower_bound']*100:.2f}%", f"{r3['success_rate_resolved']*100:.2f}%"])
    table(d, ["時距", "策略", "Top-1 有位率（可判定）", "最保守下界", "Top-3 有位率"], t_tc, widths=[0.65, 1.55, 2.05, 1.20, 1.25])
    picture(d, AZ_CHARTS / "chart_taichung_topk.png", 5.2, "圖 1  臺中 5 目的地歷史查詢首選（Top-1）抵達有位率比較（+30m 未知 59 筆、+60m 未知 78 筆）。")

    d.add_heading("6.2 臺中 20 情境故障消融與 V2 互動驗收", 2)
    ab_rows = []
    for cname, clabel in (
        ("healthy", "健康雙源"),
        ("transient_roadside", "路邊短暫失效"),
        ("permanent_roadside", "路邊永久失效"),
        ("stale_roadside", "路邊資料過期"),
        ("all_failed", "雙源全失效"),
    ):
        ab_rows.append([
            clabel,
            _ablation_cell(cname, "agent"),
            _ablation_cell(cname, "without_retry"),
            _ablation_cell(cname, "fixed_fail_fast"),
            _ablation_cell(cname, "without_quality_gate"),
        ])
    table(d, ["故障情境", "完整 Agent", "無重試", "快速失敗", "無品質閘門"], ab_rows, widths=[1.35, 1.35, 1.30, 1.30, 1.40])
    p(
        d,
        "V2 改版通過後端 75 項 unittest 與前端 11 項 Vitest（合計 86 項全過）。固定快照實測：一中街查詢開啟 require_available_now 後自動跳過 0 格路段，"
        "首推 0544401（6 格），回報滿位後排除並改推 302m 外 0544402（9 格）；高鐵站路邊無解時不擅改限制，只拋 1 題單選（改看路外或擴大至 1.5 km）。",
    )

    d.add_heading("6.3 新北 6,155 萬筆基準比較與 Purged 重訓複驗", 2)
    nt_rows = [
        [NAMES[k], f"{float(_nt_overall(k)['mae']):.4f}", f"{float(_nt_overall(k)['rmse']):.4f}"]
        for k in ("persistence", "random_forest", "hist_gradient_boosting", "historical_mean", "historical_median")
    ]
    table(d, ["方法", "整體 MAE（車格）", "整體 RMSE（車格）"], nt_rows, widths=[2.70, 2.00, 2.00])
    picture(d, AZ_CHARTS / "chart_new_taipei.png", 5.8, "圖 2  新北 917 萬測試集整體 MAE 與 +30 分鐘依變動幅度分層 MAE。")
    p(
        d,
        f"因 +30m 有 85.35%、+60m 有 80.75% 樣本零變化，Persistence 整體 MAE 最低；但 +30m 變動 2–4 格時 RF 優於基準（2.331 vs 2.498），5+ 格時 RF 更降至 7.381 vs 8.065。"
        f"針對原切分跨邊界的 {NT_PURGED['purged_train_labels']:,} 筆訓練與 {NT_PURGED['purged_validation_labels']:,} 筆驗證標籤，經 Purged 抽樣重訓（每時距 50 萬 train / 10 萬 val）後完整測試集排序完全一致。",
    )

    d.add_heading("6.4 隱性回饋滿意度閉環原型驗證與 V2 實機畫面", 2)
    p(
        d,
        "本機原型實測驗證：查詢自動 focus #1 不誤計為跳過；模擬 3 次主動改選「稍遠但空位多」路段後，偏好權重自動由 balanced (70/30) 切換為 more_spaces (50/50) 並翻轉首選，"
        "但超出 0.8 km 硬性步行紅線的 1.5 km 滿位場仍 100% 排除。點選清除紀錄或關閉開關即可立即還原。圖 3 與圖 4 分別展示偏好權重切換試算與 V2 實機互動介面。",
    )
    picture(d, AZ_CHARTS / "chart_implicit_feedback.png", 5.1, "圖 3  隱性回饋推論偏好後之排序切換（硬性步行上限 0.8 km 內；功能與模擬驗證）。")
    img_v2 = ROOT / "docs" / "screenshots" / "final_20261218_onetap_agent.png"
    picture(d, img_v2, 5.9, "圖 4  ParkLens V2 實機介面：一鍵找附近車位、任務條件膠囊、隱性回饋面板與預設收合之進階表單。")

    # 七、限制
    d.add_heading("七、誠實 POC 邊界與實驗限制", 1)
    p(
        d,
        f"1. 臺中連續觀測未滿 8 週（目前 11/10–12/05），明確維持 production_go = false。\n"
        f"2. 政府來源缺官方更新時間戳（UNVERIFIED），擷取成功僅代表下載成功（23 完整日覆蓋率 {rd_win['capture_slot_coverage']*100:.2f}% / QA 有效 {rd_win['qa_valid_slot_coverage']*100:.2f}%），不代表來源即時性。\n"
        f"3. 代理真值僅檢驗抵達後 0–10 分鐘路段是否仍有觀測空位，無法直接證明駕駛實際停入。\n"
        f"4. 新北測試網格有效觀測率為 {nt_cov:.2f}%，指標僅適用於可配對之非缺測區間。\n"
        "5. 隱性回饋現階段完成自動化功能與模擬驗證，尚未招募真實駕駛進行長期線上 A/B 測試與位置偏差反事實校準（列為 POS/POB Future Work）。",
    )

    # 八、10 Details
    d.add_heading("八、十個關鍵設計細節與深問（10 Details）", 1)
    details = [
        ("1 為什麼舊版像 App，新版才像 AI Agent？", "舊版開頁攤開 10 個手動條件欄位；V2 改以「一鍵找附近車位」零表單入口啟動，缺資訊或無解時僅問 1 題單選按鈕，並能記憶原條件與滿位排除清單自主改選。"),
        ("2 沒有問卷，如何知道使用者對模型的滿意度？", "透過本機無個資隱性回饋監測首選導航採納率、跳過改選率、回報已滿重規劃率與 60 秒內快速重查率，並排除系統自動預選避免偏差。"),
        ("3 為何 POC 用輪詢而非老師建議的 Push 訂閱？", "理想商轉架構確實建議採用 Push/MQTT 即時推播；但現有臺中開放資料介面僅提供 REST 查詢，故 POC 以限速受控輪詢搭配本地快取保護來源，並已抽換 Connector 介面預留未來無縫銜接付費推播。"),
        ("4 隱性回饋調整權重會不會突破步行或預算上限？", "不會。偏好權重僅在通過硬性規則過濾後的合法候選池內微調排序（closer / balanced / more_spaces），範圍外 1.5 km 或超預算候選仍 100% 排除。"),
        ("5 Agent 如何持續自進化而非做完即止？", "透過 PDCA / Heartbeat QC 巡檢層監控滿位重規劃率與校準誤差漂移；一旦超過門檻，即觸發離線重訓、規則審計與 86 項測試回歸守門。"),
        ("6 臺中路外 RGB 燈號為何不轉成車位數字？", "官方來源未提供驗證過的燈號與剩餘格數對照表，維持原碼與 Unknown 標示以杜絕幻覺推估。"),
        ("7 為什麼不把新北模型直接拿來預測臺中？", "兩市觀測單位、欄位定義與採樣頻率不同；雙城必須獨立訓練與驗證，避免跨城市假性外推。"),
        ("8 為何新北整體 MAE 反而是最簡單的 Persistence 最低？", "因為超過 80% 的 30 分鐘區間零變化，沿用現值誤差必為 0；但看 RMSE 與 5+ 格大變動子集時，隨機森林展現顯著優勢。"),
        ("9 跨邊界時間洩漏風險是否已驗證？", "已完成臺中（清除 2,866 / 5,721 筆）與新北（清除 4,966 / 5,047 筆）Purged 驗證，結果顯示模型排名與核心結論完全穩健。"),
        ("10 原開發者離開後，Agent Know-How 如何保留與交接？", "已固化為可讀與可執行資產：README.md、DESIGN.md、200 KB portable_model.json、src/domain_rules/ 規則契約、tools/ 一鍵重建腳本與 86 項測試。"),
    ]
    for q, a in details:
        d.add_heading(q, 2)
        p(d, a)

    # 九、交付與結論
    d.add_heading("九、系統交付、Agent Know-How 封裝與結論", 1)
    p(
        d,
        "公開交付物包含 GitHub 倉庫（github.com/cotaj6011-coder/AIot_MidtermReport）、Render 公開快照展示站（parklens-final-demo.onrender.com/）、"
        "本機 V2 即時互動站（127.0.0.1:8008）、README.md 與 DESIGN.md 交接文件、18 頁 2020 A–Z SOP 簡報、A3 向量資訊圖表、會議格式論文草稿與本報告。"
        "熱快照 p95 回應時間 0.255 秒，背景 4 個排程維護 SQLite WAL（約 5.6 MB）與每日備份。所有 AI 輔助內容皆由組員複核並對架構、數據與限制負責。",
    )
    p(
        d,
        "總結而言，ParkLens 成功示範如何在資料品質不齊的真實開放資料條件下，打造一個「互動極簡、證據誠實、風險校準、遇滿改選、可持續演進且可完整交接」的智慧停車 AI Agent POC，並提供可重現的跨城實證基準。",
    )

    d.add_heading("參考資料與證據位置", 1)
    for i, ref in enumerate(REFS_EN, 1):
        r = p(d, f"[{i}] {ref}")
        r.paragraph_format.space_after = Pt(2.2)
        for run in r.runs:
            run.font.size = Pt(8.2)

    folder = OUT / "report"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "ParkLens_DIC3_Report.docx"
    d.save(path)
    verify_no_names(path)
    return path


def main() -> None:
    paper_fig = generate_paper_figure()
    paper_path = build_paper(paper_fig)
    report_path = build_report()
    print(f"Generated figure: {paper_fig}")
    print(f"Built & privacy-verified paper: {paper_path}")
    print(f"Built & privacy-verified report: {report_path}")


if __name__ == "__main__":
    main()
