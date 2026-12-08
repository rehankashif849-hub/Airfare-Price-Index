import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../App';

const mockOverview = {
  source_scope: 'real_combined',
  is_synthetic_benchmark: false,
  ignav_api_configured: false,
  ignav_market: 'IN',
  overall_arithmetic_index: 108.5,
  overall_jevons_index: 107.9,
  base_period: '2026-09',
  comparison_period: '2026-10',
  average_airfare: 5400,
  total_observations: 12,
  real_observations_count: 12,
  ignav_observations_count: 4,
  csv_observations_count: 8,
  synthetic_observations_count: 0,
  routes_covered: 4,
  active_routes_count: 10,
  collection_status_summary: { success: 1, empty: 0, error: 0 },
  monthly_trends: [],
  recent_activity: [],
  status_notes: ['IGNAV_API_KEY is not configured in .env'],
};

describe('India Airfare Price Index Dashboard', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes('/dashboard/overview')) {
          return new Response(JSON.stringify(mockOverview), { status: 200 });
        }
        if (url.includes('/collect/attempts')) {
          return new Response(JSON.stringify([]), { status: 200 });
        }
        if (url.includes('/collect/ignav')) {
          return new Response(
            JSON.stringify({
              attempt_id: 1,
              source_name: 'Ignav Flight Prices API',
              source_type: 'api',
              route_code: 'DEL-BOM',
              travel_date: '2026-12-20',
              status: 'success',
              http_status: 200,
              error_code: null,
              error_message: null,
              offers_found: 2,
              observations_saved: 2,
              duplicates_skipped: 0,
              invalid_skipped: 0,
              observed_at_utc: '2026-11-26T02:00:00Z',
              freshness_note: 'Ignav 30-min reuse policy',
              started_at: '2026-11-26T02:00:00',
              completed_at: '2026-11-26T02:00:01',
            }),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify({}), { status: 200 });
      })
    );
  });

  it('renders overview metrics from backend and switches scope isolation badge', async () => {
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText('107.90')).toBeInTheDocument();
    });
    expect(screen.getByText('Strict Real-Data Isolation Active')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Synthetic Benchmark' }));
    await waitFor(() => {
      expect(
        screen.getByText('Synthetic Benchmark Only (Isolated from Real CPI Data)')
      ).toBeInTheDocument();
    });
  });

  it('navigates to Data Collection and submits Ignav form', async () => {
    render(<App />);
    fireEvent.click(screen.getByRole('button', { name: 'Data Collection' }));

    await waitFor(() => {
      expect(screen.getByText('Ignav Flight Prices API (Primary Live Source)')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Collect Flights' }));
    await waitFor(() => {
      expect(screen.getByText(/Collection Completed \(DEL-BOM/)).toBeInTheDocument();
    });
  });
});
