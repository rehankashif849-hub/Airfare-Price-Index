import type {
  CleaningRunRecord,
  CleaningScope,
  CollectionAttempt,
  CollectionSummary,
  DashboardOverview,
  DataQualitySummary,
  IgnavCollectPayload,
  IndexCalculationResult,
  OutlierFilterMode,
  OutlierSensitivityResult,
  RouteAnalysisResult,
  RouteItem,
  SourceScope,
} from '../types/api';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api';

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(init?.headers || {}),
    },
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const errData = await res.json();
      if (typeof errData?.detail === 'string') {
        message = errData.detail;
      } else if (errData?.detail?.message) {
        message = errData.detail.message;
      }
    } catch {
      // ignore non-json error body
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getDashboardOverview(sourceScope: SourceScope): Promise<DashboardOverview> {
    return requestJson<DashboardOverview>(`/dashboard/overview?source_scope=${sourceScope}`);
  },

  listRoutes(activeOnly = false): Promise<RouteItem[]> {
    return requestJson<RouteItem[]>(`/routes?active_only=${activeOnly}`);
  },

  createRoute(payload: {
    origin_airport: string;
    destination_airport: string;
    origin_city?: string;
    destination_city?: string;
    notes?: string;
  }): Promise<RouteItem> {
    return requestJson<RouteItem>('/routes', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  updateRoute(
    routeId: number,
    payload: { origin_city?: string; destination_city?: string; is_active?: boolean; notes?: string }
  ): Promise<RouteItem> {
    return requestJson<RouteItem>(`/routes/${routeId}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  },

  toggleRouteActive(routeId: number, activate: boolean): Promise<RouteItem> {
    return requestJson<RouteItem>(`/routes/${routeId}/${activate ? 'activate' : 'deactivate'}`, {
      method: 'PATCH',
    });
  },

  collectIgnav(payload: IgnavCollectPayload): Promise<CollectionSummary> {
    return requestJson<CollectionSummary>('/collect/ignav', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  uploadCsv(file: File): Promise<CollectionSummary> {
    const formData = new FormData();
    formData.append('file', file);
    return requestJson<CollectionSummary>('/collect/csv', {
      method: 'POST',
      body: formData,
    });
  },

  generateSynthetic(payload: {
    base_month: string;
    months_count: number;
    observations_per_route_month: number;
    include_injected_anomalies: boolean;
  }): Promise<CollectionSummary> {
    return requestJson<CollectionSummary>('/collect/synthetic', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  clearSynthetic(): Promise<{ deleted_synthetic_observations: number }> {
    return requestJson('/collect/synthetic', { method: 'DELETE' });
  },

  listAttempts(limit = 20): Promise<CollectionAttempt[]> {
    return requestJson<CollectionAttempt[]>(`/collect/attempts?limit=${limit}`);
  },

  calculateIndex(params: {
    source_scope: SourceScope;
    base_period?: string;
    comparison_period?: string;
    outlier_filter_mode?: OutlierFilterMode;
    save_record?: boolean;
  }): Promise<IndexCalculationResult> {
    return requestJson<IndexCalculationResult>('/analytics/index', {
      method: 'POST',
      body: JSON.stringify({
        source_scope: params.source_scope,
        base_period: params.base_period || null,
        comparison_period: params.comparison_period || null,
        outlier_filter_mode: params.outlier_filter_mode || 'none',
        save_record: params.save_record ?? true,
      }),
    });
  },

  getRouteAnalysis(sourceScope: SourceScope, routeCode?: string): Promise<RouteAnalysisResult> {
    const q = new URLSearchParams({ source_scope: sourceScope });
    if (routeCode) q.set('route_code', routeCode);
    return requestJson<RouteAnalysisResult>(`/analytics/routes?${q.toString()}`);
  },

  runCleaning(payload: {
    source_scope: CleaningScope;
    expected_currency?: string;
    iqr_multiplier?: number;
    mad_z_threshold?: number;
  }): Promise<CleaningRunRecord> {
    return requestJson<CleaningRunRecord>('/cleaning/run', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  getDataQuality(sourceScope: CleaningScope): Promise<DataQualitySummary> {
    return requestJson<DataQualitySummary>(`/cleaning/quality?source_scope=${sourceScope}`);
  },

  getOutlierSensitivity(
    sourceScope: SourceScope,
    basePeriod?: string,
    comparisonPeriod?: string
  ): Promise<OutlierSensitivityResult> {
    const q = new URLSearchParams({ source_scope: sourceScope });
    if (basePeriod) q.set('base_period', basePeriod);
    if (comparisonPeriod) q.set('comparison_period', comparisonPeriod);
    return requestJson<OutlierSensitivityResult>(`/analytics/outlier-sensitivity?${q.toString()}`);
  },
};
