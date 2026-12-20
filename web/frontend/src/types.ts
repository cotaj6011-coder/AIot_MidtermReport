export type Destination = { label: string; lat: number; lng: number }

export type PreferenceBias = 'balanced' | 'closer' | 'more_spaces'

export type FollowupOption = {
  id: string
  label: string
  patch: Record<string, unknown>
}

export type FollowupQuestion = {
  kind: 'no_candidates_recovery' | 'arrival_time_check' | 'destination_clarification'
  question: string
  options: FollowupOption[]
}

export type Candidate = {
  entity_key: string
  display_name: string
  source_type: 'roadside' | 'offstreet'
  latitude: number
  longitude: number
  distance_km: number
  rank_score: number
  rank_explanation: Record<string, string | number>
  observed_at: string
  source_freshness: string
  availability_evidence_class: 'Observed' | 'Unknown'
  observed_available_spaces: number | null
  observed_occupied_spaces?: number
  observed_fault_spaces?: number
  observed_status_signal?: { value: string | null; evidence_class: 'Observed'; meaning: string }
  total_spaces: number | null
  fee: { value: number | null; evidence_class: string; raw_text?: string; source?: string }
  business_hours: { value: string | null; evidence_class: string }
  budget_constraint: string
  quality_flags: string[]
  future_availability: { status: string; evidence_class: string; reason: string; predicted_available_spaces?: number; full_probability?: number; high_risk?: boolean; target_time?: string }
  walking_route?: { distance_km: number; duration_minutes: number; provider: string } | null
}

export type AgentResponse = {
  status: string
  mode: 'CURRENT_DATA_CHECK' | 'OFFLINE_SNAPSHOT_REPLAY'
  replay_disclaimer: string | null
  recommendations: Candidate[]
  limitations: string[]
  trace: Record<string, unknown>[]
  replans: number
  query_id: string
  rejected_reasons: { scope: string; reason: string }[]
  response_generated_at: string
  refresh: RefreshResponse | null
  review_action?: { action: string; instruction: string } | null
  agent_summary?: string
  followup_question?: FollowupQuestion | null
  excluded_entity_keys?: string[]
  preference_bias?: PreferenceBias
}

export type RefreshSource = {
  source: string
  fresh: boolean
  captured_at: string | null
  source_updated_at: string | null
  source_freshness: 'VERIFIED' | 'UNVERIFIED'
  capture_age_minutes: number | null
  action: string
  reason?: string
  network_request: boolean
  content_changed?: boolean
}

export type RefreshResponse = {
  requested_at: string
  force_requested: boolean
  sources: Record<string, RefreshSource>
}

export type QualityResponse = {
  generated_at: string
  sources: Record<string, {
    latest_record_count: number
    latest_observed_at: string
    capture_age_minutes: number
    capture_freshness: string
    source_freshness: string
    successful_events: number
    duplicate_events: number
    source_timestamp_available: boolean
    latest_source_updated_at: string | null
    observations: number
    unchanged_observations: number
    consecutive_failures: number
    last_error: string | null
    capture_gap_minutes: number | null
    expected_interval_minutes: number
    missing_capture_intervals: number | null
    gap_status: 'ON_SCHEDULE' | 'GAP_DETECTED'
  }>
  failed_capture_events: number
  limitations: string[]
  operations: {
    bind_policy: string
    data_mode: string
    prediction: { status: string }
    database_integrity: string
    database_bytes: number
    database_wal_bytes: number
    database_storage_bytes: number
    sqlite_journal_mode: string
    latest_backup: string | null
    disk_free_bytes: number
    disk_total_bytes: number
    disk_free_percent: number
    service_health: 'HEALTHY' | 'NOT_EVALUATED_BY_OFFLINE_MONITOR'
  }
}

export type ParsedNLQuery = {
  destination: Destination
  radius_km: number
  max_walk_km: number
  parking_type: 'any' | 'roadside' | 'offstreet'
  max_budget: number | null
  require_known_fee: boolean
  arrival_minutes: number
  vehicle_type: 'car' | 'motorcycle'
  space_type: 'general' | 'accessible' | 'family' | 'electric'
  walking_mode: 'straight_line' | 'pedestrian_route'
  top_k: number
}

export type UIBlock =
  | {
      type: 'executive_summary'
      title: string
      summary: string
      chips: string[]
      status: string
      mode: string
    }
  | {
      type: 'execution_timeline'
      title: string
      steps: { label: string; detail: string; status: 'pass' | 'warn' | 'reject' }[]
    }
  | {
      type: 'risk_comparison_chart'
      title: string
      metric: 'full_probability' | 'observed_available_spaces'
      items: {
        entity_key: string
        display_name: string
        value: number
        label: string
        high_risk: boolean
        distance_km: number
      }[]
    }
  | {
      type: 'fee_walk_matrix'
      title: string
      items: {
        entity_key: string
        display_name: string
        source_type: 'roadside' | 'offstreet'
        fee_text: string
        fee_evidence: string
        distance_text: string
        rank_score: number
        risk_text: string
      }[]
    }
  | {
      type: 'hitl_recovery'
      title: string
      instruction: string
      reasons: { scope: string; reason: string }[]
      options?: FollowupOption[]
    }

export type NLAgentResponse = AgentResponse & {
  parsed_query?: ParsedNLQuery
  matched_signals?: string[]
  ui_blocks?: UIBlock[]
}
