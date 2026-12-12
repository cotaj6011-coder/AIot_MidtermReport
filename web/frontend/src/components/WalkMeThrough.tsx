import { useEffect, useState } from 'react'

export type TourStep = {
  target: string
  title: string
  talkingPoint: string
  hint: string
}

export const TOUR_STEPS: TourStep[] = [
  {
    target: '[data-tour="nl-agent"]',
    title: '1. 自然語言指令與 Generative UI',
    talkingPoint: '使用自然語言下達複合條件（目的地、抵達時間、預算、車種、步行距離），Agent 會自主拆解任務、調用工具並動態組裝決策視覺卡片，而非寫死單一表單。',
    hint: '可點選下方「執行示範指令」現場自動跑一次完整分析！',
  },
  {
    target: '[data-tour="control-panel"]',
    title: '2. 領域條件控制與研究開關',
    talkingPoint: '支援 +30／+60 分鐘抵達預測、汽機車與身障／親子／電動車專用格隔離、官方費率預算上限，以及 Valhalla 實際步行路線與離線重播切換。',
    hint: '自然語言解析出的條件會自動同步回左側表單，方便微調再送出。',
  },
  {
    target: '[data-tour="quality-ops"]',
    title: '3. 資料品質閘門與營運監控',
    talkingPoint: '嚴格區分「本機擷取時間」與「官方來源更新時間（UNVERIFIED）」，並公開 SQLite WAL 狀態、排程缺口與連續失敗次數，不拿過期資料冒充即時。',
    hint: '注意：路外每日快照與路邊 30 分鐘採用不同過期門檻，且有頻率保護。',
  },
  {
    target: '[data-tour="map-wrap"]',
    title: '4. 臺中 GIS 空間分佈與搜尋圈',
    talkingPoint: '地圖即時標示目的地、半徑搜尋圈、路邊路段（綠）與路外停車場（藍），點選任何圖表或候選列都會聯動飛往對應座標。',
    hint: '未勾選步行路線驗證前標示為直線估算（Estimated），決不混淆為實際步行距離。',
  },
  {
    target: '[data-tour="results-panel"]',
    title: '5. 證據分級排序與人工介入（HITL）',
    talkingPoint: '每個候選都清楚標示 Observed／Estimated／Unknown 證據等級，顯示校準後滿位機率；若無符合條件者，Agent 拒絕猜測並引導人工放寬條件。',
    hint: '點擊任一候選即可查看費率來源、排序權重分解與抵達風險預測。',
  },
  {
    target: '[data-tour="trace-section"]',
    title: '6. 完整多步驟決策 Trace（可追溯性）',
    talkingPoint: '展開 Trace 可逐一檢視意圖解析、工具調用、品質閘門篩選、領域規則與拒絕原因，確保每一次推薦都可稽核、可重現。',
    hint: '若尚未執行查詢，Trace 區塊將在第一次查詢完成後出現。',
  },
]

type Props = {
  open: boolean
  onClose: () => void
  onRunDemoPrompt: () => void
}

export default function WalkMeThrough({ open, onClose, onRunDemoPrompt }: Props) {
  const [stepIndex, setStepIndex] = useState(0)
  const [rect, setRect] = useState<{ top: number; left: number; width: number; height: number } | null>(null)

  const currentStep = TOUR_STEPS[stepIndex]

  useEffect(() => {
    if (!open) {
      setStepIndex(0)
      return
    }
    function measure() {
      const target = document.querySelector(currentStep.target) as HTMLElement | null
      if (!target) {
        setRect(null)
        return
      }
      if (typeof target.scrollIntoView === 'function') {
        target.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
      }
      const box = target.getBoundingClientRect()
      if (box.width > 0 && box.height > 0) {
        setRect({ top: box.top, left: box.left, width: box.width, height: box.height })
      } else {
        setRect(null)
      }
    }
    measure()
    window.addEventListener('resize', measure)
    window.addEventListener('scroll', measure, true)
    return () => {
      window.removeEventListener('resize', measure)
      window.removeEventListener('scroll', measure, true)
    }
  }, [open, stepIndex, currentStep.target])

  useEffect(() => {
    if (!open) return
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose()
      if (event.key === 'ArrowRight') setStepIndex(prev => Math.min(TOUR_STEPS.length - 1, prev + 1))
      if (event.key === 'ArrowLeft') setStepIndex(prev => Math.max(0, prev - 1))
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [open, onClose])

  if (!open) return null

  return (
    <div className="tour-overlay" role="dialog" aria-modal="false" aria-label="報告導覽模式">
      {rect && (
        <div
          className="tour-spotlight"
          style={{
            top: Math.max(4, rect.top - 4),
            left: Math.max(4, rect.left - 4),
            width: rect.width + 8,
            height: rect.height + 8,
          }}
        />
      )}

      <div className="tour-card">
        <div className="tour-card-top">
          <span className="eyebrow">WALK ME THROUGH · 報告導覽模式</span>
          <button type="button" className="tour-close" onClick={onClose} aria-label="結束導覽">✕ 結束導覽</button>
        </div>

        <div className="tour-step-pills" aria-label="導覽步驟切換">
          {TOUR_STEPS.map((step, index) => (
            <button
              key={step.target}
              type="button"
              className={`tour-pill ${index === stepIndex ? 'active' : ''}`}
              onClick={() => setStepIndex(index)}
            >
              {index + 1}
            </button>
          ))}
        </div>

        <h3>{currentStep.title}</h3>
        <p className="tour-talking-point">{currentStep.talkingPoint}</p>
        <p className="tour-hint">{currentStep.hint}</p>

        <div className="tour-actions">
          {stepIndex === 0 && (
            <button type="button" className="tour-demo-btn" onClick={onRunDemoPrompt}>
              ▶ 執行示範指令
            </button>
          )}
          <div className="tour-nav">
            <button type="button" onClick={() => setStepIndex(prev => Math.max(0, prev - 1))} disabled={stepIndex === 0}>
              ← 上一步
            </button>
            {stepIndex < TOUR_STEPS.length - 1 ? (
              <button type="button" className="tour-next" onClick={() => setStepIndex(prev => prev + 1)}>
                下一步 →
              </button>
            ) : (
              <button type="button" className="tour-next" onClick={onClose}>
                完成導覽 ✓
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
