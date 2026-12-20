import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import App, { describeRefresh } from './App'
import { clearFeedbackState } from './lib/implicitFeedback'

vi.mock('react-leaflet', () => ({
  MapContainer: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  TileLayer: () => null, Circle: () => null, CircleMarker: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  Popup: ({ children }: { children: React.ReactNode }) => <div>{children}</div>, useMap: () => ({ flyTo: vi.fn() }),
}))
afterEach(() => { cleanup(); clearFeedbackState(true); vi.unstubAllGlobals() })

test('renders evidence and safety labels', () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('offline')))
  render(<App />)
  expect(screen.getByText('觀測資訊 · 預測模型未載入')).toBeInTheDocument()
  expect(screen.getByText(/未勾選路線驗證時為直線估算/)).toBeInTheDocument()
  expect(screen.getByText('離線快照重播展示')).toBeInTheDocument()
})

test('sends arrival, vehicle, budget and route constraints to the API', async () => {
  const fetch = vi.fn().mockImplementation((url: string) => url.includes('/api/agent/query')
    ? Promise.resolve({ ok: true, json: async () => ({ status: 'no_candidates', recommendations: [], trace: [], rejected_reasons: [], query_id: '0123456789abcdef', review_action: { instruction: '調整條件後重新查詢' } }) })
    : Promise.reject(new Error('offline')))
  vi.stubGlobal('fetch', fetch)
  render(<App />)
  fireEvent.change(screen.getByLabelText('預計抵達'), { target: { value: '60' } })
  fireEvent.change(screen.getByLabelText('車種'), { target: { value: 'motorcycle' } })
  fireEvent.change(screen.getByLabelText('預算上限（元／時）'), { target: { value: '40' } })
  fireEvent.click(screen.getByLabelText('驗證實際步行路線（較慢）'))
  fireEvent.click(screen.getByRole('button', { name: '尋找停車資源 →' }))
  await waitFor(() => expect(fetch.mock.calls.some(([url]) => url.includes('/api/agent/query'))).toBe(true))
  const sent = JSON.parse(fetch.mock.calls.find(([url]) => url.includes('/api/agent/query'))![1].body)
  expect(sent).toMatchObject({ arrival_minutes: 60, vehicle_type: 'motorcycle', max_budget: 40, require_known_fee: true, walking_mode: 'pedestrian_route', replay_at_snapshot: false })
  await screen.findByRole('button', { name: '放寬條件，等待確認' })
  const count = fetch.mock.calls.length
  fireEvent.click(screen.getByRole('button', { name: '放寬條件，等待確認' }))
  expect(fetch.mock.calls.length).toBe(count)
  expect(screen.getByLabelText('預算上限（元／時）')).toHaveValue(null)
})

test('describes refresh failure and rate suppression without claiming freshness', () => {
  expect(describeRefresh(['refresh_failed'])).toContain('不會把舊資料宣稱為即時')
  expect(describeRefresh(['refresh_suppressed'])).toContain('未送出額外來源請求')
})

test('opens Walk Me Through presenter tour and navigates steps', () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('offline')))
  render(<App />)
  fireEvent.click(screen.getByRole('button', { name: '🎯 報告導覽模式' }))
  expect(screen.getByRole('dialog', { name: '報告導覽模式' })).toBeInTheDocument()
  expect(screen.getByText('1. 自然語言指令與 Generative UI')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: '下一步 →' }))
  expect(screen.getByText('2. 領域條件控制與研究開關')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: '← 上一步' }))
  expect(screen.getByText('1. 自然語言指令與 Generative UI')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: '結束導覽' }))
  expect(screen.queryByRole('dialog', { name: '報告導覽模式' })).not.toBeInTheDocument()
})

test('submits natural language command, syncs form fields, and renders Generative UI blocks', async () => {
  const nlResponse = {
    status: 'ok',
    mode: 'OFFLINE_SNAPSHOT_REPLAY',
    replay_disclaimer: null,
    recommendations: [
      {
        entity_key: 'roadside:S1',
        display_name: '市政路段 A',
        source_type: 'roadside',
        latitude: 24.162,
        longitude: 120.647,
        distance_km: 0.25,
        rank_score: 0.91,
        rank_explanation: { distance: '0.25 km' },
        observed_at: '2026-12-05T05:00:00+00:00',
        source_freshness: 'UNVERIFIED',
        availability_evidence_class: 'Observed',
        observed_available_spaces: 6,
        total_spaces: 10,
        fee: { value: 30, evidence_class: 'Observed', raw_text: '30元/時' },
        business_hours: { value: null, evidence_class: 'Unknown' },
        budget_constraint: 'WITHIN_BUDGET',
        quality_flags: [],
        future_availability: {
          status: 'EXPERIMENTAL',
          evidence_class: 'Estimated',
          reason: 'ok',
          predicted_available_spaces: 5,
          full_probability: 0.12,
          high_risk: false,
          target_time: '2026-12-05T05:30:00+00:00',
        },
        walking_route: null,
      },
    ],
    limitations: [],
    trace: [{ stage: 'nl_intent_parse', action: 'ok' }],
    replans: 0,
    query_id: 'abcdef0123456789',
    rejected_reasons: [],
    response_generated_at: '2026-12-05T05:00:00+00:00',
    refresh: null,
    parsed_query: {
      destination: { label: '逢甲夜市', lat: 24.179, lng: 120.6466 },
      radius_km: 1,
      max_walk_km: 0.5,
      parking_type: 'any',
      max_budget: 30,
      require_known_fee: true,
      arrival_minutes: 30,
      vehicle_type: 'motorcycle',
      space_type: 'general',
      walking_mode: 'straight_line',
      top_k: 10,
    },
    matched_signals: ['目的地：逢甲夜市', '抵達：30 分鐘後（研究預測）', '車種：機車'],
    ui_blocks: [
      {
        type: 'executive_summary',
        title: 'Agent 任務解析與結論摘要',
        summary: '篩選出 1 個候選，首選為「市政路段 A」。',
        chips: ['目的地：逢甲夜市', '車種：機車'],
        status: 'ok',
        mode: 'OFFLINE_SNAPSHOT_REPLAY',
      },
      {
        type: 'risk_comparison_chart',
        title: 'Top 候選滿位風險比較（動態視覺化）',
        metric: 'full_probability',
        items: [{ entity_key: 'roadside:S1', display_name: '市政路段 A', value: 12, label: '12.0%', high_risk: false, distance_km: 0.25 }],
      },
    ],
  }
  const fetch = vi.fn().mockImplementation((url: string) =>
    url.includes('/api/agent/nl-query')
      ? Promise.resolve({ ok: true, json: async () => nlResponse })
      : Promise.reject(new Error('offline')),
  )
  vi.stubGlobal('fetch', fetch)
  render(<App />)
  fireEvent.change(screen.getByLabelText('自然語言停車指令'), { target: { value: '30 分鐘後騎機車去逢甲夜市，預算 30 元' } })
  fireEvent.click(screen.getByRole('button', { name: '執行 Agent 指令' }))
  await waitFor(() => expect(fetch.mock.calls.some(([url]) => url.includes('/api/agent/nl-query'))).toBe(true))
  await screen.findByText('篩選出 1 個候選，首選為「市政路段 A」。')
  expect(screen.getByText('Top 候選滿位風險比較（動態視覺化）')).toBeInTheDocument()
  expect(screen.getByText('12.0%')).toBeInTheDocument()
  expect(screen.getByText('剩 6 格')).toBeInTheDocument()
  expect(screen.getAllByText('30元/時').length).toBeGreaterThanOrEqual(1)
  expect(screen.getByText('滿位 12%')).toBeInTheDocument()
  expect(screen.getByLabelText('車種')).toHaveValue('motorcycle')
  expect(screen.getByLabelText('預計抵達')).toHaveValue('30')
  expect(screen.getByLabelText('預算上限（元／時）')).toHaveValue(30)
})

test('captures Chinese voice input via Web Speech API and auto-submits NL query', async () => {
  const instances: MockSpeechRecognition[] = []
  const startMock = vi.fn()
  const stopMock = vi.fn()

  class MockSpeechRecognition {
    lang = ''
    interimResults = false
    continuous = false
    onresult: ((event: unknown) => void) | null = null
    onerror: ((event: unknown) => void) | null = null
    onend: (() => void) | null = null
    constructor() {
      instances.push(this)
    }
    start = startMock
    stop = stopMock
    abort = vi.fn()
  }

  Object.defineProperty(window, 'webkitSpeechRecognition', {
    configurable: true,
    writable: true,
    value: MockSpeechRecognition,
  })

  const fetch = vi.fn().mockImplementation((url: string) =>
    url.includes('/api/agent/nl-query')
      ? Promise.resolve({
          ok: true,
          json: async () => ({
            status: 'ok',
            mode: 'OFFLINE_SNAPSHOT_REPLAY',
            replay_disclaimer: null,
            recommendations: [],
            limitations: [],
            trace: [{ stage: 'nl_intent_parse' }],
            replans: 0,
            query_id: '1122334455667788',
            rejected_reasons: [],
            response_generated_at: '2026-12-05T05:00:00+00:00',
            refresh: null,
            ui_blocks: [],
          }),
        })
      : Promise.reject(new Error('offline')),
  )
  vi.stubGlobal('fetch', fetch)

  try {
    render(<App />)
    fireEvent.click(screen.getByRole('button', { name: '語音輸入' }))
    expect(startMock).toHaveBeenCalledTimes(1)
    expect(instances[0]?.lang).toBe('zh-TW')

    instances[0]?.onresult?.({
      results: [{ isFinal: true, length: 1, 0: { transcript: '30 分鐘後到台中市政府停車' } }],
    })

    await waitFor(() => expect(fetch.mock.calls.some(([url]) => url.includes('/api/agent/nl-query'))).toBe(true))
    expect(screen.getByLabelText('自然語言停車指令')).toHaveValue('30 分鐘後到台中市政府停車')
    expect(stopMock).toHaveBeenCalled()
  } finally {
    delete (window as unknown as { webkitSpeechRecognition?: unknown }).webkitSpeechRecognition
  }
})

test('auto-enables fixed snapshot replay when backend operations report fixed_snapshot mode', async () => {
  const fetch = vi.fn().mockImplementation((url: string) =>
    url.includes('/api/operations/status')
      ? Promise.resolve({
          ok: true,
          json: async () => ({
            generated_at: '2026-12-13T10:00:00+00:00',
            sources: {},
            failed_capture_events: 0,
            limitations: [],
            operations: {
              bind_policy: 'public',
              data_mode: 'fixed_snapshot',
              prediction: { status: 'EXPERIMENTAL' },
              database_integrity: 'ok',
              database_bytes: 1024,
              database_wal_bytes: 0,
              database_storage_bytes: 1024,
              sqlite_journal_mode: 'wal',
              latest_backup: null,
              disk_free_bytes: 1024,
              disk_total_bytes: 2048,
              disk_free_percent: 50,
              service_health: 'HEALTHY',
            },
          }),
        })
      : Promise.reject(new Error('offline')),
  )
  vi.stubGlobal('fetch', fetch)
  render(<App />)
  const checkbox = screen.getByLabelText('離線快照重播展示') as HTMLInputElement
  await waitFor(() => expect(checkbox.checked).toBe(true))
})

function makeCandidate(overrides: Record<string, unknown>) {
  return {
    entity_key: 'roadside:S1',
    display_name: '路段 S1',
    source_type: 'roadside',
    latitude: 24.15,
    longitude: 120.68,
    distance_km: 0.2,
    rank_score: 0.9,
    rank_explanation: { proximity_component: 0.6 },
    observed_at: '2026-12-05T05:00:00+00:00',
    source_freshness: 'UNVERIFIED',
    availability_evidence_class: 'Observed',
    observed_available_spaces: 2,
    total_spaces: 10,
    fee: { value: 20, evidence_class: 'Estimated', raw_text: '20元/時' },
    business_hours: { value: '08:00–20:00', evidence_class: 'Observed' },
    budget_constraint: 'WITHIN_BUDGET',
    quality_flags: [],
    future_availability: { status: 'DISABLED', evidence_class: 'Unknown', reason: 'now' },
    walking_route: null,
    ...overrides,
  }
}

test('one-tap parking queries immediately when geolocation succeeds and asks single question when denied', async () => {
  const fetch = vi.fn().mockImplementation((url: string) =>
    url.includes('/api/agent/query')
      ? Promise.resolve({
          ok: true,
          json: async () => ({
            status: 'ok',
            mode: 'CURRENT_DATA_CHECK',
            replay_disclaimer: null,
            recommendations: [makeCandidate({})],
            limitations: [],
            trace: [],
            replans: 0,
            query_id: 'aaaa111122223333',
            rejected_reasons: [],
            response_generated_at: '2026-12-05T05:00:00+00:00',
            refresh: null,
            agent_summary: '已選出首選「路段 S1」。',
          }),
        })
      : Promise.reject(new Error('offline')),
  )
  vi.stubGlobal('fetch', fetch)

  const getCurrentPosition = vi.fn((success: PositionCallback) => {
    success({ coords: { latitude: 24.1497, longitude: 120.6848 } } as GeolocationPosition)
  })
  Object.defineProperty(navigator, 'geolocation', { configurable: true, value: { getCurrentPosition } })

  render(<App />)
  fireEvent.click(screen.getByRole('button', { name: '📍 一鍵找附近車位' }))
  await waitFor(() => expect(fetch.mock.calls.some(([url]) => url.includes('/api/agent/query'))).toBe(true))
  const sent = JSON.parse(fetch.mock.calls.find(([url]) => url.includes('/api/agent/query'))![1].body)
  expect(sent).toMatchObject({
    destination: { label: '目前位置', lat: 24.1497, lng: 120.6848 },
    arrival_minutes: 0,
    require_available_now: true,
    excluded_entity_keys: [],
  })

  cleanup()
  const fetchDenied = vi.fn().mockRejectedValue(new Error('offline'))
  vi.stubGlobal('fetch', fetchDenied)
  const deniedGeo = vi.fn((_success: PositionCallback, error: PositionErrorCallback) => {
    error({ code: 1, message: 'denied' } as GeolocationPositionError)
  })
  Object.defineProperty(navigator, 'geolocation', { configurable: true, value: { getCurrentPosition: deniedGeo } })

  render(<App />)
  fireEvent.click(screen.getByRole('button', { name: '📍 一鍵找附近車位' }))
  await screen.findByText('無法取得目前定位，請問要在哪裡附近找車位？')
  expect(fetchDenied.mock.calls.some(([url]) => url.includes('/api/agent/query'))).toBe(false)
})

test('report full replans with excluded_entity_keys while preserving original constraints', async () => {
  const fetch = vi.fn().mockImplementation((_url: string, init?: RequestInit) => {
    if (_url.includes('/api/agent/query')) {
      const body = JSON.parse(String(init?.body ?? '{}'))
      const excluded: string[] = body.excluded_entity_keys ?? []
      const rec = excluded.includes('roadside:S1')
        ? makeCandidate({ entity_key: 'roadside:S2', display_name: '路段 S2', distance_km: 0.35 })
        : makeCandidate({ entity_key: 'roadside:S1', display_name: '路段 S1', distance_km: 0.20 })
      return Promise.resolve({
        ok: true,
        json: async () => ({
          status: 'ok',
          mode: 'CURRENT_DATA_CHECK',
          replay_disclaimer: null,
          recommendations: [rec],
          limitations: [],
          trace: [],
          replans: 0,
          query_id: excluded.length ? 'bbbb111122223333' : 'aaaa111122223333',
          rejected_reasons: [],
          response_generated_at: '2026-12-05T05:00:00+00:00',
          refresh: null,
          excluded_entity_keys: excluded,
          agent_summary: excluded.length ? '已排除 1 處已滿路段並保留原條件，改推「路段 S2」。' : '已選出首選「路段 S1」。',
        }),
      })
    }
    return Promise.reject(new Error('offline'))
  })
  vi.stubGlobal('fetch', fetch)

  render(<App />)
  fireEvent.change(screen.getByLabelText('預算上限（元／時）'), { target: { value: '30' } })
  fireEvent.change(screen.getByLabelText('車格需求'), { target: { value: 'accessible' } })
  fireEvent.click(screen.getByRole('button', { name: '尋找停車資源 →' }))
  await screen.findByText('已選出首選「路段 S1」。')

  fireEvent.click(screen.getByRole('button', { name: '🔄 這裡滿了，換下一個' }))
  await screen.findByText('已排除 1 處已滿路段並保留原條件，改推「路段 S2」。')
  const queryCalls = fetch.mock.calls.filter(([url]) => url.includes('/api/agent/query'))
  const secondBody = JSON.parse(queryCalls[1][1].body)
  expect(secondBody).toMatchObject({
    max_budget: 30,
    space_type: 'accessible',
    excluded_entity_keys: ['roadside:S1'],
    replan_reason: 'user_reported_full',
  })
  expect(screen.getByText('1 次回報已滿')).toBeInTheDocument()
})

test('single-click followup option updates only one constraint and preserves others', async () => {
  const fetch = vi.fn().mockImplementation((_url: string, init?: RequestInit) => {
    if (_url.includes('/api/agent/query')) {
      const body = JSON.parse(String(init?.body ?? '{}'))
      if (body.parking_type === 'roadside') {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            status: 'no_candidates',
            mode: 'CURRENT_DATA_CHECK',
            replay_disclaimer: null,
            recommendations: [],
            limitations: [],
            trace: [],
            replans: 0,
            query_id: 'cccc111122223333',
            rejected_reasons: [],
            response_generated_at: '2026-12-05T05:00:00+00:00',
            refresh: null,
            followup_question: {
              kind: 'no_candidates_recovery',
              question: '1.0 公里內沒有符合條件的路邊車位，要改看路外停車場嗎？',
              options: [{ id: 'allow_offstreet', label: '改看路外停車場', patch: { parking_type: 'any' } }],
            },
          }),
        })
      }
      return Promise.resolve({
        ok: true,
        json: async () => ({
          status: 'ok',
          mode: 'CURRENT_DATA_CHECK',
          replay_disclaimer: null,
          recommendations: [makeCandidate({ entity_key: 'offstreet:P1', display_name: '高鐵停車場', source_type: 'offstreet', observed_available_spaces: null })],
          limitations: [],
          trace: [],
          replans: 0,
          query_id: 'dddd111122223333',
          rejected_reasons: [],
          response_generated_at: '2026-12-05T05:00:00+00:00',
          refresh: null,
        }),
      })
    }
    return Promise.reject(new Error('offline'))
  })
  vi.stubGlobal('fetch', fetch)

  render(<App />)
  fireEvent.change(screen.getByLabelText('停車類型'), { target: { value: 'roadside' } })
  fireEvent.change(screen.getByLabelText('預算上限（元／時）'), { target: { value: '40' } })
  fireEvent.click(screen.getByRole('button', { name: '尋找停車資源 →' }))

  await screen.findByRole('button', { name: '改看路外停車場' })
  fireEvent.click(screen.getByRole('button', { name: '改看路外停車場' }))
  await screen.findByRole('button', { name: /高鐵停車場/ })

  const queryCalls = fetch.mock.calls.filter(([url]) => url.includes('/api/agent/query'))
  const retryBody = JSON.parse(queryCalls[1][1].body)
  expect(retryBody).toMatchObject({ parking_type: 'any', max_budget: 40, radius_km: 1 })
})

test('implicit feedback ignores auto-selected top1, learns more_spaces after 3 manual alt clicks, and clears cleanly', async () => {
  const nearFew = makeCandidate({ entity_key: 'roadside:NEAR', display_name: '近距少位路段', distance_km: 0.15, observed_available_spaces: 1 })
  const farMany = makeCandidate({ entity_key: 'roadside:MANY', display_name: '稍遠多位路段', distance_km: 0.45, observed_available_spaces: 12 })

  const fetch = vi.fn().mockImplementation((url: string) =>
    url.includes('/api/agent/query')
      ? Promise.resolve({
          ok: true,
          json: async () => ({
            status: 'ok',
            mode: 'CURRENT_DATA_CHECK',
            replay_disclaimer: null,
            recommendations: [nearFew, farMany],
            limitations: [],
            trace: [],
            replans: 0,
            query_id: 'eeee111122223333',
            rejected_reasons: [],
            response_generated_at: '2026-12-05T05:00:00+00:00',
            refresh: null,
          }),
        })
      : Promise.reject(new Error('offline')),
  )
  vi.stubGlobal('fetch', fetch)

  render(<App />)
  for (let i = 0; i < 3; i += 1) {
    fireEvent.click(screen.getByRole('button', { name: '尋找停車資源 →' }))
    await screen.findByRole('button', { name: /稍遠多位路段/ })
    // Auto-select must NOT record any alternative switch yet
    if (i === 0) {
      expect(screen.getByText('0 次跳過首選')).toBeInTheDocument()
    }
    fireEvent.click(screen.getByRole('button', { name: /稍遠多位路段/ }))
  }

  expect(screen.getByText('3 次跳過首選')).toBeInTheDocument()
  expect(screen.getByText(/目前排序：偏好空位多／低風險/)).toBeInTheDocument()

  // Next query should transmit preference_bias: 'more_spaces'
  fireEvent.click(screen.getByRole('button', { name: '尋找停車資源 →' }))
  await waitFor(() => {
    const queryCalls = fetch.mock.calls.filter(([url]) => url.includes('/api/agent/query'))
    expect(queryCalls.length).toBeGreaterThanOrEqual(4)
  })
  const fourthBody = JSON.parse(fetch.mock.calls.filter(([url]) => url.includes('/api/agent/query'))[3][1].body)
  expect(fourthBody.preference_bias).toBe('more_spaces')

  // Clear resets inferred bias back to balanced
  fireEvent.click(screen.getByRole('button', { name: '清除紀錄' }))
  await waitFor(() => expect(screen.getByText(/目前排序：均衡預設/)).toBeInTheDocument())
})
