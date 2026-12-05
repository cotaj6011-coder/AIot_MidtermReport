import { render, screen } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import App, { describeRefresh } from './App'

vi.mock('react-leaflet', () => ({
  MapContainer: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  TileLayer: () => null, Circle: () => null, CircleMarker: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  Popup: ({ children }: { children: React.ReactNode }) => <div>{children}</div>, useMap: () => ({ flyTo: vi.fn() }),
}))

test('renders evidence and safety labels', () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('offline')))
  render(<App />)
  expect(screen.getByText('預測停用 · 僅呈現觀測資訊')).toBeInTheDocument()
  expect(screen.getByText(/Haversine 直線距離/)).toBeInTheDocument()
  expect(screen.getByText('離線快照重播展示')).toBeInTheDocument()
})

test('describes refresh failure and rate suppression without claiming freshness', () => {
  expect(describeRefresh(['refresh_failed'])).toContain('不會把舊資料宣稱為即時')
  expect(describeRefresh(['refresh_suppressed'])).toContain('未送出額外來源請求')
})
