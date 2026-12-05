import { FormEvent, useEffect, useMemo, useRef, useState } from 'react'
import { Circle, CircleMarker, MapContainer, Popup, TileLayer, useMap } from 'react-leaflet'
import type { AgentResponse, Candidate, Destination, QualityResponse } from './types'

const initialDestination: Destination = { label: '臺中市政府', lat: 24.1618, lng: 120.6466 }
const API_BASE = import.meta.env.VITE_API_BASE_URL ?? ''
const api = (path: string) => `${API_BASE}${path}`

export function describeRefresh(states: string[]) {
  if (states.includes('refresh_failed')) return '部分來源更新失敗；網站不會把舊資料宣稱為即時。'
  if (states.includes('refresh_suppressed')) return '更新受頻率限制保護；未送出額外來源請求。'
  return '更新檢查完成；來源更新時間仍依資料提供狀態標示。'
}

function MapFocus({ destination, candidate }: { destination: Destination; candidate?: Candidate }) {
  const map = useMap()
  useEffect(() => {
    map.flyTo(candidate ? [candidate.latitude, candidate.longitude] : [destination.lat, destination.lng], candidate ? 17 : 15)
  }, [candidate, destination, map])
  return null
}

function EvidenceBadge({ value }: { value: string }) {
  return <span className={`badge badge-${value.toLowerCase()}`}>{value}</span>
}

function CandidateCard({ candidate, active, onSelect }: { candidate: Candidate; active: boolean; onSelect: () => void }) {
  const observed = candidate.source_type === 'roadside'
    ? `${candidate.observed_available_spaces ?? '未知'} 格可用（觀測）`
    : `燈號 ${candidate.observed_status_signal?.value ?? '未知'}（原始狀態）`
  return (
    <button className={`candidate-card ${active ? 'active' : ''}`} onClick={onSelect} id={`card-${candidate.entity_key.replace(':', '-')}`}>
      <span className="candidate-index">{candidate.source_type === 'roadside' ? '路' : '場'}</span>
      <span className="candidate-copy">
        <strong>{candidate.display_name}</strong>
        <span className="candidate-meta">{candidate.distance_km.toFixed(2)} km 直線估算 · 分數 {candidate.rank_score.toFixed(2)}</span>
        <span className="candidate-status">{observed}</span>
        <span className="candidate-tags"><EvidenceBadge value={candidate.availability_evidence_class} /><EvidenceBadge value="Estimated" /><EvidenceBadge value="Unknown" /></span>
      </span>
    </button>
  )
}

export default function App() {
  const [destination, setDestination] = useState(initialDestination)
  const [searchText, setSearchText] = useState(initialDestination.label)
  const [searchResults, setSearchResults] = useState<Destination[]>([])
  const [radius, setRadius] = useState(1)
  const [walk, setWalk] = useState(1)
  const [budget, setBudget] = useState('')
  const [parkingType, setParkingType] = useState('any')
  const [replay, setReplay] = useState(true)
  const [result, setResult] = useState<AgentResponse | null>(null)
  const [quality, setQuality] = useState<QualityResponse | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [refreshing, setRefreshing] = useState(false)
  const [message, setMessage] = useState('')
  const [mobileView, setMobileView] = useState<'map' | 'list'>('map')
  const cardRefs = useRef<Record<string, HTMLDivElement | null>>({})

  const selectedCandidate = useMemo(() => result?.recommendations.find(c => c.entity_key === selected), [result, selected])

  async function loadQuality() {
    const response = await fetch(api('/api/operations/status'))
    if (!response.ok) throw new Error()
    setQuality(await response.json())
  }

  useEffect(() => { loadQuality().catch(() => setMessage('品質監控暫時無法載入')) }, [])

  async function refreshData() {
    setRefreshing(true); setMessage('正在安全更新資料；重複請求會自動合併。')
    try {
      const response = await fetch(api('/api/data/refresh'), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ source: 'all' }) })
      if (!response.ok) throw new Error()
      const data = await response.json()
      const states = Object.values(data.sources as Record<string, { action: string }>).map(source => source.action)
      setMessage(describeRefresh(states))
      await loadQuality()
    } catch { setMessage('更新失敗；保留既有品質限制，不回傳假即時資料。') }
    finally { setRefreshing(false) }
  }

  async function searchDestination(event: FormEvent) {
    event.preventDefault()
    setMessage('')
    try {
      const response = await fetch(api(`/api/geocode?q=${encodeURIComponent(searchText)}`))
      if (!response.ok) throw new Error()
      const data = await response.json()
      setSearchResults(data.results)
      if (!data.results.length) setMessage('找不到符合的臺灣地點')
    } catch { setMessage('OpenStreetMap 地點搜尋暫時無法使用') }
  }

  function useLocation() {
    navigator.geolocation?.getCurrentPosition(
      ({ coords }) => {
        const value = { label: '目前位置', lat: coords.latitude, lng: coords.longitude }
        setDestination(value); setSearchText(value.label); setSearchResults([])
      },
      () => setMessage('無法取得定位，請檢查瀏覽器權限'),
    )
  }

  async function runAgent() {
    setLoading(true); setMessage(''); setResult(null); setSelected(null)
    try {
      const response = await fetch(api('/api/agent/query'), {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ destination, radius_km: radius, max_walk_km: walk, parking_type: parkingType,
          max_budget: budget === '' ? null : Number(budget), top_k: 10, replay_at_snapshot: replay }),
      })
      if (!response.ok) throw new Error()
      const data: AgentResponse = await response.json()
      setResult(data)
      if (!replay && data.refresh && Object.values(data.refresh.sources).some(source => source.action === 'refresh_failed' || source.action === 'refresh_suppressed')) {
        setMessage('即時更新未完成或受頻率保護；結果仍受 stale 品質閘門約束。')
      }
      await loadQuality()
      if (data.recommendations[0]) setSelected(data.recommendations[0].entity_key)
    } catch { setMessage('Agent API 查詢失敗，請確認後端服務') }
    finally { setLoading(false) }
  }

  function selectCandidate(candidate: Candidate) {
    setSelected(candidate.entity_key)
    setMobileView('map')
    cardRefs.current[candidate.entity_key]?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }

  return (
    <div className="app-shell">
      <header>
        <div className="brand"><span className="brand-mark">P</span><span><strong>ParkLens 臺中</strong><small>資訊型 Domain AI Agent</small></span></div>
        <div className="header-status"><span className="pulse" />預測停用 · 僅呈現觀測資訊</div>
      </header>

      <main>
        <aside className="control-panel">
          <section className="intro"><p className="eyebrow">DECISION CONSOLE</p><h1>把停車資訊<br />說清楚再推薦。</h1><p>以資料品質閘門與可追溯決策，探索目的地周邊停車資源。</p></section>
          <form className="query-form" onSubmit={searchDestination}>
            <label>目的地</label>
            <div className="search-row"><input value={searchText} onChange={e => setSearchText(e.target.value)} aria-label="目的地" /><button type="submit">搜尋</button></div>
            <button type="button" className="location-button" onClick={useLocation}>◎ 使用目前位置</button>
            {searchResults.length > 0 && <div className="search-results">{searchResults.map(item => <button type="button" key={`${item.lat}-${item.lng}`} onClick={() => { setDestination(item); setSearchText(item.label); setSearchResults([]) }}>{item.label}</button>)}</div>}
            <div className="field-grid">
              <label>搜尋半徑<input type="number" min="0.1" max="10" step="0.1" value={radius} onChange={e => setRadius(Number(e.target.value))} /><span>km</span></label>
              <label>步行上限<input type="number" min="0.1" max="10" step="0.1" value={walk} onChange={e => setWalk(Number(e.target.value))} /><span>km*</span></label>
            </div>
            <label>停車類型<select value={parkingType} onChange={e => setParkingType(e.target.value)}><option value="any">路邊＋路外</option><option value="roadside">路邊</option><option value="offstreet">路外</option></select></label>
            <label>預算上限（元／時）<input type="number" min="0" placeholder="未知費率將明確標示" value={budget} onChange={e => setBudget(e.target.value)} /></label>
            <label className="toggle"><input type="checkbox" checked={replay} onChange={e => setReplay(e.target.checked)} /><span />離線快照重播展示</label>
            <button type="button" className="primary" onClick={runAgent} disabled={loading}>{loading ? 'Agent 決策中…' : '尋找停車資源 →'}</button>
            <small>* 目前僅以 Haversine 直線距離套用，不是實際步行路網。</small>
          </form>
          {message && <p className="message" role="alert">{message}</p>}
        </aside>

        <section className="workspace">
          <div className="quality-strip">
            <div><span>資料品質</span><strong>{refreshing ? '更新中…' : quality ? Object.values(quality.sources).some(s => s.capture_freshness === 'STALE') ? '快照已過期' : '品質閘門通過' : '載入中'}</strong><button className="refresh-button" onClick={refreshData} disabled={refreshing}>{refreshing ? '請稍候' : '手動更新'}</button></div>
            {quality && Object.entries(quality.sources).map(([name, source]) => <div key={name}><span>{name === 'roadside' ? '路邊' : '路外'} · {source.observations} 次觀測</span><strong>{source.latest_record_count.toLocaleString()} 筆</strong><small>{source.capture_age_minutes.toFixed(0)} 分鐘前擷取 · 來源更新 {source.latest_source_updated_at ? new Date(source.latest_source_updated_at).toLocaleString('zh-TW') : 'UNVERIFIED'}</small></div>)}
            <div><span>來源狀態</span><strong>{quality && Object.values(quality.sources).every(source => source.source_freshness === 'UNVERIFIED') ? 'UNVERIFIED' : '部分已驗證'}</strong><small>頁面載入時間不等於來源更新</small></div>
          </div>
          {quality && <div className="operations-panel" aria-label="排程與服務監控">
            <div><span>本地服務</span><strong>{quality.operations.service_health === 'HEALTHY' ? '運作正常' : '狀態未知'}</strong><small>localhost-only</small></div>
            <div><span>擷取排程</span><strong>{Object.values(quality.sources).some(source => source.gap_status === 'GAP_DETECTED') ? '偵測到缺口' : '觀測間隔正常'}</strong><small>連續失敗 {Math.max(...Object.values(quality.sources).map(source => source.consecutive_failures))} 次</small></div>
            <div><span>SQLite</span><strong>{quality.operations.database_integrity === 'ok' ? '完整性正常' : '需要檢查'}</strong><small>WAL · {(quality.operations.database_storage_bytes / 1024 / 1024).toFixed(1)} MB</small></div>
            <div><span>磁碟可用</span><strong>{quality.operations.disk_free_percent.toFixed(1)}%</strong><small>{(quality.operations.disk_free_bytes / 1024 / 1024 / 1024).toFixed(1)} GB</small></div>
            <div><span>備份</span><strong>{quality.operations.latest_backup ? '可用' : '尚未建立'}</strong><small>{quality.operations.latest_backup ?? '啟用排程後每日 03:45'}</small></div>
          </div>}

          {result?.replay_disclaimer && <div className="replay-banner">歷史重播模式｜{result.replay_disclaimer}</div>}
          <div className="mobile-tabs"><button className={mobileView === 'map' ? 'active' : ''} onClick={() => setMobileView('map')}>地圖</button><button className={mobileView === 'list' ? 'active' : ''} onClick={() => setMobileView('list')}>清單</button></div>
          <div className="map-list-layout">
            <div className={`map-wrap ${mobileView === 'map' ? 'mobile-active' : ''}`}>
              <MapContainer center={[destination.lat, destination.lng]} zoom={15} scrollWheelZoom className="map">
                <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
                <MapFocus destination={destination} candidate={selectedCandidate} />
                <Circle center={[destination.lat, destination.lng]} radius={Math.min(radius, walk) * 1000} pathOptions={{ color: '#ff6b35', fillColor: '#ff6b35', fillOpacity: .04 }} />
                <CircleMarker center={[destination.lat, destination.lng]} radius={9} pathOptions={{ color: '#fff', weight: 3, fillColor: '#ff5a24', fillOpacity: 1 }}><Popup>目的地：{destination.label}</Popup></CircleMarker>
                {result?.recommendations.map(candidate => <CircleMarker key={candidate.entity_key} center={[candidate.latitude, candidate.longitude]} radius={selected === candidate.entity_key ? 11 : 7} eventHandlers={{ click: () => selectCandidate(candidate) }} pathOptions={{ color: '#fff', weight: 2, fillColor: candidate.source_type === 'roadside' ? '#105c50' : '#247ba0', fillOpacity: 1 }}><Popup><strong>{candidate.display_name}</strong><br />{candidate.distance_km.toFixed(2)} km（Estimated）<br />{candidate.source_type === 'roadside' ? `${candidate.observed_available_spaces} 格（Observed）` : `燈號 ${candidate.observed_status_signal?.value ?? 'Unknown'}`}</Popup></CircleMarker>)}
              </MapContainer>
              <div className="legend"><span><i className="roadside" />路邊</span><span><i className="offstreet" />路外</span><span><i className="destination" />目的地</span></div>
            </div>

            <div className={`results-panel ${mobileView === 'list' ? 'mobile-active' : ''}`}>
              <div className="results-title"><div><p className="eyebrow">AGENT RESULT</p><h2>{result ? `${result.recommendations.length} 個候選資源` : '等待查詢'}</h2></div>{result && <span className={`status-pill ${result.status}`}>{result.status}</span>}</div>
              {!result && <div className="empty-state"><span>⌁</span><p>設定條件後，由 Agent 動態選擇路邊、路外工具並通過品質閘門。</p></div>}
              {result?.recommendations.map(candidate => <div key={candidate.entity_key} ref={node => { cardRefs.current[candidate.entity_key] = node }}><CandidateCard candidate={candidate} active={selected === candidate.entity_key} onSelect={() => selectCandidate(candidate)} /></div>)}
              {result && !result.recommendations.length && <div className="empty-state"><span>×</span><p>沒有通過條件與品質閘門的候選。Agent 沒有自行填造結果。</p></div>}
              {selectedCandidate && <section className="detail-card">
                <h3>推薦依據</h3>{Object.entries(selectedCandidate.rank_explanation).map(([name, value]) => <p key={name}>— {name}: {value}</p>)}
                <dl><div><dt>擷取時間</dt><dd>{new Date(selectedCandidate.observed_at).toLocaleString('zh-TW')}</dd></div><div><dt>費率</dt><dd><EvidenceBadge value="Unknown" /> 未提供</dd></div><div><dt>營業資訊</dt><dd><EvidenceBadge value="Unknown" /> 未提供</dd></div><div><dt>未來車位</dt><dd><EvidenceBadge value="Unknown" /> 預測停用</dd></div></dl>
              </section>}
              {result && <details className="trace"><summary>查看 Agent 決策 Trace（{result.trace.length} 步）</summary><ol>{result.trace.map((step, index) => <li key={index}><code>{String(step.stage)}</code> {String(step.action ?? step.status ?? '')}<pre>{JSON.stringify(step, null, 2)}</pre></li>)}</ol>{result.rejected_reasons.length > 0 && <><h3>拒絕／異常原因</h3>{result.rejected_reasons.map((item, index) => <p key={index}>{item.scope}: {item.reason}</p>)}</>}</details>}
            </div>
          </div>
        </section>
      </main>
      <footer>資料：臺中市政府開放資料 · 地圖：OpenStreetMap · 僅供課程研究，不代表抵達時可用車位。</footer>
    </div>
  )
}
