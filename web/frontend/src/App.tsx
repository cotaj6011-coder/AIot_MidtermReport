import { FormEvent, useEffect, useMemo, useRef, useState } from 'react'
import { Circle, CircleMarker, MapContainer, Popup, TileLayer, useMap } from 'react-leaflet'
import GenerativeAgentPanel from './components/GenerativeAgentPanel'
import ImplicitFeedbackPanel from './components/ImplicitFeedbackPanel'
import WalkMeThrough from './components/WalkMeThrough'
import {
  appendFeedbackEvent,
  clearFeedbackState,
  computeSatisfactionSummary,
  detectPairwiseTradeoff,
  loadFeedbackState,
  saveFeedbackState,
  simulatePreferenceProfile,
  type FeedbackState,
  type TradeoffTrait,
} from './lib/implicitFeedback'
import type {
  AgentResponse,
  Candidate,
  Destination,
  FollowupOption,
  FollowupQuestion,
  NLAgentResponse,
  PreferenceBias,
  QualityResponse,
  UIBlock,
} from './types'

const initialDestination: Destination = { label: '臺中市政府', lat: 24.1618, lng: 120.6466 }
const API_BASE = import.meta.env.VITE_API_BASE_URL ?? ''
const api = (path: string) => `${API_BASE}${path}`

const DEFAULT_DESTINATION_FOLLOWUP: FollowupQuestion = {
  kind: 'destination_clarification',
  question: '無法取得目前定位，請問要在哪裡附近找車位？',
  options: [
    { id: 'dest_yizhong', label: '一中街商圈', patch: { destination: { label: '一中街商圈', lat: 24.1497, lng: 120.6848 } } },
    { id: 'dest_parklane', label: '勤美誠品綠園道', patch: { destination: { label: '勤美誠品綠園道', lat: 24.1510, lng: 120.6638 } } },
    { id: 'dest_cityhall', label: '臺中市政府', patch: { destination: { label: '臺中市政府', lat: 24.1618, lng: 120.6466 } } },
    { id: 'dest_fengjia', label: '逢甲夜市', patch: { destination: { label: '逢甲夜市', lat: 24.1790, lng: 120.6466 } } },
  ],
}

export function describeRefresh(states: string[]) {
  if (states.includes('refresh_failed')) return '部分來源更新失敗；網站不會把舊資料宣稱為即時。'
  if (states.includes('refresh_suppressed')) return '更新受頻率限制保護；未送出額外來源請求。'
  return '更新檢查完成；來源更新時間仍依資料提供狀態標示。'
}

function describeCandidateDifference(top1: Candidate, alt: Candidate): string | null {
  const top1Dist = top1.walking_route?.distance_km ?? top1.distance_km
  const altDist = alt.walking_route?.distance_km ?? alt.distance_km
  const diffMeters = Math.round((altDist - top1Dist) * 1000)

  const top1Prob = top1.future_availability?.full_probability
  const altProb = alt.future_availability?.full_probability
  if (typeof top1Prob === 'number' && typeof altProb === 'number' && top1Prob - altProb >= 0.03) {
    return `滿位風險低 ${Math.round((top1Prob - altProb) * 100)}%`
  }
  if (
    top1.source_type === 'roadside' &&
    alt.source_type === 'roadside' &&
    top1.observed_available_spaces != null &&
    alt.observed_available_spaces != null &&
    alt.observed_available_spaces > top1.observed_available_spaces
  ) {
    return `空位多 ${alt.observed_available_spaces - top1.observed_available_spaces} 格`
  }
  if (diffMeters < -20) {
    return `較近 ${Math.abs(diffMeters)}m`
  }
  if (alt.source_type !== top1.source_type) {
    return alt.source_type === 'offstreet' ? '路外場站' : '路邊車格'
  }
  return null
}

function formatDistanceCompact(candidate: Candidate): string {
  if (candidate.walking_route) {
    return `${candidate.walking_route.distance_km.toFixed(2)} km 步行（約 ${candidate.walking_route.duration_minutes} 分）`
  }
  if (candidate.distance_km < 1) {
    return `約 ${Math.round(candidate.distance_km * 1000)} 公尺（直線估算）`
  }
  return `${candidate.distance_km.toFixed(2)} km（直線估算）`
}

function MapFocus({ destination, candidate }: { destination: Destination; candidate?: Candidate }) {
  const map = useMap()
  useEffect(() => {
    map.flyTo(candidate ? [candidate.latitude, candidate.longitude] : [destination.lat, destination.lng], candidate ? 17 : 15)
  }, [candidate, destination, map])
  return null
}

function EvidenceBadge({ value, label }: { value: string; label?: string }) {
  return <span className={`badge badge-${value.toLowerCase()}`}>{label ?? value}</span>
}

function formatOffstreetSignal(code?: string | null): { text: string; dotClass: string; tooltip: string } {
  const normalized = (code ?? '').trim().toUpperCase()
  if (normalized === 'G') return { text: '綠燈（車位充裕）', dotClass: 'sig-g', tooltip: '官方原始色碼 G，非精確剩餘車位數' }
  if (normalized === 'Y') return { text: '黃燈（車位有限）', dotClass: 'sig-y', tooltip: '官方原始色碼 Y，非精確剩餘車位數' }
  if (normalized === 'R') return { text: '紅燈（接近滿位）', dotClass: 'sig-r', tooltip: '官方原始色碼 R，非精確剩餘車位數' }
  if (normalized === 'B') return { text: '代碼 B', dotClass: 'sig-b', tooltip: '臺中官方原始 RGB 代碼 B（官方未公告確切語意，非精確剩餘車位數）' }
  return { text: normalized ? `燈號 ${normalized}` : '無即時燈號', dotClass: 'sig-b', tooltip: '官方原始色碼，非精確剩餘車位數' }
}

function CandidateCard({
  candidate,
  active,
  onSelect,
  badgeLabel,
}: {
  candidate: Candidate
  active: boolean
  onSelect: () => void
  badgeLabel?: string | null
}) {
  const signal = candidate.source_type === 'roadside'
    ? {
        text: candidate.observed_available_spaces != null ? `剩 ${candidate.observed_available_spaces} 格` : '車位未知',
        dotClass: (candidate.observed_available_spaces ?? 0) > 0 ? 'sig-g' : 'sig-r',
        tooltip: '路邊感測觀測可用格數',
      }
    : formatOffstreetSignal(candidate.observed_status_signal?.value)
  const feeBadge = candidate.fee.value != null
    ? { value: candidate.fee.evidence_class, label: `${Math.round(candidate.fee.value)}元/時` }
    : { value: 'Unknown', label: '費率未知' }
  const futureProb = candidate.future_availability.full_probability

  return (
    <button className={`candidate-card ${active ? 'active' : ''}`} onClick={onSelect} id={`card-${candidate.entity_key.replace(':', '-')}`}>
      <span className="candidate-index">{candidate.source_type === 'roadside' ? '路' : '場'}</span>
      <span className="candidate-copy">
        <strong>{candidate.display_name}</strong>
        <span className="candidate-meta">{candidate.walking_route ? `${candidate.walking_route.distance_km.toFixed(2)} km 步行路線` : `${candidate.distance_km.toFixed(2)} km 直線估算`} · 分數 {candidate.rank_score.toFixed(2)}</span>
        <span className="candidate-status" title={signal.tooltip}><i className={`signal-dot ${signal.dotClass}`} />{signal.text}</span>
        <span className="candidate-tags">
          {badgeLabel && <span className="diff-badge">{badgeLabel}</span>}
          <EvidenceBadge value={feeBadge.value} label={feeBadge.label} />
          {candidate.walking_route && <EvidenceBadge value="Observed" label="步行路線" />}
          {typeof futureProb === 'number' && (
            <EvidenceBadge
              value={candidate.future_availability.high_risk ? 'HighRisk' : 'Estimated'}
              label={`滿位 ${(futureProb * 100).toFixed(0)}%`}
            />
          )}
        </span>
      </span>
    </button>
  )
}

type StructuredQueryParams = {
  destination: Destination
  radius_km: number
  max_walk_km: number
  parking_type: string
  max_budget: number | null
  require_known_fee: boolean
  arrival_minutes: number
  vehicle_type: string
  space_type: string
  walking_mode: string
  excluded_entity_keys: string[]
  require_available_now: boolean
  preference_bias?: PreferenceBias
  previous_query_id?: string | null
  replan_reason?: string | null
}

export default function App() {
  const [destination, setDestination] = useState(initialDestination)
  const [searchText, setSearchText] = useState(initialDestination.label)
  const [searchResults, setSearchResults] = useState<Destination[]>([])
  const [radius, setRadius] = useState(1)
  const [walk, setWalk] = useState(1)
  const [budget, setBudget] = useState('')
  const [parkingType, setParkingType] = useState('any')
  const [replay, setReplay] = useState(false)
  const [arrivalMinutes, setArrivalMinutes] = useState(0)
  const [vehicleType, setVehicleType] = useState('car')
  const [spaceType, setSpaceType] = useState('general')
  const [knownFee, setKnownFee] = useState(true)
  const [routeWalking, setRouteWalking] = useState(false)
  const [excludedEntityKeys, setExcludedEntityKeys] = useState<string[]>([])
  const [result, setResult] = useState<AgentResponse | null>(null)
  const [quality, setQuality] = useState<QualityResponse | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [locating, setLocating] = useState(false)
  const [refreshing, setRefreshing] = useState(false)
  const [message, setMessage] = useState('')
  const [mobileView, setMobileView] = useState<'map' | 'list'>('map')
  const [nlPrompt, setNlPrompt] = useState('')
  const [uiBlocks, setUiBlocks] = useState<UIBlock[] | null>(null)
  const [tourOpen, setTourOpen] = useState(false)
  const [showAllCandidates, setShowAllCandidates] = useState(false)
  const [missingDestFollowup, setMissingDestFollowup] = useState<FollowupQuestion | null>(null)
  const [feedbackState, setFeedbackState] = useState<FeedbackState>(() => loadFeedbackState())

  const cardRefs = useRef<Record<string, HTMLDivElement | null>>({})
  const replayTouchedRef = useRef(false)
  const currentImpressionIdRef = useRef<string | null>(null)
  const lastImpressionAtRef = useRef<number>(0)
  const impressionInteractedRef = useRef<boolean>(false)

  const feedbackSummary = useMemo(() => computeSatisfactionSummary(feedbackState), [feedbackState])
  const selectedCandidate = useMemo(() => result?.recommendations.find(c => c.entity_key === selected), [result, selected])
  const leadCandidate = result?.recommendations[0]
  const altCandidate = result?.recommendations[1]
  const extraCandidates = useMemo(() => (result?.recommendations.slice(2) ?? []), [result])

  async function loadQuality() {
    const response = await fetch(api('/api/operations/status'))
    if (!response.ok) throw new Error()
    const data: QualityResponse = await response.json()
    setQuality(data)
    if (!replayTouchedRef.current && data.operations?.data_mode === 'fixed_snapshot') {
      setReplay(true)
    }
  }

  useEffect(() => { loadQuality().catch(() => setMessage('品質監控暫時無法載入')) }, [])

  function recordFeedback(event: Parameters<typeof appendFeedbackEvent>[1]) {
    setFeedbackState(prev => appendFeedbackEvent(prev, event))
  }

  function startImpression(queryId: string, hasCandidates: boolean, isReplanOrFollowup: boolean) {
    if (!isReplanOrFollowup && currentImpressionIdRef.current && !impressionInteractedRef.current) {
      if (Date.now() - lastImpressionAtRef.current < 60_000) {
        recordFeedback({
          impressionId: currentImpressionIdRef.current,
          type: 'quick_requery',
          source: 'user',
        })
      }
    }
    if (!hasCandidates) {
      currentImpressionIdRef.current = null
      return
    }
    const impressionId = `${queryId}-${Date.now().toString(36)}`
    currentImpressionIdRef.current = impressionId
    lastImpressionAtRef.current = Date.now()
    impressionInteractedRef.current = false
    recordFeedback({
      impressionId,
      type: 'impression',
      source: 'user',
    })
  }

  async function refreshData() {
    setRefreshing(true); setMessage('正在安全更新資料；重複請求會自動合併。')
    try {
      const response = await fetch(api('/api/agent/query'), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ destination, top_k: 1, replay_at_snapshot: false, refresh_if_stale: true }) })
      if (!response.ok) throw new Error()
      const data = await response.json()
      const states = Object.values(data.refresh.sources as Record<string, { action: string }>).map(source => source.action)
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
        setMissingDestFollowup(null)
      },
      () => setMessage('無法取得定位，請檢查瀏覽器權限'),
    )
  }

  async function executeStructuredQuery(params: StructuredQueryParams, isReplanOrFollowup = false) {
    const previousQueryId = params.previous_query_id ?? (result?.status !== 'ok' ? result?.query_id : null)
    const bias = params.preference_bias ?? feedbackSummary.inferredBias
    setLoading(true); setMessage(''); setMissingDestFollowup(null); setShowAllCandidates(false)
    setResult(null); setSelected(null); setUiBlocks(null)
    try {
      const response = await fetch(api('/api/agent/query'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          destination: params.destination,
          radius_km: params.radius_km,
          max_walk_km: params.max_walk_km,
          parking_type: params.parking_type,
          max_budget: params.max_budget,
          require_known_fee: params.require_known_fee,
          arrival_minutes: params.arrival_minutes,
          vehicle_type: params.vehicle_type,
          space_type: params.space_type,
          walking_mode: params.walking_mode,
          previous_query_id: previousQueryId,
          excluded_entity_keys: params.excluded_entity_keys,
          require_available_now: params.require_available_now,
          preference_bias: bias,
          replan_reason: params.replan_reason ?? null,
          top_k: 10,
          replay_at_snapshot: replay,
        }),
      })
      if (!response.ok) throw new Error()
      const data: AgentResponse = await response.json()
      setResult(data)
      startImpression(data.query_id, data.status === 'ok' && data.recommendations.length > 0, isReplanOrFollowup)
      if (!replay && data.refresh && Object.values(data.refresh.sources).some(source => source.action === 'refresh_failed' || source.action === 'refresh_suppressed')) {
        setMessage('即時更新未完成或受頻率保護；結果仍受 stale 品質閘門約束。')
      }
      await loadQuality().catch(() => undefined)
      if (data.recommendations[0]) setSelected(data.recommendations[0].entity_key)
    } catch { setMessage('Agent API 查詢失敗，請確認後端服務') }
    finally { setLoading(false) }
  }

  function currentStructuredParams(overrides: Partial<StructuredQueryParams> = {}): StructuredQueryParams {
    const effectiveArrival = overrides.arrival_minutes ?? arrivalMinutes
    return {
      destination,
      radius_km: radius,
      max_walk_km: walk,
      parking_type: parkingType,
      max_budget: budget === '' ? null : Number(budget),
      require_known_fee: knownFee,
      arrival_minutes: arrivalMinutes,
      vehicle_type: vehicleType,
      space_type: spaceType,
      walking_mode: routeWalking ? 'pedestrian_route' : 'straight_line',
      excluded_entity_keys: excludedEntityKeys,
      require_available_now: effectiveArrival === 0,
      ...overrides,
    }
  }

  async function runAgent() {
    await executeStructuredQuery(currentStructuredParams())
  }

  function oneTapPark() {
    setMessage('')
    setMissingDestFollowup(null)
    if (!navigator.geolocation) {
      setResult(null)
      setSelected(null)
      setUiBlocks(null)
      setMissingDestFollowup(DEFAULT_DESTINATION_FOLLOWUP)
      setMessage('目前瀏覽器不支援定位，請直接選擇要去哪裡附近停車。')
      return
    }
    setLocating(true)
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        setLocating(false)
        const loc: Destination = { label: '目前位置', lat: coords.latitude, lng: coords.longitude }
        setDestination(loc)
        setSearchText(loc.label)
        setSearchResults([])
        setRadius(1)
        setWalk(1)
        setParkingType('any')
        setBudget('')
        setArrivalMinutes(0)
        setVehicleType('car')
        setSpaceType('general')
        setExcludedEntityKeys([])
        void executeStructuredQuery({
          destination: loc,
          radius_km: 1,
          max_walk_km: 1,
          parking_type: 'any',
          max_budget: null,
          require_known_fee: true,
          arrival_minutes: 0,
          vehicle_type: 'car',
          space_type: 'general',
          walking_mode: routeWalking ? 'pedestrian_route' : 'straight_line',
          excluded_entity_keys: [],
          require_available_now: true,
        })
      },
      () => {
        setLocating(false)
        setResult(null)
        setSelected(null)
        setUiBlocks(null)
        setMissingDestFollowup(DEFAULT_DESTINATION_FOLLOWUP)
        setMessage('未取得定位權限，請直接選擇要去哪裡附近停車。')
      },
    )
  }

  async function runNLAgent(promptText: string) {
    const previousQueryId = result?.status !== 'ok' ? result?.query_id ?? null : null
    setLoading(true); setMessage(''); setMissingDestFollowup(null); setShowAllCandidates(false)
    setResult(null); setSelected(null)
    setExcludedEntityKeys([])
    try {
      const response = await fetch(api('/api/agent/nl-query'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          prompt: promptText,
          replay_at_snapshot: replay,
          refresh_if_stale: !replay,
          previous_query_id: previousQueryId,
          excluded_entity_keys: [],
          preference_bias: feedbackSummary.inferredBias,
          require_explicit_destination: true,
        }),
      })
      if (!response.ok) throw new Error()
      const data: NLAgentResponse = await response.json()
      if (data.parsed_query && data.status !== 'clarification_required') {
        const q = data.parsed_query
        setDestination(q.destination)
        setSearchText(q.destination.label)
        setSearchResults([])
        setRadius(q.radius_km)
        setWalk(q.max_walk_km)
        setParkingType(q.parking_type)
        setBudget(q.max_budget == null ? '' : String(q.max_budget))
        setKnownFee(q.require_known_fee)
        setArrivalMinutes(q.arrival_minutes)
        setVehicleType(q.vehicle_type)
        setSpaceType(q.space_type)
        setRouteWalking(q.walking_mode === 'pedestrian_route')
      }
      setResult(data)
      setUiBlocks(data.ui_blocks ?? null)
      startImpression(data.query_id, data.status === 'ok' && data.recommendations.length > 0, false)
      if (!replay && data.refresh && Object.values(data.refresh.sources).some(source => source.action === 'refresh_failed' || source.action === 'refresh_suppressed')) {
        setMessage('即時更新未完成或受頻率保護；結果仍受 stale 品質閘門約束。')
      }
      await loadQuality().catch(() => undefined)
      if (data.recommendations[0]) setSelected(data.recommendations[0].entity_key)
    } catch {
      setMessage('自然語言 Agent 查詢失敗，請確認後端服務')
    } finally {
      setLoading(false)
    }
  }

  function applyFollowupOption(option: FollowupOption) {
    const patch = option.patch
    let nextDestination = destination
    let nextRadius = radius
    let nextWalk = walk
    let nextParkingType = parkingType
    let nextBudget = budget === '' ? null : Number(budget)
    let nextArrival = arrivalMinutes
    let nextExcluded = excludedEntityKeys

    if (patch.destination && typeof patch.destination === 'object') {
      const destPatch = patch.destination as Destination
      nextDestination = { label: destPatch.label, lat: destPatch.lat, lng: destPatch.lng }
      setDestination(nextDestination)
      setSearchText(nextDestination.label)
      setSearchResults([])
      nextExcluded = []
      setExcludedEntityKeys([])
    }
    if (typeof patch.radius_km === 'number') {
      nextRadius = patch.radius_km
      setRadius(nextRadius)
    }
    if (typeof patch.max_walk_km === 'number') {
      nextWalk = patch.max_walk_km
      setWalk(nextWalk)
    }
    if (typeof patch.parking_type === 'string') {
      nextParkingType = patch.parking_type
      setParkingType(nextParkingType)
    }
    if ('max_budget' in patch) {
      nextBudget = patch.max_budget == null ? null : Number(patch.max_budget)
      setBudget(nextBudget == null ? '' : String(nextBudget))
    }
    if (typeof patch.arrival_minutes === 'number') {
      nextArrival = patch.arrival_minutes
      setArrivalMinutes(nextArrival)
    }
    if (Array.isArray(patch.excluded_entity_keys)) {
      nextExcluded = patch.excluded_entity_keys.map(String)
      setExcludedEntityKeys(nextExcluded)
    }

    const nextRequireNow =
      typeof patch.require_available_now === 'boolean' ? patch.require_available_now : nextArrival === 0

    void executeStructuredQuery(
      currentStructuredParams({
        destination: nextDestination,
        radius_km: nextRadius,
        max_walk_km: nextWalk,
        parking_type: nextParkingType,
        max_budget: nextBudget,
        arrival_minutes: nextArrival,
        excluded_entity_keys: nextExcluded,
        require_available_now: nextRequireNow,
      }),
      true,
    )
  }

  function reportFullAndReplan() {
    if (!leadCandidate) return
    if (currentImpressionIdRef.current) {
      impressionInteractedRef.current = true
      recordFeedback({
        impressionId: currentImpressionIdRef.current,
        type: 'report_full_replan',
        rankPosition: 1,
        source: 'user',
      })
    }
    const nextExcluded = excludedEntityKeys.includes(leadCandidate.entity_key)
      ? excludedEntityKeys
      : [...excludedEntityKeys, leadCandidate.entity_key]
    setExcludedEntityKeys(nextExcluded)
    void executeStructuredQuery(
      currentStructuredParams({
        excluded_entity_keys: nextExcluded,
        previous_query_id: result?.query_id ?? null,
        replan_reason: 'user_reported_full',
      }),
      true,
    )
  }

  function acceptAndNavigate(candidate: Candidate, rankIndex: number) {
    if (currentImpressionIdRef.current) {
      impressionInteractedRef.current = true
      if (rankIndex === 0) {
        recordFeedback({
          impressionId: currentImpressionIdRef.current,
          type: 'accept_top1',
          rankPosition: 1,
          source: 'user',
        })
      } else if (leadCandidate) {
        recordFeedback({
          impressionId: currentImpressionIdRef.current,
          type: 'choose_alternative',
          rankPosition: rankIndex + 1,
          chosenTrait: detectPairwiseTradeoff(leadCandidate, candidate),
          source: 'user',
        })
      }
    }
    setMessage(`已選擇「${candidate.display_name}」並啟動導航（已記錄採納偏好）。`)
    if (typeof window !== 'undefined' && typeof window.open === 'function') {
      const url = `https://www.google.com/maps/dir/?api=1&destination=${candidate.latitude},${candidate.longitude}`
      window.open(url, '_blank', 'noopener,noreferrer')
    }
  }

  function relaxFormConstraints() {
    setBudget('')
    setRadius(2)
    setWalk(2)
    setSpaceType('general')
    setMessage('已放寬條件，請確認後按「尋找停車資源」。')
  }

  function selectCandidateByKey(entityKey: string) {
    const idx = result?.recommendations.findIndex(c => c.entity_key === entityKey) ?? -1
    if (idx >= 0 && result) {
      handleUserSelectCandidate(result.recommendations[idx], idx)
    }
  }

  function selectCandidate(candidate: Candidate) {
    setSelected(candidate.entity_key)
    setMobileView('map')
    cardRefs.current[candidate.entity_key]?.scrollIntoView?.({ behavior: 'smooth', block: 'nearest' })
  }

  function handleUserSelectCandidate(candidate: Candidate, rankIndex: number) {
    selectCandidate(candidate)
    if (rankIndex > 0 && leadCandidate && currentImpressionIdRef.current) {
      impressionInteractedRef.current = true
      recordFeedback({
        impressionId: currentImpressionIdRef.current,
        type: 'choose_alternative',
        rankPosition: rankIndex + 1,
        chosenTrait: detectPairwiseTradeoff(leadCandidate, candidate),
        source: 'user',
      })
    }
  }

  function handleToggleFeedback(enabled: boolean) {
    const next = saveFeedbackState({ ...feedbackState, enabled })
    setFeedbackState(next)
    const nextSummary = computeSatisfactionSummary(next)
    if (result && result.status === 'ok') {
      void executeStructuredQuery(currentStructuredParams({ preference_bias: nextSummary.inferredBias }), true)
    }
  }

  function handleClearFeedback() {
    const next = clearFeedbackState(feedbackState.enabled)
    setFeedbackState(next)
    setMessage('已清除本機隱性回饋紀錄，恢復均衡排序。')
    if (result && result.status === 'ok') {
      void executeStructuredQuery(currentStructuredParams({ preference_bias: 'balanced' }), true)
    }
  }

  function handleSimulateFeedback(trait: TradeoffTrait) {
    const next = simulatePreferenceProfile(feedbackState, trait, 3)
    setFeedbackState(next)
    const nextSummary = computeSatisfactionSummary(next)
    setMessage(
      trait === 'closer'
        ? '已模擬 3 次「偏好距離較近」選擇，模型自動調整為距離優先排序。'
        : '已模擬 3 次「偏好空位多／低風險」選擇，模型自動調整為空位安全優先排序。',
    )
    if (result && result.status === 'ok') {
      void executeStructuredQuery(currentStructuredParams({ preference_bias: nextSummary.inferredBias }), true)
    }
  }

  const activeFollowup = missingDestFollowup ?? result?.followup_question ?? null

  return (
    <div className="app-shell">
      <header>
        <div className="brand"><span className="brand-mark">P</span><span><strong>ParkLens 臺中</strong><small>資訊型 Domain AI Agent</small></span></div>
        <div className="header-actions">
          <button type="button" className="tour-launch-btn" onClick={() => setTourOpen(true)}>🎯 報告導覽模式</button>
          <div className="header-status"><span className="pulse" />{quality?.operations.prediction?.status === 'EXPERIMENTAL' ? '臺中抵達預測 · 研究驗證版' : '觀測資訊 · 預測模型未載入'}</div>
        </div>
      </header>

      <main>
        <aside className="control-panel" data-tour="control-panel">
          <section className="intro">
            <p className="eyebrow">PARKING AI AGENT</p>
            <h1>按一下，<br />剩下的交給 Agent。</h1>
            <p>免填繁瑣表單：一鍵定位直接推薦首選與備選，必要時才問一題，遇到已滿立即保留條件換下一個。</p>
          </section>

          <div className="one-tap-box">
            <button
              type="button"
              className="one-tap-primary"
              onClick={oneTapPark}
              disabled={loading || locating}
            >
              {locating ? '定位中…' : loading ? 'Agent 決策中…' : '📍 一鍵找附近車位'}
            </button>
            <div className="task-context-pills" aria-label="目前任務條件">
              <span>📍 {destination.label}</span>
              <span>🕒 {arrivalMinutes === 0 ? '現在' : `${arrivalMinutes} 分鐘後`}</span>
              <span>🚗 {vehicleType === 'car' ? '汽車' : '機車'}</span>
              <span>📏 {Math.min(radius, walk).toFixed(1)} km</span>
              {excludedEntityKeys.length > 0 && (
                <button
                  type="button"
                  className="exclusion-pill"
                  onClick={() => {
                    setExcludedEntityKeys([])
                    void executeStructuredQuery(currentStructuredParams({ excluded_entity_keys: [] }), true)
                  }}
                >
                  已排除 {excludedEntityKeys.length} 處 ✕
                </button>
              )}
            </div>
          </div>

          <details className="advanced-drawer">
            <summary>進階條件與研究設定（表單模式）</summary>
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
              <label>預計抵達<select value={arrivalMinutes} onChange={e => setArrivalMinutes(Number(e.target.value))}><option value="0">現在（只查觀測）</option><option value="30">30 分鐘後</option><option value="60">60 分鐘後</option></select></label>
              <label>車種<select value={vehicleType} onChange={e => setVehicleType(e.target.value)}><option value="car">汽車</option><option value="motorcycle">機車</option></select></label>
              <label>車格需求<select value={spaceType} onChange={e => setSpaceType(e.target.value)}><option value="general">一般</option><option value="accessible">身障（需符合使用資格）</option><option value="family">親子（需符合使用資格）</option><option value="electric">電動車</option></select></label>
              <label>預算上限（元／時）<input type="number" min="0" placeholder="未知費率將明確標示" value={budget} onChange={e => setBudget(e.target.value)} /></label>
              <label className="toggle"><input type="checkbox" checked={knownFee} onChange={e => setKnownFee(e.target.checked)} /><span />設定預算時排除費率未知</label>
              <label className="toggle"><input type="checkbox" checked={routeWalking} onChange={e => setRouteWalking(e.target.checked)} /><span />驗證實際步行路線（較慢）</label>
              <label className="toggle"><input type="checkbox" checked={replay} onChange={e => { replayTouchedRef.current = true; setReplay(e.target.checked) }} /><span />離線快照重播展示</label>
              <button type="button" className="primary" onClick={runAgent} disabled={loading}>{loading ? 'Agent 決策中…' : '尋找停車資源 →'}</button>
              <small>* 未勾選路線驗證時為直線估算。費率以官方公告解析的最高時租估算，實際收費依現場公告。</small>
            </form>
          </details>

          <ImplicitFeedbackPanel
            enabled={feedbackState.enabled}
            summary={feedbackSummary}
            onToggleEnabled={handleToggleFeedback}
            onClear={handleClearFeedback}
            onSimulate={handleSimulateFeedback}
          />

          {message && <p className="message" role="alert">{message}</p>}
        </aside>

        <section className="workspace">
          <GenerativeAgentPanel
            prompt={nlPrompt}
            onPromptChange={setNlPrompt}
            onSubmitPrompt={runNLAgent}
            loading={loading}
            uiBlocks={uiBlocks}
            selectedEntityKey={selected}
            onSelectCandidate={selectCandidateByKey}
            onRelaxConstraints={relaxFormConstraints}
            onApplyFollowup={applyFollowupOption}
          />
          <div data-tour="quality-ops">
            <div className="quality-strip">
              <div><span>資料品質</span><strong>{refreshing ? '更新中…' : quality ? Object.values(quality.sources).some(s => s.capture_freshness === 'STALE') ? '快照已過期' : '品質閘門通過' : '載入中'}</strong><button className="refresh-button" onClick={refreshData} disabled={refreshing}>{refreshing ? '請稍候' : '手動更新'}</button></div>
              {quality && Object.entries(quality.sources).map(([name, source]) => <div key={name}><span>{name === 'roadside' ? '路邊' : '路外'} · {source.observations} 次觀測</span><strong>{source.latest_record_count.toLocaleString()} 筆</strong><small>{source.capture_age_minutes.toFixed(0)} 分鐘前擷取 · 來源更新 {source.latest_source_updated_at ? new Date(source.latest_source_updated_at).toLocaleString('zh-TW') : 'UNVERIFIED'}</small></div>)}
              <div><span>來源狀態</span><strong>{quality && Object.values(quality.sources).every(source => source.source_freshness === 'UNVERIFIED') ? 'UNVERIFIED' : '部分已驗證'}</strong><small>頁面載入時間不等於來源更新</small></div>
            </div>
            {quality && <div className="operations-panel" aria-label="排程與服務監控">
              <div><span>服務狀態</span><strong>{quality.operations.service_health === 'HEALTHY' ? '運作正常' : '狀態未知'}</strong><small>{quality.operations.bind_policy === 'public' ? '公開服務' : '本機服務'} · {quality.operations.data_mode === 'fixed_snapshot' ? '固定快照' : '查詢時檢查更新'}</small></div>
              <div><span>擷取排程</span><strong>{Object.values(quality.sources).some(source => source.gap_status === 'GAP_DETECTED') ? '偵測到缺口' : '觀測間隔正常'}</strong><small>連續失敗 {Math.max(...Object.values(quality.sources).map(source => source.consecutive_failures))} 次</small></div>
              <div><span>SQLite</span><strong>{quality.operations.database_integrity === 'ok' ? '完整性正常' : '需要檢查'}</strong><small>WAL · {(quality.operations.database_storage_bytes / 1024 / 1024).toFixed(1)} MB</small></div>
              <div><span>磁碟可用</span><strong>{quality.operations.disk_free_percent.toFixed(1)}%</strong><small>{(quality.operations.disk_free_bytes / 1024 / 1024 / 1024).toFixed(1)} GB</small></div>
              <div><span>備份</span><strong>{quality.operations.latest_backup ? '可用' : '尚未建立'}</strong><small>{quality.operations.latest_backup ?? '啟用排程後每日 03:45'}</small></div>
            </div>}
          </div>

          {result?.replay_disclaimer && <div className="replay-banner">歷史重播模式｜{result.replay_disclaimer}</div>}
          <div className="mobile-tabs"><button className={mobileView === 'map' ? 'active' : ''} onClick={() => setMobileView('map')}>地圖</button><button className={mobileView === 'list' ? 'active' : ''} onClick={() => setMobileView('list')}>清單</button></div>
          <div className="map-list-layout">
            <div className={`map-wrap ${mobileView === 'map' ? 'mobile-active' : ''}`} data-tour="map-wrap">
              <MapContainer center={[destination.lat, destination.lng]} zoom={15} scrollWheelZoom className="map">
                <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
                <MapFocus destination={destination} candidate={selectedCandidate} />
                <Circle center={[destination.lat, destination.lng]} radius={Math.min(radius, walk) * 1000} pathOptions={{ color: '#ff6b35', fillColor: '#ff6b35', fillOpacity: .04 }} />
                <CircleMarker center={[destination.lat, destination.lng]} radius={9} pathOptions={{ color: '#fff', weight: 3, fillColor: '#ff5a24', fillOpacity: 1 }}><Popup>目的地：{destination.label}</Popup></CircleMarker>
                {result?.recommendations.map(candidate => <CircleMarker key={candidate.entity_key} center={[candidate.latitude, candidate.longitude]} radius={selected === candidate.entity_key ? 11 : 7} eventHandlers={{ click: () => { const idx = result.recommendations.findIndex(item => item.entity_key === candidate.entity_key); handleUserSelectCandidate(candidate, idx >= 0 ? idx : 0) } }} pathOptions={{ color: '#fff', weight: 2, fillColor: candidate.source_type === 'roadside' ? '#105c50' : '#247ba0', fillOpacity: 1 }}><Popup><strong>{candidate.display_name}</strong><br />{candidate.distance_km.toFixed(2)} km（Estimated）<br />{candidate.source_type === 'roadside' ? `${candidate.observed_available_spaces} 格（Observed）` : `燈號 ${candidate.observed_status_signal?.value ?? 'Unknown'}`}</Popup></CircleMarker>)}
              </MapContainer>
              <div className="legend"><span><i className="roadside" />路邊</span><span><i className="offstreet" />路外</span><span><i className="destination" />目的地</span></div>
            </div>

            <div className={`results-panel ${mobileView === 'list' ? 'mobile-active' : ''}`} data-tour="results-panel">
              <div className="results-title">
                <div>
                  <p className="eyebrow">AGENT DECISION</p>
                  <h2>{result ? (leadCandidate ? 'Agent 首選與備選' : '需要你確認一項調整') : '等待指令'}</h2>
                </div>
                {result && <span className={`status-pill ${result.status}`}>{result.status}</span>}
              </div>

              {activeFollowup && activeFollowup.kind !== 'arrival_time_check' && activeFollowup.options.length > 0 && (
                <div className="followup-card" role="region" aria-label="Agent 單題追問">
                  <span className="eyebrow">AGENT FOLLOW-UP · 只問一題</span>
                  <p className="followup-question">{activeFollowup.question}</p>
                  <div className="followup-options">
                    {activeFollowup.options.map(option => (
                      <button
                        key={option.id}
                        type="button"
                        className="followup-option-btn"
                        disabled={loading}
                        onClick={() => applyFollowupOption(option)}
                      >
                        {option.label}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {!result && !missingDestFollowup && (
                <div className="empty-state">
                  <span>⌁</span>
                  <p>按左側「一鍵找附近車位」，或直接輸入／說一句想去哪裡，Agent 會自動挑選資料並決定首選與備選。</p>
                </div>
              )}

              {leadCandidate && (
                <section className="agent-primary-card" aria-label="Agent 首選決策">
                  <div className="primary-card-head">
                    <span className="primary-rank-tag">首選推薦</span>
                    {result?.preference_bias && result.preference_bias !== 'balanced' && (
                      <span className="bias-tag">
                        {result.preference_bias === 'closer' ? '已套用：偏好距離近' : '已套用：偏好空位多'}
                      </span>
                    )}
                  </div>
                  {result?.agent_summary && <p className="agent-summary-text">{result.agent_summary}</p>}
                  <div ref={node => { cardRefs.current[leadCandidate.entity_key] = node }}>
                    <CandidateCard
                      candidate={leadCandidate}
                      active={selected === leadCandidate.entity_key}
                      onSelect={() => handleUserSelectCandidate(leadCandidate, 0)}
                    />
                  </div>
                  <p className="primary-meta-line">{formatDistanceCompact(leadCandidate)}</p>
                  <div className="primary-action-row">
                    <button
                      type="button"
                      className="accept-nav-btn"
                      onClick={() => acceptAndNavigate(leadCandidate, 0)}
                    >
                      🧭 就停這裡（開始導航）
                    </button>
                    <button
                      type="button"
                      className="replan-full-btn"
                      disabled={loading}
                      onClick={reportFullAndReplan}
                    >
                      🔄 這裡滿了，換下一個
                    </button>
                  </div>

                  {activeFollowup?.kind === 'arrival_time_check' && activeFollowup.options.length > 0 && (
                    <div className="followup-pill-bar" aria-label="抵達時間快速切換">
                      <span>{activeFollowup.question}</span>
                      <div className="followup-pill-actions">
                        {activeFollowup.options.map(option => (
                          <button
                            key={option.id}
                            type="button"
                            className="followup-pill-btn"
                            disabled={loading}
                            onClick={() => applyFollowupOption(option)}
                          >
                            {option.label}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </section>
              )}

              {altCandidate && (
                <div className="alt-section">
                  <p className="alt-heading">備選方案（保留條件下第二選擇）</p>
                  <div ref={node => { cardRefs.current[altCandidate.entity_key] = node }}>
                    <CandidateCard
                      candidate={altCandidate}
                      active={selected === altCandidate.entity_key}
                      badgeLabel={describeCandidateDifference(leadCandidate!, altCandidate)}
                      onSelect={() => handleUserSelectCandidate(altCandidate, 1)}
                    />
                  </div>
                </div>
              )}

              {extraCandidates.length > 0 && (
                <div className="extra-candidates">
                  <button
                    type="button"
                    className="expand-candidates-btn"
                    onClick={() => setShowAllCandidates(prev => !prev)}
                  >
                    {showAllCandidates ? '收合其餘候選' : `展開其餘 ${extraCandidates.length} 個候選`}
                  </button>
                  {showAllCandidates && extraCandidates.map((candidate, idx) => (
                    <div key={candidate.entity_key} ref={node => { cardRefs.current[candidate.entity_key] = node }}>
                      <CandidateCard
                        candidate={candidate}
                        active={selected === candidate.entity_key}
                        onSelect={() => handleUserSelectCandidate(candidate, idx + 2)}
                      />
                    </div>
                  ))}
                </div>
              )}

              {result && !result.recommendations.length && result.status !== 'clarification_required' && (
                <div className="empty-state">
                  <span>×</span>
                  <p>沒有通過條件與品質閘門的候選。Agent 沒有自行填造結果。</p>
                </div>
              )}
              {result?.review_action && (
                <div className="message">
                  <p>{result.review_action.instruction}</p>
                  <button type="button" onClick={relaxFormConstraints}>放寬條件，等待確認</button>
                </div>
              )}

              {selectedCandidate && <section className="detail-card">
                <div className="detail-head">
                  <h3>推薦依據：{selectedCandidate.display_name}</h3>
                  {selectedCandidate.entity_key !== leadCandidate?.entity_key && (
                    <button
                      type="button"
                      className="detail-nav-btn"
                      onClick={() => {
                        const idx = result?.recommendations.findIndex(c => c.entity_key === selectedCandidate.entity_key) ?? 1
                        acceptAndNavigate(selectedCandidate, Math.max(1, idx))
                      }}
                    >
                      🧭 導航至此備選
                    </button>
                  )}
                </div>
                {Object.entries(selectedCandidate.rank_explanation).map(([name, value]) => <p key={name}>— {name}: {value}</p>)}
                <dl><div><dt>擷取時間</dt><dd>{new Date(selectedCandidate.observed_at).toLocaleString('zh-TW')}</dd></div>
                  <div><dt>費率</dt><dd><EvidenceBadge value={selectedCandidate.fee.evidence_class} /> {selectedCandidate.fee.value == null ? '未提供' : `${Math.round(selectedCandidate.fee.value)} 元／時`}<small>{selectedCandidate.fee.raw_text}</small></dd></div>
                  <div><dt>收費／營業時段</dt><dd><EvidenceBadge value={selectedCandidate.business_hours.evidence_class} /> {selectedCandidate.business_hours.value ?? '未提供'}</dd></div>
                  <div><dt>抵達預測</dt><dd><EvidenceBadge value={selectedCandidate.future_availability.evidence_class} />{selectedCandidate.future_availability.predicted_available_spaces == null ? selectedCandidate.future_availability.reason : <><span>{selectedCandidate.future_availability.predicted_available_spaces} 格 · 滿位機率 {((selectedCandidate.future_availability.full_probability ?? 0)*100).toFixed(1)}%{selectedCandidate.future_availability.high_risk ? '（高風險）' : ''}</span><small>目標時間 {new Date(selectedCandidate.future_availability.target_time!).toLocaleString('zh-TW')} · 研究模型，非保證有位</small></>}</dd></div>
                  {selectedCandidate.walking_route && <div><dt>步行路線</dt><dd>{selectedCandidate.walking_route.duration_minutes} 分鐘 · {selectedCandidate.walking_route.provider}</dd></div>}
                </dl>
              </section>}
              {result && <details className="trace" data-tour="trace-section"><summary>查看 Agent 決策 Trace（{result.trace.length} 步）</summary><ol>{result.trace.map((step, index) => <li key={index}><code>{String(step.stage)}</code> {String(step.action ?? step.status ?? '')}<pre>{JSON.stringify(step, null, 2)}</pre></li>)}</ol>{result.rejected_reasons.length > 0 && <><h3>拒絕／異常原因</h3>{result.rejected_reasons.map((item, index) => <p key={index}>{item.scope}: {item.reason}</p>)}</>}</details>}
            </div>
          </div>
        </section>
      </main>
      <WalkMeThrough
        open={tourOpen}
        onClose={() => setTourOpen(false)}
        onRunDemoPrompt={() => {
          const demo = '30 分鐘後到台中市政府，找路邊低滿位風險車位'
          setNlPrompt(demo)
          void runNLAgent(demo)
        }}
      />
      <footer>資料：臺中市政府開放資料 · 地圖：OpenStreetMap · 僅供課程研究，不代表抵達時可用車位。</footer>
    </div>
  )
}
