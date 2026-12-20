import type { Candidate, PreferenceBias } from '../types'

export const FEEDBACK_STORAGE_KEY = 'parklens_implicit_feedback_v1'
const MAX_EVENTS = 100

export type FeedbackEventType =
  | 'impression'
  | 'accept_top1'
  | 'choose_alternative'
  | 'report_full_replan'
  | 'quick_requery'

export type TradeoffTrait = 'closer' | 'more_spaces'

export type FeedbackEvent = {
  id: string
  impressionId: string
  type: FeedbackEventType
  rankPosition?: number
  chosenTrait?: TradeoffTrait | null
  source: 'user' | 'simulation'
  createdAt: string
}

export type FeedbackState = {
  enabled: boolean
  events: FeedbackEvent[]
}

export type SatisfactionSummary = {
  impressions: number
  top1Accepts: number
  alternativeSwitches: number
  replanFullCount: number
  quickRequeries: number
  effectiveDecisions: number
  top1AcceptanceRate: number | null
  alternativeSwitchRate: number | null
  replanFullRate: number | null
  meaningfulChoiceCount: number
  closerVotes: number
  moreSpacesVotes: number
  inferredBias: PreferenceBias
  hasSimulatedEvents: boolean
}

export function defaultFeedbackState(): FeedbackState {
  return { enabled: true, events: [] }
}

export function loadFeedbackState(): FeedbackState {
  try {
    const raw = window.localStorage.getItem(FEEDBACK_STORAGE_KEY)
    if (!raw) return defaultFeedbackState()
    const parsed = JSON.parse(raw) as Partial<FeedbackState>
    const events = Array.isArray(parsed.events) ? parsed.events.slice(-MAX_EVENTS) : []
    return {
      enabled: typeof parsed.enabled === 'boolean' ? parsed.enabled : true,
      events,
    }
  } catch {
    return defaultFeedbackState()
  }
}

export function saveFeedbackState(state: FeedbackState): FeedbackState {
  const trimmed: FeedbackState = {
    enabled: state.enabled,
    events: state.events.slice(-MAX_EVENTS),
  }
  try {
    window.localStorage.setItem(FEEDBACK_STORAGE_KEY, JSON.stringify(trimmed))
  } catch {
    // Ignore storage quota or sandbox restrictions.
  }
  return trimmed
}

export function clearFeedbackState(keepEnabled = true): FeedbackState {
  const next: FeedbackState = { enabled: keepEnabled, events: [] }
  return saveFeedbackState(next)
}

function candidateDistanceKm(candidate: Candidate): number {
  return candidate.walking_route?.distance_km ?? candidate.distance_km
}

function candidateSafetyMetric(candidate: Candidate): number | null {
  const prob = candidate.future_availability?.full_probability
  if (typeof prob === 'number') {
    return 1 - prob
  }
  if (candidate.source_type === 'roadside' && candidate.observed_available_spaces != null) {
    return candidate.observed_available_spaces
  }
  return null
}

/**
 * Determine whether choosing `chosen` over `top1` reveals a clear distance-vs-availability/risk tradeoff.
 * Returns null if one option dominates on both dimensions or if comparison is unavailable.
 */
export function detectPairwiseTradeoff(top1: Candidate, chosen: Candidate): TradeoffTrait | null {
  if (top1.entity_key === chosen.entity_key) return null
  const top1Safety = candidateSafetyMetric(top1)
  const chosenSafety = candidateSafetyMetric(chosen)
  if (top1Safety === null || chosenSafety === null) return null

  const top1Dist = candidateDistanceKm(top1)
  const chosenDist = candidateDistanceKm(chosen)
  const distDiff = chosenDist - top1Dist
  const safetyDiff = chosenSafety - top1Safety

  if (Math.abs(distDiff) < 1e-4 || Math.abs(safetyDiff) < 1e-4) return null

  // Chosen is farther away, yet has more spaces / lower fullness risk -> prefers more spaces / safety
  if (distDiff > 0 && safetyDiff > 0) return 'more_spaces'
  // Chosen is closer, yet has fewer spaces / higher fullness risk -> prefers closer distance
  if (distDiff < 0 && safetyDiff < 0) return 'closer'
  return null
}

export function appendFeedbackEvent(
  state: FeedbackState,
  event: Omit<FeedbackEvent, 'id' | 'createdAt'>,
): FeedbackState {
  // Deduplicate accept/replan/alternative within the same impression when appropriate
  const alreadyRecordedSameChoice =
    event.type === 'choose_alternative' &&
    state.events.some(
      existing =>
        existing.impressionId === event.impressionId &&
        existing.type === 'choose_alternative' &&
        existing.rankPosition === event.rankPosition,
    )
  if (alreadyRecordedSameChoice) return state

  const nextEvent: FeedbackEvent = {
    ...event,
    id: `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`,
    createdAt: new Date().toISOString(),
  }
  return saveFeedbackState({
    ...state,
    events: [...state.events.slice(-(MAX_EVENTS - 1)), nextEvent],
  })
}

export function simulatePreferenceProfile(
  state: FeedbackState,
  trait: TradeoffTrait,
  count = 3,
): FeedbackState {
  const events = [...state.events]
  const base = Date.now()
  for (let i = 0; i < count; i += 1) {
    const impressionId = `sim-${trait}-${base}-${i}`
    events.push({
      id: `${impressionId}-imp`,
      impressionId,
      type: 'impression',
      source: 'simulation',
      createdAt: new Date().toISOString(),
    })
    events.push({
      id: `${impressionId}-choice`,
      impressionId,
      type: 'choose_alternative',
      rankPosition: 2,
      chosenTrait: trait,
      source: 'simulation',
      createdAt: new Date().toISOString(),
    })
  }
  return saveFeedbackState({ ...state, enabled: true, events })
}

export function computeSatisfactionSummary(state: FeedbackState): SatisfactionSummary {
  const impressions = state.events.filter(e => e.type === 'impression').length
  const top1Accepts = state.events.filter(e => e.type === 'accept_top1').length
  const alternativeSwitches = state.events.filter(e => e.type === 'choose_alternative').length
  const replanFullCount = state.events.filter(e => e.type === 'report_full_replan').length
  const quickRequeries = state.events.filter(e => e.type === 'quick_requery').length

  const effectiveDecisions = top1Accepts + alternativeSwitches + replanFullCount
  const rate = (n: number) => (effectiveDecisions > 0 ? Math.round((n / effectiveDecisions) * 100) : null)

  const tradeoffEvents = state.events.filter(
    e => e.type === 'choose_alternative' && (e.chosenTrait === 'closer' || e.chosenTrait === 'more_spaces'),
  )
  const recentWindow = tradeoffEvents.slice(-5)
  const closerVotes = recentWindow.filter(e => e.chosenTrait === 'closer').length
  const moreSpacesVotes = recentWindow.filter(e => e.chosenTrait === 'more_spaces').length

  let inferredBias: PreferenceBias = 'balanced'
  if (state.enabled) {
    if (closerVotes >= 3 && closerVotes > moreSpacesVotes) {
      inferredBias = 'closer'
    } else if (moreSpacesVotes >= 3 && moreSpacesVotes > closerVotes) {
      inferredBias = 'more_spaces'
    }
  }

  return {
    impressions,
    top1Accepts,
    alternativeSwitches,
    replanFullCount,
    quickRequeries,
    effectiveDecisions,
    top1AcceptanceRate: rate(top1Accepts),
    alternativeSwitchRate: rate(alternativeSwitches),
    replanFullRate: rate(replanFullCount),
    meaningfulChoiceCount: tradeoffEvents.length,
    closerVotes,
    moreSpacesVotes,
    inferredBias,
    hasSimulatedEvents: state.events.some(e => e.source === 'simulation'),
  }
}
