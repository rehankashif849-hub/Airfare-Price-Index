export type SourceScope = 'real_combined' | 'live_api' | 'csv' | 'synthetic';
export type CleaningScope = SourceScope | 'all';
export type OutlierFilterMode = 'none' | 'iqr' | 'mad';
export type CabinClass = 'economy' | 'premium_economy' | 'business' | 'first';

export interface RouteItem {
  id: number;
  route_code: string;
  origin_airport: string;
  destination_airport: string;
  origin_city: string;
  destination_city: string;
  is_active: boolean;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface IgnavCollectPayload {
  origin_airport: string;
  destination_airport: string;
  departure_date: string;
  passengers: number;
  cabin_class: CabinClass;
  market: string;
}

export interface CollectionSummary {
  attempt_id: number;
  source_name: string;
  source_type: string;
  route_code: string;
  travel_date: string | null;
  status: string;
  http_status: number | null;
  error_code: string | null;
  error_message: string | null;
  offers_found: number;
  observations_saved: number;
  duplicates_skipped: number;
  invalid_skipped: number;
  observed_at_utc: string | null;
  freshness_note: string;
  started_at: string;
  completed_at: string;
}

export interface CollectionAttempt {
  id: number;
  data_source_id: number;
  route_id: number | null;
  origin_airport: string | null;
  destination_airport: string | null;
  travel_date: string | null;
  passengers: number;
  cabin_class: string;
  market: string | null;
  status: string;
  http_status: number | null;
  error_code: string | null;
  error_message: string | null;
  offers_found: number;
  observations_saved: number;
  duplicates_skipped: number;
  invalid_skipped: number;
  observed_at_utc: string | null;
  started_at: string;
  completed_at: string;
}

export interface MonthlyIndexPoint {
  period: string;
  observations_count: number;
  routes_covered: number;
  mean_fare: number;
  arithmetic_mean_index: number | null;
  jevons_index: number | null;
  matched_routes_count: number;
}

export interface RouteIndexBreakdown {
  route_code: string;
  origin_city: string | null;
  destination_city: string | null;
  base_observations: number;
  comparison_observations: number;
  base_mean_fare: number | null;
  comparison_mean_fare: number | null;
  price_relative: number | null;
  route_index: number | null;
  percentage_change: number | null;
  contribution_pct_points: number | null;
  matched: boolean;
}

export interface IndexCalculationResult {
  calculation_id: number | null;
  source_scope: SourceScope;
  is_synthetic_benchmark: boolean;
  available_periods: string[];
  base_period: string | null;
  comparison_period: string | null;
  outlier_filter_mode: OutlierFilterMode;
  arithmetic_mean_index: number | null;
  jevons_index: number | null;
  base_mean_fare: number | null;
  comparison_mean_fare: number | null;
  percentage_change_mean: number | null;
  percentage_change_jevons: number | null;
  matched_routes_count: number;
  unmatched_base_routes: string[];
  unmatched_comparison_routes: string[];
  total_base_observations: number;
  total_comparison_observations: number;
  sufficient_data: boolean;
  limitations_notes: string[];
  route_breakdown: RouteIndexBreakdown[];
  monthly_trend: MonthlyIndexPoint[];
  calculated_at: string;
}

export interface DashboardOverview {
  source_scope: SourceScope;
  is_synthetic_benchmark: boolean;
  ignav_api_configured: boolean;
  ignav_market: string;
  overall_arithmetic_index: number | null;
  overall_jevons_index: number | null;
  base_period: string | null;
  comparison_period: string | null;
  average_airfare: number | null;
  total_observations: number;
  real_observations_count: number;
  ignav_observations_count: number;
  csv_observations_count: number;
  synthetic_observations_count: number;
  routes_covered: number;
  active_routes_count: number;
  collection_status_summary: Record<string, number>;
  monthly_trends: MonthlyIndexPoint[];
  recent_activity: Array<{
    id: number;
    route: string;
    travel_date: string | null;
    status: string;
    offers_found: number;
    observations_saved: number;
    error_code: string | null;
    completed_at: string;
  }>;
  status_notes: string[];
}

export interface RouteSummaryStat {
  route_code: string;
  origin_city: string | null;
  destination_city: string | null;
  observations_count: number;
  average_fare: number;
  min_fare: number;
  max_fare: number;
}

export interface AirlineStat {
  airline: string;
  observations_count: number;
  average_fare: number;
  min_fare: number;
  max_fare: number;
}

export interface RouteTrendPoint {
  period: string;
  observations_count: number;
  average_fare: number;
  min_fare: number;
  max_fare: number;
}

export interface RouteAnalysisResult {
  source_scope: SourceScope;
  is_synthetic_benchmark: boolean;
  selected_route: string | null;
  available_routes: string[];
  route_summaries: RouteSummaryStat[];
  airline_comparison: AirlineStat[];
  route_trend: RouteTrendPoint[];
  observations_count: number;
  recent_observations: Array<Record<string, unknown>>;
}

export interface ExcludedObservationItem {
  observation_id: number;
  route_code: string;
  airline: string | null;
  travel_date: string;
  fare_amount: number;
  currency: string;
  source_type: string;
  is_synthetic: boolean;
  validity_status: string;
  exclusion_reason: string;
}

export interface CleaningRunRecord {
  id: number;
  source_scope: string;
  total_checked: number;
  valid_count: number;
  invalid_count: number;
  missing_value_count: number;
  duplicate_count: number;
  outlier_iqr_count: number;
  outlier_mad_count: number;
  iqr_lower_bound: number | null;
  iqr_upper_bound: number | null;
  mad_median: number | null;
  mad_value: number | null;
  mad_lower_bound: number | null;
  mad_upper_bound: number | null;
  exclusion_breakdown: Record<string, number>;
  excluded_samples: ExcludedObservationItem[];
  run_notes: string | null;
  executed_at: string;
}

export interface DataQualitySummary {
  source_scope: string;
  total_observations: number;
  valid_observations: number;
  invalid_observations: number;
  missing_value_observations: number;
  duplicate_observations: number;
  outlier_iqr_observations: number;
  outlier_mad_observations: number;
  latest_run: CleaningRunRecord | null;
  cleaning_history: CleaningRunRecord[];
  excluded_observations: ExcludedObservationItem[];
}

export interface OutlierSensitivityModeResult {
  mode: string;
  label: string;
  observations_used: number;
  excluded_outliers_count: number;
  arithmetic_mean_index: number | null;
  jevons_index: number | null;
  base_mean_fare: number | null;
  comparison_mean_fare: number | null;
}

export interface OutlierSensitivityResult {
  source_scope: SourceScope;
  is_synthetic_benchmark: boolean;
  base_period: string | null;
  comparison_period: string | null;
  iqr_lower_bound: number | null;
  iqr_upper_bound: number | null;
  mad_median: number | null;
  mad_value: number | null;
  mad_lower_bound: number | null;
  mad_upper_bound: number | null;
  iqr_outliers_count: number;
  mad_outliers_count: number;
  comparisons: OutlierSensitivityModeResult[];
  excluded_iqr_samples: Array<Record<string, unknown>>;
  excluded_mad_samples: Array<Record<string, unknown>>;
  notes: string[];
}
