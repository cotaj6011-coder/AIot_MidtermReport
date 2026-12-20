import type { PreferenceBias } from '../types'
import type { SatisfactionSummary, TradeoffTrait } from '../lib/implicitFeedback'

type Props = {
  enabled: boolean
  summary: SatisfactionSummary
  onToggleEnabled: (enabled: boolean) => void
  onClear: () => void
  onSimulate: (trait: TradeoffTrait) => void
}

const BIAS_LABELS: Record<PreferenceBias, string> = {
  balanced: '均衡預設（距離 70% / 空位 30%）',
  closer: '偏好距離較近（距離 85% / 空位 15%）',
  more_spaces: '偏好空位多／低風險（距離 50% / 空位 50%）',
}

export default function ImplicitFeedbackPanel({
  enabled,
  summary,
  onToggleEnabled,
  onClear,
  onSimulate,
}: Props) {
  return (
    <section className="feedback-panel" aria-label="隱性回饋與模型滿意度">
      <div className="feedback-head">
        <div>
          <span className="eyebrow">IMPLICIT FEEDBACK</span>
          <h3>隱性回饋 · 模型滿意度</h3>
        </div>
        <button type="button" className="feedback-clear" onClick={onClear}>
          清除紀錄
        </button>
      </div>

      <div className="feedback-metrics">
        <div className="feedback-metric">
          <span>首選採納率</span>
          <strong>{summary.top1AcceptanceRate != null ? `${summary.top1AcceptanceRate}%` : '—'}</strong>
          <small>{summary.top1Accepts} 次直接出發</small>
        </div>
        <div className="feedback-metric">
          <span>備選改選率</span>
          <strong>{summary.alternativeSwitchRate != null ? `${summary.alternativeSwitchRate}%` : '—'}</strong>
          <small>{summary.alternativeSwitches} 次跳過首選</small>
        </div>
        <div className="feedback-metric">
          <span>滿位重規劃</span>
          <strong>{summary.replanFullRate != null ? `${summary.replanFullRate}%` : '—'}</strong>
          <small>{summary.replanFullCount} 次回報已滿</small>
        </div>
      </div>

      <div className="feedback-bias-row">
        <span className={`bias-pill bias-${summary.inferredBias}`}>
          目前排序：{BIAS_LABELS[summary.inferredBias]}
        </span>
        <label className="feedback-toggle">
          <input
            type="checkbox"
            checked={enabled}
            onChange={e => onToggleEnabled(e.target.checked)}
          />
          <span>啟用個人化微調</span>
        </label>
      </div>

      <p className="feedback-note">
        無問卷自動記錄曝光、導航採納、改選與滿位重規劃（共 {summary.impressions} 次曝光、
        {summary.meaningfulChoiceCount} 次有效取捨）；僅存於本機且絕不突破步行／預算硬性限制。
        {summary.hasSimulatedEvents ? '（目前含模擬示範資料）' : ''}
      </p>

      <details className="feedback-sim-drawer">
        <summary>展示模擬（測試偏好調整）</summary>
        <div className="feedback-sim-actions">
          <button type="button" onClick={() => onSimulate('closer')}>
            模擬偏近距離 (3次)
          </button>
          <button type="button" onClick={() => onSimulate('more_spaces')}>
            模擬偏多空位 (3次)
          </button>
        </div>
      </details>
    </section>
  )
}
