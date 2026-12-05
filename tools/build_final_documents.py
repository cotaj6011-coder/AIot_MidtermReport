"""Build the course final paper and DIC3 analysis from frozen, traceable evidence."""
from pathlib import Path
import csv
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'final'
STAMP = '2026-12-05 13:21 Asia/Taipei'
METRICS = list(csv.DictReader((ROOT/'data/historical/new_taipei_roadside/processed/phase2/model_metrics.csv').open(encoding='utf-8-sig')))
NAMES = {'persistence':'Persistence','historical_mean':'Historical mean','historical_median':'Historical median','random_forest':'Random Forest','hist_gradient_boosting':'HistGradientBoosting'}

def font(style, size, chinese=False):
    style.font.name='Times New Roman'; style.font.size=Pt(size); style.font.color.rgb=RGBColor(0,0,0)
    rpr=style.element.get_or_add_rPr(); f=rpr.find(qn('w:rFonts'))
    if f is None: f=OxmlElement('w:rFonts'); rpr.append(f)
    f.set(qn('w:eastAsia'),'Microsoft JhengHei' if chinese else 'Times New Roman')
    for key in list(f.attrib):
        if 'Theme' in key: del f.attrib[key]

def setup(chinese=False, paper=False):
    d=Document(); s=d.sections[0]
    s.page_width=Inches(8.27); s.page_height=Inches(11.69)
    s.top_margin=s.bottom_margin=Inches(.7 if paper else .8)
    s.left_margin=s.right_margin=Inches(.65 if paper else .85)
    sizes={'Normal':10 if paper else 11,'Title':19 if paper else 22,'Heading 1':11 if paper else 15,'Heading 2':10 if paper else 12,'Caption':8 if paper else 9}
    for name,size in sizes.items(): font(d.styles[name],size,chinese)
    normal=d.styles['Normal'].paragraph_format
    normal.line_spacing=1.03 if paper else 1.18; normal.space_after=Pt(4 if paper else 7)
    for name in ['Heading 1','Heading 2']:
        p=d.styles[name].paragraph_format;p.keep_with_next=True;p.space_before=Pt(9 if paper else 12);p.space_after=Pt(4)
    for border in d.styles['Title'].element.xpath('./w:pPr/w:pBdr'): border.getparent().remove(border)
    footer=s.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
    r=footer.add_run('');r.font.size=Pt(8)
    fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');footer._p.append(fld)
    d.core_properties.author='Course Project Group 7'
    d.core_properties.subject='Internet of Things Applications and Data Analysis final project'
    return d

def p(d,text,bold=False,style=None):
    v=d.add_paragraph(style=style);v.add_run(text).bold=bold
    return v

def table(d,headers,rows,widths=None,paper=False):
    t=d.add_table(rows=1,cols=len(headers));t.autofit=False
    if widths:
        for col,width in zip(t.columns,widths): col.width=Inches(width)
        tw=t._tbl.tblPr.find(qn('w:tblW'))
        tw.set(qn('w:type'),'dxa');tw.set(qn('w:w'),str(round(sum(widths)*1440)))
    for i,h in enumerate(headers): t.rows[0].cells[i].text=str(h)
    for row in rows:
        cells=t.add_row().cells
        for i,val in enumerate(row):cells[i].text=str(val)
    for ri,row in enumerate(t.rows):
        pr=row._tr.get_or_add_trPr();cant=OxmlElement('w:cantSplit');pr.append(cant)
        if ri==0:
            rep=OxmlElement('w:tblHeader');pr.append(rep)
        for ci,cell in enumerate(row.cells):
            if widths: cell.width=Inches(widths[ci])
            cp=cell._tc.get_or_add_tcPr();b=OxmlElement('w:tcBorders')
            for edge in ('top','left','bottom','right'):
                e=OxmlElement('w:'+edge);e.set(qn('w:val'),'single');e.set(qn('w:sz'),'4');e.set(qn('w:color'),'D9D9D9');b.append(e)
            cp.append(b)
            if ri==0:
                shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'E9EEF3');cp.append(shade)
            for para in cell.paragraphs:
                para.paragraph_format.space_after=Pt(3);para.paragraph_format.space_before=Pt(3)
                para.paragraph_format.line_spacing=1.0
                for run in para.runs:run.font.size=Pt(8 if paper else 10);run.bold=(ri==0)
    d.add_paragraph().paragraph_format.space_after=Pt(1)
    return t

def metrics_rows():
    rows=[]
    for model in NAMES:
        r=next(r for r in METRICS if r['model']==model and r['scope']=='overall')
        rows.append([NAMES[model],f"{float(r['mae']):.4f}",f"{float(r['rmse']):.4f}"])
    return rows

def picture(d,path,width,caption):
    if path.exists():
        para=d.add_paragraph();para.paragraph_format.keep_with_next=True
        para.add_run().add_picture(str(path),width=Inches(width))
        p(d,caption,style='Caption')

REFS=[
    'Taichung City Government Transportation Bureau, "On-street parking availability," Taiwan Open Data, dataset 158166. https://data.gov.tw/dataset/158166 (accessed Dec. 5, 2026).',
    'Taichung City Government Transportation Bureau, "Off-street remaining parking spaces," Taiwan Open Data, dataset 83931. https://data.gov.tw/dataset/83931 (accessed Dec. 5, 2026).',
    'A. Nezhadettehad, A. Zaslavsky, A. Rakib, and S. W. Loke, "Uncertainty-Aware Parking Prediction Using Bayesian Neural Networks," Sensors, vol. 25, no. 11, art. 3463, 2025. doi:10.3390/s25113463.',
    'D. Stolfi, "Parking Birmingham," UCI Machine Learning Repository, 2017. doi:10.24432/C51K5Z.',
    'Course Project Group 7, "New Taipei integration manifest, Phase 2 training report and model metrics," local project artifacts, Nov. 2026. data/historical/new_taipei_roadside/processed/ and models/new_taipei/phase2/.',
    'Course Project Group 7, "Phase 2.5 credibility audit," local report and phase2_5_audit.json, Nov. 2026. PHASE2_5_REPORT.md.',
    'Course Project Group 7, "Taichung capture observations and final evidence snapshot," local SQLite and final/evidence/, cutoff Dec. 5, 2026, 13:21 UTC+8.',
    'Course Project Group 7, "ParkLens implementation and reproducibility materials." https://github.com/cotaj6011-coder/AIot_MidtermReport. The local final package is authoritative until its matching revision is published.'
]

def build_paper():
    d=setup(paper=True); d.core_properties.title='ParkLens Parking Information Agent and Historical Forecast Evaluation'
    title=p(d,'ParkLens Parking Information Agent and Historical Forecast Evaluation',style='Title');title.alignment=WD_ALIGN_PARAGRAPH.CENTER
    p(d,'Course Project Group 7\nNational Chung Hsing University, Taiwan\nInternet of Things Applications and Data Analysis',style=None).alignment=WD_ALIGN_PARAGRAPH.CENTER
    p(d,'Conference-style course draft  /  Evidence cutoff '+STAMP).alignment=WD_ALIGN_PARAGRAPH.CENTER
    s=d.add_section(WD_SECTION.CONTINUOUS)
    cols=s._sectPr.find(qn('w:cols'));cols.set(qn('w:num'),'2');cols.set(qn('w:space'),'360')
    p(d,'Abstract',True)
    p(d,'Parking services must distinguish observed availability from future predictions and disclose the evidence behind a recommendation. We implement ParkLens, a domain-specific information agent that acquires Taichung parking data, checks its quality, selects relevant tools, ranks nearby resources, and exposes the decision trace in a geographic interface. A separate New Taipei experiment evaluates five forecasting methods on 30-minute buckets. The historical pipeline processes 61,550,068 records and yields 9,178,935 held-out target pairs. Persistence achieves the lowest overall mean absolute error, 0.3268 spaces, while Random Forest achieves a lower root mean squared error, 1.2571 versus 1.2951 spaces. These results are conditional on observable target pairs and do not establish real-time or cross-city effectiveness. The Taichung collector records 3,389 successful roadside acquisitions by the fixed cutoff; 3,381 pass the implemented quality checks. The deployed local interface reports current observations, source limitations and fallbacks, with forecasting disabled. The contribution is a working, traceable parking-information pipeline and a reproducible examination of when a simple baseline outperforms trained models.')
    p(d,'Keywords: parking information, domain agent, data quality, time series, persistence baseline, geographic interface',True)
    d.add_heading('I  Introduction',1)
    p(d,'A driver needs to know where a parking resource is, what the available evidence says, and which constraints remain unknown. An API response alone is insufficient when different sources describe individual roadside spaces and off-street facilities using different identifiers, update schedules and status encodings. The official Taichung datasets illustrate this heterogeneity [1], [2]. A recent capture time establishes when our system retrieved a response; it does not establish when the source last updated its contents.')
    p(d,'ParkLens addresses this practical information problem through an executable agent and a map interface. Its planner selects roadside, off-street or both tools according to the request. Quality gates, domain filters and explicit abstention determine whether candidates can be shown. Every recommendation includes a source reference and an explanation. We use the term agent for this deterministic, task-oriented orchestration. We do not claim that the implementation is a learned planner, a large language model or an autonomous conversational assistant.')
    p(d,'The project also investigates short-horizon forecasting using existing New Taipei historical files. The deployment city and experiment city are kept separate because their observation units and data contracts differ. Our two questions are whether a traceable information service can operate on the available Taichung sources, and how trained tree models compare with simple baselines on the available historical target pairs. We report a system implementation and a bounded offline comparison, rather than an unverified arrival-success claim.')
    d.add_heading('II  Related Work and Domain Requirements',1)
    p(d,'Uncertainty-aware parking prediction has been studied using Bayesian neural networks. Nezhadettehad et al. evaluate categorical parking occupancy predictions under limited and noisy data and examine confidence-based selection [3]. Their task and evidence support treating uncertainty as an explicit decision input; they do not validate the numerical forecasts or ranking rules used in this project. ParkLens therefore exposes unknown source freshness and missing attributes rather than turning a heuristic quality score into a calibrated probability.')
    p(d,'The Birmingham dataset provides a publicly documented parking benchmark [4]. We retain it for data-quality and pipeline checks, but its older UK observations do not establish the performance of a Taiwanese parking service. Our main offline experiment uses local New Taipei archives with an integration manifest, while our information service uses the two official Taichung endpoints. The New Taipei files have local provenance records, but a verified redistributable public archive URL was not established during this work.')
    table(d,['Evidence','Role in this project'],[['Taichung official APIs [1,2]','Observed parking information and operational capture evidence'],['Uncertainty study [3]','Motivates explicit uncertainty and selective output'],['Birmingham [4]','Public quality-control reference'],['New Taipei archive [5]','Historical bucket-level model comparison']],widths=[1.25,2.0],paper=True)
    p(d,'Domain constraints govern the system design. Roadside spaces require a composite section-and-space key. Unknown and malfunction states cannot be counted as free spaces. Off-street color signals cannot be converted into exact remaining-space counts without a validated mapping. Straight-line geographic distance is an estimate, not a walking-route length. Missing prices and operating hours remain unknown. These distinctions shape acquisition, filtering, output labels and the demonstration scenarios.')
    d.add_heading('III  System Design',1)
    d.add_heading('A  Acquisition and storage',2)
    p(d,'Independent Windows scheduled tasks acquire roadside data every ten minutes, acquire off-street data daily, and create daily SQLite backups. Acquisition, backup and the web service have separate responsibilities. The storage model separates unique payloads from observations and capture events. A source-and-SHA-256 key avoids duplicate raw files. Each successful acquisition still creates an observation, including unchanged responses. Failed attempts remain auditable events. This preserves sampling evidence without inflating the number of distinct content versions.')
    p(d,'SQLite stores source identifiers, observation times, raw paths, hashes and quality summaries. The raw JSON files remain the evidence source. The database uses write-ahead logging, a busy timeout and online backup. Source update timestamps are absent from the captured payloads and remain unverified. Therefore repeated retrievals support operational monitoring but do not prove the source refresh rate or the freshness of a parking state [7].')
    d.add_heading('B  Agent and interface',2)
    p(d,'The request contains a destination, search radius, parking type, optional budget and walking constraints, and a desired number of candidates. The planner chooses appropriate snapshot tools. A quality gate checks schema, capture age and source-specific validity. Tool failure permits bounded retries and replanning to remaining sources. Missing mandatory information or a lack of valid candidates produces an explicit request for human review or abstention.')
    p(d,'Roadside states are aggregated by section while retaining the original space semantics. Domain ranking considers geographic distance, observed availability and quality penalties. Off-street records retain raw color signals and unknown numeric availability. The React and Leaflet interface displays the map, list, provenance and decision trace. FastAPI serves both API and static frontend assets at the same local origin. Current mode can request a bounded refresh when data is stale; replay mode uses saved evidence and clearly labels the historical state.')
    p(d,'Algorithm 1  Information-agent execution',True)
    for line in ['01 Parse request and required constraints','02 Select relevant source tools from the registry','03 Read each snapshot and validate capture quality','04 Retry or replan after a recoverable failure','05 Reject invalid or stale evidence','06 Aggregate roadside states and apply domain rules','07 Filter by spatial constraints and known attributes','08 Rank candidates and attach provenance','09 Return candidates, or abstain with an explanation']:
        v=p(d,line);v.paragraph_format.space_after=Pt(1)
    p(d,'Forecasting remains disabled in the Taichung interface. The New Taipei models are separate experimental artifacts and are not substituted into the live city service. This separation is an implementation contract, not an inference that the historical models would fail or succeed after transfer.')
    d.add_heading('IV  Historical Experiment',1)
    d.add_heading('A  Data and temporal representation',2)
    p(d,'The New Taipei integration reads 61,550,068 records from 363 available date files spanning May 2, 2025 to November 2, 2026. It produces 23,939,068 observed 30-minute buckets and a regularized grid of 51,205,980 rows. The remaining 27,266,912 grid rows explicitly represent missing observations. Missing intervals are not filled with zero availability. Conservative identifiers combine normalized source ID and name to avoid merging ambiguous physical entities [5].')
    p(d,'Each bucket retains its last valid observation. Targets correspond to the same entity one or two buckets later, conventionally labelled 30 and 60 minutes in the stored artifacts. Because actual measurement times within buckets vary, this is a bucket-level forecast task. The current audit does not prove a precise wall-clock lead time measured from the bucket start. A real-time claim would require an additional observed-at cutoff and target-time audit.')
    p(d,'The supervised table has 43,384,609 target pairs. A global chronological partition uses 25,072,871 training rows, 9,132,803 reserved validation rows and 9,178,935 test rows. The training boundary is June 1, 2026 at 01:30, and the validation boundary is July 31 at 06:30, in local time. The fitted models use only the training partition; the reserved validation partition was not used for tuning. All methods are compared on the same test targets [5].')
    d.add_heading('B  Methods and metrics',2)
    p(d,'The baselines are persistence, historical mean and historical median. Persistence predicts the current observed available-space count. Random Forest and histogram gradient boosting use current capacity and availability, lagged observations, past rolling or historical summaries, and cyclical calendar features. Separate trained artifacts are retained for each of the two bucket offsets, together with their hashes and a model registry. We reuse the recorded experimental results rather than conduct a new search against the held-out test set.')
    p(d,'We report mean absolute error (MAE) and root mean squared error (RMSE), both in spaces. MAE averages the absolute prediction error. RMSE is the square root of the mean squared error and gives greater weight to large errors. The combined result pools test pairs from both offsets using their sample counts. It is not a mean of per-road accuracy percentages.')
    d.add_heading('C  Audit qualifications',2)
    p(d,'The partition is not a purged split. The audit finds 4,966 training labels beyond the nominal training boundary and 5,047 validation labels beyond the nominal validation boundary, by at most one hour. Training labels remain well before the test period, and validation was not used to fit the models. We disclose this protocol rather than claim that a purged training procedure was used. The bucket-time audit also cannot establish every real-time observed-at information boundary [6].')
    p(d,'Evaluation requires a valid future observation. During the test period, only 54.26% of the regularized observation grid has valid observations, before requiring target pairing. Consequently the metrics describe available pairs, not every time a deployed system would be asked to predict. Missing November 2025 contents, an invalid December 2025 archive and an absent August 2026 archive further limit temporal coverage. No confidence interval or prospective user study is available.')
    d.add_heading('V  Results',1)
    p(d,'Table II reports the complete pooled comparison on 9,178,935 target pairs. Persistence has the lowest MAE. Random Forest reduces RMSE relative to persistence but increases MAE. Histogram gradient boosting and the historical baselines have larger errors under this evaluation. These observations support a metric-specific conclusion, not a general claim that machine learning improves parking forecasts [5].')
    p(d,'Table II  Pooled test error in available spaces',style='Caption')
    table(d,['Method','MAE','RMSE'],metrics_rows(),widths=[1.85,.7,.7],paper=True)
    picture(d,OUT/'evidence/figures/model_mae.png',3.25,'Fig. 1. MAE on the common target-paired test data. Bucket offsets are not verified wall-clock lead times.')
    p(d,'For the next bucket, persistence MAE/RMSE is 0.2643/1.1112 and Random Forest is 0.3339/1.0867. For two buckets ahead, the corresponding results are 0.3918/1.4623 and 0.4743/1.4128. Zero-change targets account for 85.35% and 80.75% of the two offsets. Persistence is exact on those targets, which explains much of its aggregate MAE advantage [6].')
    p(d,'The stratified audit identifies a complementary result: on targets changing by at least five spaces, Random Forest MAE is 7.3815 versus persistence 8.0654 for one bucket, and 7.1610 versus 8.1460 for two buckets. These subsets are defined using the realized future change and cannot be selected prospectively without another model. They explain error behavior but do not justify a deployable switching rule. Near-full cases still favor persistence on aggregate MAE [6].')
    d.add_heading('VI  Operational Evidence',1)
    p(d,'At the fixed December 5 cutoff, the Taichung roadside log contains 3,400 attempts, of which 3,389 succeed at acquisition. The implemented quality gate accepts 3,381 of those captures; eight responses fail schema or status checks. The valid captures contain 34,384,944 space-time records, not that many distinct parking spaces. The latest response contains 10,186 spaces. Content deduplication retains 3,338 raw payloads [7].')
    p(d,'The off-street source has 31 successful captures but only two distinct payload versions; the latest contains 1,436 facilities. It is used as resource information with original color signals, not as a numeric arrival-availability ground truth. For the 23 complete days from November 12 to December 4, roadside acquisition coverage is 3,300/3,312 scheduled ten-minute slots, or 99.64%. This capture coverage is distinct from entity coverage, content freshness and predictive accuracy.')
    p(d,'Final verification passes 53 Python tests, two frontend tests and the production build. Eight fixed replay scenarios match their documented behavior, including abstention. The daily off-street snapshot is rejected by the shared 30-minute capture-age gate in the tested replay; this existing inconsistency is retained as a limitation. The final package preserves test outputs and replay traces in final/evidence/ and final/VALIDATION.md. Such tests establish implementation behavior under controlled inputs. They do not establish parking success after arrival, city-wide travel-time savings or an external service-level agreement.')
    picture(d,OUT/'evidence/figures/capture_coverage.png',3.25,'Fig. 2. Roadside acquisition-slot coverage, including the initial sparse days and partial cutoff day.')
    d.add_heading('VII  Discussion and Limitations',1)
    p(d,'Three boundaries determine what the results support. First, New Taipei model scores do not measure the Taichung information service. Second, a successful download does not prove source freshness when the producer provides no timestamp. Third, low forecast error on target-paired historical rows does not imply high recommendation success under missing observations. The interface exposes these boundaries through evidence classes and disabled forecasting.')
    p(d,'The information agent is deliberately narrow. Distance uses a straight-line calculation. Prices, operating hours and exact off-street remaining spaces are unknown when absent from the source. The local service and scheduler have operational evidence, but a public HTTPS deployment and access permissions are separate handover concerns. The package does not claim a published public site merely because the local health endpoint responds.')
    p(d,'The original proposal included an eight-week history threshold and improvements in arrival-time recommendation success. The course final scope uses the existing evidence without claiming those uncompleted outcomes. Further validation would need precise measurement-time pairing, purged retraining when warranted, calibrated risk outputs and prospective arrival ground truth. These are limitations and future work, not reported completed results.')
    d.add_heading('VIII  Conclusion',1)
    p(d,'ParkLens combines a working Taichung information agent, provenance-preserving acquisition, a geographic interface and a separate historical forecasting study. Persistence provides the best pooled MAE in the New Taipei comparison, while Random Forest reduces some large errors. The system contribution is traceable information selection and explicit handling of missing evidence. The empirical contribution is an auditable comparison whose negative and conditional findings constrain, rather than overstate, deployment claims.')
    p(d,'Reproducibility and AI assistance. The final package includes source code, environment specifications, data acquisition and initialization instructions, metrics, model hashes, test evidence and development logs. AI tools assisted implementation and writing. The group remains responsible for explaining design choices, source data and verification. The work is a course conference-style draft and is not represented as an accepted or submitted conference paper.')
    d.add_heading('References',1)
    for i,ref in enumerate(REFS,1):
        v=p(d,f'[{i}] {ref}');v.paragraph_format.space_after=Pt(3)
        for r in v.runs:r.font.size=Pt(8)
    folder=OUT/'paper';folder.mkdir(parents=True,exist_ok=True);path=folder/'ParkLens_Conference_Draft.docx';d.save(path)
    return path

def build_report():
    d=setup(chinese=True);d.core_properties.title='ParkLens 智慧停車專案解析'
    p(d,'ParkLens 智慧停車專案解析',style='Title')
    p(d,'物聯網應用與資料分析  第 7 組  期末 DIC3 報告',True)
    p(d,'臺中停車資訊型 Agent 與 GIS 展示，結合新北歷史資料的分桶預測實驗。資料查核截止 '+STAMP+'。')
    p(d,'本專題已建立持續蒐集、品質檢查、可追溯決策與地圖介面，並完成新北歷史資料的模型比較。結果顯示 Persistence 的整體 MAE 最低，Random Forest 在部分大變動情境降低誤差。期末成果保留這個差異，並清楚區分臺中資訊服務與新北離線實驗。')
    p(d,'本報告依課程「DIC3—Project Proposal Refactor using Openspec」整理 A–F 摘要、5 cores、3 trade-offs、10 details、工作流程、Introduction 與 Related Work [9]。DIC3 是作業名稱；以下五個核心是本組對期末成果的分析，不另行展開 D、I、C 字母。')
    d.add_heading('一  A–F 摘要與期末證據',1)
    table(d,['摘要角色','本專題論述','證據與界線'],[
        ['A Attention Getter\n問題的重要性','駕駛需要抵達時可用的停車資源，但查詢當下有位並不保證抵達時仍有位；資料取得與來源更新也是不同事件。','以資訊可信度建立動機，不把外部城市案例當成本組成效。'],
        ['B But\n挑戰','兩城市的觀測單位不同，來源時間、費率與部分狀態未知；歷史資料存在缺失、時間配對與切分問題。','臺中來源契約與新北 Phase 2.5 稽核 [6][7]。'],
        ['C Cure\n解法','建構品質閘門、可追溯工具選擇與 GIS 資訊服務；另以共同樣本比較新北歷史預測方法。','資訊型 Agent 已實作，臺中預測維持 DISABLED。'],
        ['D Development\n方法','分開擷取、儲存與網站責任；以領域規則篩選與排序；歷史管線採 30 分鐘時間桶及時間順序切分。','實作與 registry 可查；分桶標籤差不等於原始觀測的精確時距。'],
        ['E Experiments\n評估','共同測試集比較五種方法，以 MAE／RMSE 與變動分層解釋結果；另重跑測試、build 與八個固定快照情境。','9,178,935 筆 test；53 項 Python 與 2 項前端測試通過 [5][7]。'],
        ['F Findings\n成果與限制','Persistence 整體 MAE 最低；系統完成資訊查詢與證據揭露，尚未驗證抵達成功率或跨城市預測。','將提案的預期產出改寫為已有成果；保留 54.26% 覆蓋率與切分限制 [6]。'],
    ],widths=[1.25,3.15,2.1])
    d.add_heading('二  Introduction：問題與專題定位',1)
    p(d,'停車查詢的核心問題包含資料來源是否可信、資訊取得時間、場站與車格的差異，以及使用者條件能否被資料支持。只顯示「有車位」無法交代這些限制。ParkLens 讓查詢、工具選擇、品質閘門、排序與輸出證據形成完整流程。')
    p(d,'本次交付採現有資料期間。臺中部分提供擷取當下的停車資源資訊及排序，新北部分提供歷史時間桶的預測比較。網站的臺中預測介面維持停用；新北模型沒有移植為臺中模型。原先八週歷史與抵達成功率改善屬尚未完成的延伸驗證，不作為本次成果宣稱。')
    table(d,['工作內容','已完成成果','主張邊界'],[['臺中資訊服務','Agent、地圖、持續擷取、品質與證據','目前觀測，不代表抵達時可停'],['新北歷史分析','資料整理、五種方法比較、四個訓練模型','分桶離線實驗，不代表臺中成效'],['營運驗證','排程、SQLite、日誌、備份','擷取成功不等於來源內容新鮮']],widths=[1.35,2.2,2.95])
    p(d,'研究問題分成三項。H1 問樹模型能否在共同樣本降低整體 MAE，既有新北結果未支持此假設。H2 問風險排序是否改善抵達 Top-k 成功率，目前未有抵達真值。H3 問 Agent 是否優於固定 Pipeline，目前有情境測試，但未完成相同條件的對照實驗。這使系統可運作、程式行為符合契約與使用者效益三種證據不會混為一談。')
    d.add_heading('三  Related Work：方法依據與研究缺口',1)
    p(d,'停車預測研究不只關心點估計。Nezhadettehad 等人以 Bayesian Neural Network 同時描述認知與隨機不確定性，並檢驗資料稀少、噪音及信心門檻下的分類預測 [3]。本組採用的啟示是將不確定性帶入輸出條件；本系統的品質分數與規則排序並未訓練成校準機率，也沒有重現該論文模型。')
    p(d,'UCI Parking Birmingham 提供場站、容量、Occupancy 與 LastUpdated 欄位，記錄涵蓋 2016 年 10 至 12 月且包含缺值 [4]。它適合作為品質檢查與管線原型，但無法證明臺中服務或新北路段模型的效果。官方臺中 API 則提供可實作的在地來源，卻沒有直接提供抵達時的真值；資料可取得與推薦有效是兩個研究層次 [1][2]。')
    table(d,['比較對象','對本專題的用途','沒有由此得到的證據'],[
        ['不確定性感知預測 [3]','讓來源限制與棄權條件成為輸出的一部分','本組未完成機率校準或 BNN 重現'],
        ['Birmingham 公開資料 [4]','驗證欄位與缺失處理的基礎管線','不同城市／單位不可當成移轉成效'],
        ['臺中官方來源 [1][2]','支持資訊型服務及持續擷取','未提供抵達成功率或完整路外數值空位'],
        ['新北共同樣本比較 [5][6]','檢驗複雜模型是否優於簡單基準','可配對分桶結果不等同即時決策效益'],
    ],widths=[1.5,2.4,2.6])
    p(d,'本組的貢獻定位是把資料證據、領域規則、失敗處理與 GIS 連成可運作流程，並讓負面模型結果與資料限制可被檢查。這是本專題的設計與實證範圍，未宣稱提出新的預測演算法或已優於既有智慧停車產品。期中完整文獻重構與來源稽核另保留在既有 OpenSpec 專案 [10]。')
    d.add_heading('四  五個核心思維：5 cores',1)
    table(d,['核心','已實作的選擇','可檢查證據'],[
        ['1 來源與觀測可追溯','分開原始內容、擷取事件與觀測時間，保留來源及雜湊','SQLite、raw JSON、固定截止統計 [7]'],
        ['2 品質與未知先被揭露','缺失不補零，來源更新時間維持未知，過期來源可被拒絕','品質報告與 failure／stale replay'],
        ['3 Agent 協調有界工具','依需求選路邊／路外，有限 retry、replan 與無候選回應','plan、tool、quality、decision Trace'],
        ['4 領域規則落在介面','保留路邊格位／路外設施差異，排序說明與 GIS 呈現一致','Domain Rules、候選與介面截圖'],
        ['5 比較必須可重現','模型使用共同 test，並解釋分層、覆蓋率和切分限制','model metrics、registry、Phase 2.5 [5][6]'],
    ],widths=[1.55,2.65,2.3])
    d.add_heading('五  三項設計取捨：3 trade-offs',1)
    p(d,'以下是本組依現有資料作出的三項取捨，不是宣稱業界已形成的共識。每項選擇都有可見的代價與仍未驗證的部分。')
    table(d,['取捨','目前選擇與理由','付出的代價'],[
        ['1 可追溯資訊與未證實預測','先提供有來源的目前資訊，臺中預測停用；現有資料沒有驗證抵達時效益','無法直接回答抵達後是否有位；仍需未來真值及決策評估'],
        ['2 保守缺失／分桶與覆蓋率','保留缺失、不補零，只對可配對目標評分；時間桶使規則一致','測試網格有效率僅 54.26%；標籤差不等於原始觀測時距'],
        ['3 簡單基準與複雜模型','共同樣本以 Persistence 作主要基準；整體 MAE 支持簡單方法','RF 在大變動及 RMSE 有優勢；不能僅以一項指標排除所有複雜模型'],
    ],widths=[1.6,2.65,2.25])
    d.add_heading('六  資料來源與數量',1)
    p(d,'臺中資料來自政府資料開放平臺的路邊及路外停車端點 [1][2]。下表依固定截止時間統計。車格時間觀測包含同一格在不同時間的重複觀測，不能解讀成獨立車格數；整理後的新北樣本也不能與原始紀錄相加。')
    table(d,['資料','數量與期間','用途'],[['臺中路邊','3,389 次擷取成功，其中 3,381 次通過品質檢查；34,384,944 筆有效車格時間紀錄；11/10 至 12/05','資訊查詢與營運證據'],['臺中路外','31 次擷取、2 個內容版本；最新 1,436 個設施','設施位置與原始燈號'],['新北歷史','61,550,068 筆原始紀錄、363 日；2025/05/02 至 2026/11/02','離線預測比較'],['新北整理資料','23,939,068 個有效觀測桶；43,384,609 個衍生目標樣本','30 分鐘分桶後一／二桶預測'],['Birmingham','35,717 筆、30 場站；2016/10/04 至 12/19','資料品質與基礎管線參照']],widths=[1.05,3.65,1.8])
    p(d,'新北資料有 2025/11 空包、2025/12 無效壓縮包與 2026/08 缺檔，其他日期也不保證連續。完整規則網格有 51,205,980 列，其中 27,266,912 列是明確缺測，不補零。資料取得與轉換證據保留在 integration_manifest、品質報告與模型 registry [5]。')
    d.add_heading('七  架構與元件責任',1)
    p(d,'前端使用 React、TypeScript 與 Leaflet；FastAPI 接收查詢並呼叫資訊型 Agent。Agent 從 SQLite 與原始 JSON 讀取已保存的快照，依需求選擇路邊、路外或兩個工具。蒐集、資料庫備份與網站服務使用獨立排程，網站故障不會直接停止資料累積。')
    table(d,['元件','責任','主要實作'],[['Collector','來源請求、原始保存、品質與失敗紀錄','tools/capture_taichung.py'],['Storage','分開保存 payload、observation、event','src/storage/taichung_sqlite.py'],['Connector','讀取已保存且可追溯的快照','src/connectors/taichung_snapshot.py'],['Agent','需求解析、選工具、重試、重規劃、拒答','src/agent/taichung_mvp.py'],['Domain rules','地理篩選、觀測語意與排序說明','src/domain_rules/taichung_ranking.py'],['Web','輸入條件、地圖、候選、證據與品質','web/backend 與 web/frontend']],widths=[.95,2.7,2.85])
    d.add_heading('八  工作流程與 OpenSpec 對應',1)
    p(d,'既有 DIC3 專案以 Proposal → Specs → Design → Tasks → Apply → Verify 整理提案重構，保存九項 Requirement／Scenario，以及 2026/11/19 OpenSpec 2.1.0 嚴格檢查通過的紀錄 [10]。該紀錄驗證文件規格格式；本次只更新期末報告的成果對照，沒有把舊 CLI PASS 說成最新程式、模型或部署都已驗收。')
    p(d,'下列工作流程把 DESIGN 中的責任對應到執行順序與可驗收行為。主要路徑為：接收條件 → 選取工具 → 逐來源品質閘門 → 領域篩選與排序 → 候選及證據；來源失敗的分支為有限重試／重新規劃 → 無可靠候選時人工確認。')
    for i,t in enumerate(['接收目的地、半徑、停車類型及限制，確認必要資訊。','Planner 選擇路邊、路外或多來源工具，建立查詢計畫。','檢查 schema、擷取年齡與來源品質；失敗時有限次重試及改用其他來源。','依路段聚合路邊狀態，保留故障與未知，不把它們當成空位。','套用空間與已知條件，計算排序與每個候選的理由。','輸出候選、資料時間、來源雜湊與限制；沒有足夠證據時明確拒答或請求人工確認。'],1):
        p(d,f'{i}. {t}')
    p(d,'領域知識直接限制輸出：路外 RGB 燈號保留原碼，不能換算成精確剩餘格；Haversine 是直線距離估計，不能稱為實際步行路徑；未知費率不能宣稱符合預算；擷取時間不能取代來源更新時間。規則式排序也不能稱為已校準的滿位機率。')
    table(d,['規格／情境','目前可驗收行為','證據入口'],[
        ['需求指定單一停車類型','Planner 只選對應工具，Trace 留下計畫與工具結果','examples/phase3_traces.json'],
        ['來源過期或失敗','品質閘門拒絕該來源，有限重試或重新規劃；全失敗回無候選','final/evidence/replay_results.json'],
        ['費率未知且要求已知費率','保留未知或依嚴格條件排除，不編造價格','Domain Rules 與測試'],
        ['報告宣稱模型比較成果','能追到相同 test、指標、模型與稽核限制','Phase 2／2.5 與 registry [5][6]'],
    ],widths=[1.7,2.85,1.95])
    d.add_heading('九  新北預測實驗方法',1)
    p(d,'原始資料依來源 ID 與名稱建立保守複合實體，保留正規化前後欄位。每 30 分鐘時間桶選最後一筆有效觀測，目標為後一桶或後二桶的 AvailableSpaces。實際觀測時間可能落在桶內不同位置，因此本文使用「分桶預測」，不宣稱由桶起點發出的精確即時 30／60 分鐘預測。')
    p(d,'監督式樣本依時間順序分為訓練 25,072,871 筆、保留驗證 9,132,803 筆、測試 9,178,935 筆。現成程式以訓練集擬合，保留驗證集未用於訓練或調參。所有方法使用相同測試目標，指標為剩餘格數的 MAE 與 RMSE。')
    p(d,'比較方法包含 Persistence、歷史平均、歷史中位數、Random Forest 與 HistGradientBoosting。特徵包含當前剩餘格與總量、過去 lag、歷史與 rolling 統計、日曆週期。兩種樹模型各有後一桶／後二桶的權重與雜湊記錄。模型結果依既有實驗保存，未為期末重新對測試集調參。')
    table(d,['方法','整體 MAE','整體 RMSE'],metrics_rows(),widths=[3.5,1.5,1.5])
    p(d,'Persistence 整體 MAE 為 0.3268，優於 Random Forest 的 0.4027；Random Forest 的 RMSE 1.2571 則低於 Persistence 的 1.2951。兩種指標重視的誤差不同，不能挑選其中一項來宣稱模型全面優越。')
    p(d,'後一桶／後二桶的零變化比例為 85.35%／80.75%，Persistence 對不變樣本自然有優勢。實際變動至少五格的子集中，Random Forest MAE 分別為 7.3815 與 7.1610，低於 Persistence 的 8.0654 與 8.1460。子集由未來真實變化定義，僅供事後解釋，不能直接作為即時切換模型的規則 [6]。')
    d.add_heading('十  實驗與資料限制',1)
    p(d,'測試期間規則網格只有 54.26% 具有效觀測，評估又要求未來目標存在，因此目前結果適用於「可配對樣本」。缺測時段與無法產生預測的情況沒有被平均誤差完整代表。報告必須同時揭露覆蓋率，不能只給模型誤差。')
    p(d,'既有切分並非 purged split。4,966 筆 train label 超過名義訓練邊界，5,047 筆 validation label 超過名義驗證邊界。train label 仍早於 test 約兩個月，validation 沒有參與擬合；這不等於已排除所有時間語意問題。分桶起點與桶內觀測的可用時刻仍需額外驗證，不能把 bucket 稽核當成所有 observed_at cutoff 已通過。')
    p(d,'臺中來源沒有可驗證的更新時間，路外也沒有可直接驗證的數值剩餘位。現有資料不支持抵達成功率、行車時間節省、滿位機率校準或跨城市模型移轉的成效宣稱。這些限制在展示、論文與簡報採一致敘述。')
    d.add_heading('十一  系統驗證與展示',1)
    p(d,'截至固定查核時間，路邊擷取 3,400 次嘗試、3,389 次成功，成功率約 99.68%。完整的 11/12 至 12/04 共 23 日，成功擷取 3,300／3,312 個預期時段，約 99.64%。另有 8 次回應未通過資料品質檢查，不能把擷取成功與資料有效混為一談。')
    p(d,'展示使用本機 ParkLens 網站，呈現目的地搜尋、停車類型篩選、地圖與清單連動、資料年齡及決策 Trace。本次 53 項 Python 測試、2 項前端測試及 production build 全部通過，8 個固定快照 replay 情境符合記錄的預期行為。路外每日快照在測試中被共用 30 分鐘 stale 門檻拒絕，單獨查詢回傳無候選；此為既有限制，不描述為成功推薦。完整結果保存於 final/VALIDATION.md 與 final/evidence/。')
    picture(d,ROOT/'docs/screenshots/phase4_6-operations.png',6.4,'圖 1  既有 Phase 4.6 網站驗證畫面，截圖內數量為當時狀態。最新統計以本報告固定截止時間為準。')
    d.add_heading('十二  十個設計細節與深問：10 details',1)
    details=[
        ('1 取得資料就能稱為即時嗎？','不能。擷取時間只證明本系統何時拿到回應；來源更新時間缺失時維持 UNVERIFIED。即使內容相同且擷取成功，也只增加一次觀測，不證明來源更新。證據：來源契約及 capture observation [7]。'),
        ('2 路邊空格如何聚合？','按路段與格位識別保留實體，先辨識有效狀態，再聚合為路段資訊。故障和未知狀態不當成空位；重複主鍵與異常需要由品質檢查處理。證據：Connector、Domain Rules 及相關測試。'),
        ('3 路外燈號為何不轉成車位數？','來源 RGB 代表原始狀態碼，目前沒有經驗證的精確格數映射。因此回傳設施與原碼，不能把某種顏色擅自換算為固定空位或滿位機率。證據：路外來源契約 [2]。'),
        ('4 Agent 與一般查詢差在哪，是否呼叫 LLM？','目前是確定性的任務協調：解析條件、選工具、逐來源品質檢查、有限重試與重新規劃，並保留決策 Trace。實作不依賴 LLM，也未驗證比固定 Pipeline 更有效。證據：src/agent/taichung_mvp.py。'),
        ('5 來源失敗或過期如何處理？','可恢復錯誤採有限 retry，否則改用有效來源或回無候選。這次路外每日快照遭共用 30 分鐘 stale 門檻拒絕，路外單獨查詢沒有候選，須如實保留此限制。證據：八個固定 replay 情境。'),
        ('6 如何排序，預算與步行限制真的成立嗎？','排序依可觀測條件與領域規則，附候選理由；Haversine 只估直線距離。費率、步行路網或營業資訊未知時不能宣稱全部條件已驗證；嚴格已知費率條件會排除未知候選。'),
        ('7 payload、observation 與 record-time 有何差別？','payload 是依雜湊去重的內容版本；observation 是一次擷取觀測；record-time 是每個快照內實體在該次觀測的紀錄。34,384,944 筆不是獨立車格數，三種計數不能混加 [7]。'),
        ('8 為何分雙城市，30／60 分鐘如何定義？','臺中驗證資訊服務，新北驗證歷史模型，兩者觀測單位不同。新北以 30 分鐘桶的後一桶／後二桶為目標；這是標籤間隔，不保證兩筆原始觀測恰好相隔 30／60 分鐘。'),
        ('9 時間切分與 validation 有無洩漏？','採時間順序切分，validation 未參與擬合或調參，但存在 4,966／5,047 筆標籤跨名義邊界。train label 未跨入 test 期，仍須補 purged split 與原始資訊截止點查核；尚不能排除所有洩漏 [6]。'),
        ('10 為何 Persistence 最好，已證明哪些成效？','零變化比例高，使 Persistence 在穩定樣本誤差為零。共同樣本整體 MAE 最低，但 RF 的 RMSE 及部分變動子集較好。53＋2 測試與八項 replay 驗證程式行為；54.26% 覆蓋率限制模型結論，未證明抵達 Top-k 成效 [5][6][7]。'),
    ]
    for question,answer in details:
        d.add_heading(question,2);p(d,answer)
    d.add_heading('十三  交付與可重現性',1)
    p(d,'交付物包含程式碼、設定範例、README、DESIGN、資料來源與初始化指令、實驗指標、模型 registry、測試紀錄、會議格式論文、簡報、影片、資訊圖表與開發對話紀錄。下載程式並不會自動包含數十 GB 原始資料；重現說明需區分示範網站初始化與全量歷史實驗。')
    p(d,'本機服務正常不等於外部 Demo 已發布；同樣地，檔案產出不等於 GitHub 已同步或 iLearning 已繳交。對外發布與提交狀態以 final/SUBMISSION_CHECKLIST.md 的實際驗證為準。沒有授權與來源證據的舊模型不列入已驗證產物。')
    d.add_heading('十四  結論與貢獻',1)
    p(d,'本專題完成可持續運作的資料擷取與資訊型 Agent，將來源證據、品質、領域規則與地圖互動連接成可說明的停車資訊服務。新北離線實驗則提供完整的基準比較，並顯示模型表現會受到零變化比例、缺測選擇與評估指標影響。')
    p(d,'主要貢獻是可追溯的資料與決策流程、可操作的 GIS 系統，以及對現有預測實驗的誠實驗證。後續研究可在真實觀測時間、目標配對與模型重訓協議完成後評估未來可用量，但本次成果不預支尚未取得的證據。AI 協助程式、分析與文稿製作，組員仍需能說明架構、方法、結果及限制。')
    d.add_heading('參考資料與證據位置',1)
    for i,ref in enumerate(REFS,1):p(d,f'[{i}] {ref}')
    p(d,'[9] 物聯網應用與資料分析，課程作業「DIC3—Project Proposal Refactor using Openspec」，2026/11/11。課程截圖：../20261111/DIC_說明.png。本文的 A–F、5／3／10、workflow、Introduction 及 Related Work 依此逐項對應。')
    p(d,'[10] 第 7 組，DIC3 OpenSpec 提案重構，2026/11。相鄰專案 ../20261111_DIC3/：openspec/changes/refactor-smart-parking-proposal/；docs/research/；docs/refactor/OPENSPEC_CLI_VERIFICATION.md。CLI 驗證紀錄日期為 2026/11/19，與本報告期末系統驗證分開解讀。')
    folder=OUT/'report';folder.mkdir(parents=True,exist_ok=True);path=folder/'ParkLens_DIC3_Report.docx';d.save(path)
    return path

if __name__=='__main__':
    for f in (build_paper(),build_report()):print(f)
