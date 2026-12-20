import { FormEvent, useEffect, useRef, useState } from 'react'
import type { FollowupOption, UIBlock } from '../types'

interface SpeechRecognitionAlternativeLike {
  transcript: string
}

interface SpeechRecognitionResultLike {
  isFinal: boolean
  length: number
  [index: number]: SpeechRecognitionAlternativeLike
}

interface SpeechRecognitionEventLike {
  results: {
    length: number
    [index: number]: SpeechRecognitionResultLike
  }
}

interface SpeechRecognitionErrorEventLike {
  error: string
}

interface SpeechRecognitionLike {
  lang: string
  interimResults: boolean
  continuous: boolean
  onresult: ((event: SpeechRecognitionEventLike) => void) | null
  onerror: ((event: SpeechRecognitionErrorEventLike) => void) | null
  onend: (() => void) | null
  start: () => void
  stop: () => void
  abort: () => void
}

type SpeechRecognitionCtor = new () => SpeechRecognitionLike

function getSpeechRecognitionCtor(): SpeechRecognitionCtor | null {
  const win = window as unknown as {
    SpeechRecognition?: SpeechRecognitionCtor
    webkitSpeechRecognition?: SpeechRecognitionCtor
  }
  return win.SpeechRecognition ?? win.webkitSpeechRecognition ?? null
}

function describeSpeechError(code: string): string {
  if (code === 'not-allowed' || code === 'service-not-allowed') return '麥克風權限遭拒絕，請允許瀏覽器存取麥克風。'
  if (code === 'no-speech') return '未偵測到語音輸入，請再試一次。'
  if (code === 'audio-capture') return '找不到可用的麥克風裝置。'
  if (code === 'network') return '語音辨識網路連線失敗，請改用文字輸入。'
  return `語音辨識發生錯誤（${code}）。`
}

const PRESET_PROMPTS = [
  '一中街附近現在停車',
  '30 分鐘後到台中市政府，找路邊低滿位風險車位',
  '現在騎機車去逢甲夜市，500 公尺內停車',
]

type Props = {
  prompt: string
  onPromptChange: (value: string) => void
  onSubmitPrompt: (promptText: string) => void
  loading: boolean
  uiBlocks: UIBlock[] | null
  selectedEntityKey: string | null
  onSelectCandidate: (entityKey: string) => void
  onRelaxConstraints: () => void
  onApplyFollowup?: (option: FollowupOption) => void
}

export default function GenerativeAgentPanel({
  prompt,
  onPromptChange,
  onSubmitPrompt,
  loading,
  uiBlocks,
  selectedEntityKey,
  onSelectCandidate,
  onRelaxConstraints,
  onApplyFollowup,
}: Props) {
  const [collapsed, setCollapsed] = useState(false)
  const [listening, setListening] = useState(false)
  const [autoSubmitVoice, setAutoSubmitVoice] = useState(true)
  const [voiceMessage, setVoiceMessage] = useState('')
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null)
  const autoSubmitRef = useRef(autoSubmitVoice)
  autoSubmitRef.current = autoSubmitVoice
  const speechSupported = getSpeechRecognitionCtor() !== null

  useEffect(() => {
    return () => {
      recognitionRef.current?.abort()
      recognitionRef.current = null
    }
  }, [])

  function toggleVoiceInput() {
    if (listening && recognitionRef.current) {
      recognitionRef.current.stop()
      setListening(false)
      return
    }
    const Ctor = getSpeechRecognitionCtor()
    if (!Ctor) {
      setVoiceMessage('目前瀏覽器不支援 Web Speech API 語音辨識，請使用 Chrome / Edge 或文字輸入。')
      return
    }
    try {
      const recognition = new Ctor()
      recognition.lang = 'zh-TW'
      recognition.interimResults = true
      recognition.continuous = false
      recognition.onresult = event => {
        let transcript = ''
        let hasFinal = false
        for (let i = 0; i < event.results.length; i += 1) {
          const item = event.results[i]
          if (item?.[0]?.transcript) {
            transcript += item[0].transcript
          }
          if (item?.isFinal) {
            hasFinal = true
          }
        }
        const cleaned = transcript.trim()
        if (cleaned) {
          onPromptChange(cleaned)
        }
        if (hasFinal && cleaned.length >= 2) {
          recognition.stop()
          setListening(false)
          setVoiceMessage(`已完成語音辨識：「${cleaned}」`)
          if (autoSubmitRef.current) {
            onSubmitPrompt(cleaned)
          }
        }
      }
      recognition.onerror = event => {
        setListening(false)
        setVoiceMessage(describeSpeechError(event.error))
      }
      recognition.onend = () => {
        setListening(false)
        recognitionRef.current = null
      }
      recognitionRef.current = recognition
      setVoiceMessage('正在聆聽繁體中文停車指令…')
      setListening(true)
      recognition.start()
    } catch {
      setListening(false)
      setVoiceMessage('無法啟動語音辨識，請檢查麥克風權限或改用文字輸入。')
    }
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (!prompt.trim() || loading) return
    onSubmitPrompt(prompt.trim())
  }

  return (
    <section className="nl-agent-panel" data-tour="nl-agent" aria-label="自然語言 Agent 與動態生成式介面">
      <form className="nl-command-bar" onSubmit={handleSubmit}>
        <div className="nl-input-group">
          <span className="nl-badge">AI AGENT</span>
          <input
            type="text"
            value={prompt}
            onChange={e => onPromptChange(e.target.value)}
            placeholder="輸入自然語言停車指令（例如：30 分鐘後到台中市政府，預算 40 元內）"
            aria-label="自然語言停車指令"
          />
          <button
            type="button"
            className={`nl-voice-btn ${listening ? 'listening' : ''}`}
            onClick={toggleVoiceInput}
            disabled={loading || !speechSupported}
            title={speechSupported ? '使用瀏覽器語音辨識輸入中文指令' : '此瀏覽器不支援語音輸入'}
            aria-label={listening ? '停止收音' : '語音輸入'}
          >
            {listening ? '⏹ 停止收音' : '🎤 語音輸入'}
          </button>
          <button type="submit" className="nl-submit" disabled={loading || prompt.trim().length < 2}>
            {loading ? 'Agent 執行中…' : '執行 Agent 指令'}
          </button>
        </div>
        <div className="nl-presets" aria-label="範例指令">
          <span>快速指令：</span>
          {PRESET_PROMPTS.map(item => (
            <button
              key={item}
              type="button"
              className="nl-chip"
              disabled={loading}
              onClick={() => {
                onPromptChange(item)
                onSubmitPrompt(item)
              }}
            >
              {item}
            </button>
          ))}
          <label className="nl-voice-auto">
            <input
              type="checkbox"
              checked={autoSubmitVoice}
              onChange={e => setAutoSubmitVoice(e.target.checked)}
            />
            語音辨識後自動執行
          </label>
        </div>
        {voiceMessage && <p className="nl-voice-status" role="status">{voiceMessage}</p>}
      </form>

      {uiBlocks && uiBlocks.length > 0 && (
        <div className="genui-canvas">
          <div className="genui-header">
            <div>
              <span className="eyebrow">GENERATIVE UI CANVAS</span>
              <strong>動態生成決策視圖（依指令與實測證據即時組裝）</strong>
            </div>
            <button type="button" className="genui-toggle" onClick={() => setCollapsed(prev => !prev)}>
              {collapsed ? '展開動態視圖' : '收合動態視圖'}
            </button>
          </div>

          {!collapsed && (
            <div className="genui-grid">
              {uiBlocks.map((block, index) => {
                if (block.type === 'executive_summary') {
                  return (
                    <article key={index} className="genui-card genui-summary">
                      <div className="genui-card-head">
                        <h4>{block.title}</h4>
                        <span className={`status-pill ${block.status}`}>{block.mode}</span>
                      </div>
                      <p>{block.summary}</p>
                      <div className="genui-chips">
                        {block.chips.map((chip, chipIdx) => (
                          <span key={chipIdx} className="genui-chip">{chip}</span>
                        ))}
                      </div>
                    </article>
                  )
                }

                if (block.type === 'execution_timeline') {
                  return (
                    <article key={index} className="genui-card genui-timeline">
                      <h4>{block.title}</h4>
                      <ol className="timeline-steps">
                        {block.steps.map((step, stepIdx) => (
                          <li key={stepIdx} className={`timeline-step ${step.status}`}>
                            <strong>{step.label}</strong>
                            <span>{step.detail}</span>
                          </li>
                        ))}
                      </ol>
                    </article>
                  )
                }

                if (block.type === 'risk_comparison_chart') {
                  const maxValue = block.metric === 'full_probability'
                    ? 100
                    : Math.max(1, ...block.items.map(item => item.value))
                  return (
                    <article key={index} className="genui-card genui-chart">
                      <h4>{block.title}</h4>
                      <div className="chart-bars">
                        {block.items.map(item => {
                          const widthPct = Math.max(6, Math.min(100, (item.value / maxValue) * 100))
                          const isSelected = selectedEntityKey === item.entity_key
                          return (
                            <button
                              key={item.entity_key}
                              type="button"
                              className={`chart-row ${isSelected ? 'selected' : ''}`}
                              onClick={() => onSelectCandidate(item.entity_key)}
                            >
                              <span className="chart-label" title={item.display_name}>{item.display_name}</span>
                              <span className="chart-track">
                                <span
                                  className={`chart-fill ${item.high_risk ? 'high-risk' : ''}`}
                                  style={{ width: `${widthPct}%` }}
                                />
                              </span>
                              <span className="chart-val">{item.label}</span>
                            </button>
                          )
                        })}
                      </div>
                    </article>
                  )
                }

                if (block.type === 'fee_walk_matrix') {
                  return (
                    <article key={index} className="genui-card genui-matrix">
                      <h4>{block.title}</h4>
                      <div className="matrix-table">
                        <div className="matrix-head">
                          <span>地點</span>
                          <span>費率</span>
                          <span>距離</span>
                          <span>滿位風險</span>
                          <span>分數</span>
                        </div>
                        {block.items.map(item => {
                          const isSelected = selectedEntityKey === item.entity_key
                          return (
                            <button
                              key={item.entity_key}
                              type="button"
                              className={`matrix-row ${isSelected ? 'selected' : ''}`}
                              onClick={() => onSelectCandidate(item.entity_key)}
                            >
                              <strong title={item.display_name}>{item.display_name}</strong>
                              <span>{item.fee_text}</span>
                              <span>{item.distance_text}</span>
                              <span>{item.risk_text}</span>
                              <span>分數 {item.rank_score.toFixed(2)}</span>
                            </button>
                          )
                        })}
                      </div>
                    </article>
                  )
                }

                if (block.type === 'hitl_recovery') {
                  return (
                    <article key={index} className="genui-card genui-hitl">
                      <h4>{block.title}</h4>
                      <p>{block.instruction}</p>
                      {block.reasons.length > 0 && (
                        <ul>
                          {block.reasons.map((reason, rIdx) => (
                            <li key={rIdx}>{reason.scope}: {reason.reason}</li>
                          ))}
                        </ul>
                      )}
                      {block.options && block.options.length > 0 && onApplyFollowup ? (
                        <div className="followup-options">
                          {block.options.map(option => (
                            <button
                              key={option.id}
                              type="button"
                              className="followup-option-btn"
                              onClick={() => onApplyFollowup(option)}
                            >
                              {option.label}
                            </button>
                          ))}
                        </div>
                      ) : (
                        <button type="button" className="genui-relax-btn" onClick={onRelaxConstraints}>
                          一鍵放寬表單條件（需再確認送出）
                        </button>
                      )}
                    </article>
                  )
                }

                return null
              })}
            </div>
          )}
        </div>
      )}
    </section>
  )
}
