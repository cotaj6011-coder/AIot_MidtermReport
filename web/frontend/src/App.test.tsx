import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import App, { describeRefresh } from './App'

vi.mock('react-leaflet', () => ({
  MapContainer: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  TileLayer: () => null, Circle: () => null, CircleMarker: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  Popup: ({ children }: { children: React.ReactNode }) => <div>{children}</div>, useMap: () => ({ flyTo: vi.fn() }),
}))
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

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
