import React from 'react';
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  Database,
  IndianRupee,
  MapPin,
  RefreshCw,
  TrendingUp,
} from 'lucide-react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { StatCard } from '../components/StatCard';
import { useAsyncData } from '../hooks/useAsyncData';
import { api } from '../services/api';
import type { SourceScope } from '../types/api';

interface OverviewPageProps {
  sourceScope: SourceScope;
  onNavigateCollection: () => void;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({
  sourceScope,
  onNavigateCollection,
}) => {
  const { data, loading, error, reload } = useAsyncData(
    () => api.getDashboardOverview(sourceScope),
    [sourceScope]
  );

  if (loading && !data) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
        Loading dashboard telemetry from database...
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-800">
        <p className="font-semibold">Failed to load dashboard overview</p>
        <p className="mt-1">{error}</p>
        <button
          type="button"
          onClick={() => void reload()}
          className="mt-3 rounded-lg bg-rose-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-rose-800"
        >
          Retry
        </button>
      </div>
    );
  }

  if (!data) return null;

  const scopeObsCount =
    sourceScope === 'live_api'
      ? data.ignav_observations_count
      : sourceScope === 'csv'
      ? data.csv_observations_count
      : sourceScope === 'synthetic'
      ? data.synthetic_observations_count
      : data.real_observations_count;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Overview Dashboard</h2>
          <p className="text-sm text-slate-500">
            Live database metrics for India domestic airfare index monitoring ({data.source_scope}).
          </p>
        </div>
        <button
          type="button"
          onClick={() => void reload()}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 shadow-sm hover:bg-slate-50"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh Metrics
        </button>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard
          title="Jevons Airfare Index"
          value={data.overall_jevons_index !== null ? data.overall_jevons_index.toFixed(2) : 'N/A'}
          subtitle={
            data.base_period && data.comparison_period
              ? `Base ${data.base_period} → ${data.comparison_period} (Mean: ${
                  data.overall_arithmetic_index !== null
                    ? data.overall_arithmetic_index.toFixed(2)
                    : 'N/A'
                })`
              : 'Requires >= 2 months of matched data'
          }
          icon={<TrendingUp className="h-5 w-5" />}
          accent={data.is_synthetic_benchmark ? 'amber' : 'blue'}
        />
        <StatCard
          title="Average Airfare (INR)"
          value={
            data.average_airfare !== null
              ? `₹${data.average_airfare.toLocaleString('en-IN', { maximumFractionDigits: 0 })}`
              : 'No data'
          }
          subtitle="Mean of eligible valid observations"
          icon={<IndianRupee className="h-5 w-5" />}
          accent="emerald"
        />
        <StatCard
          title="Observations in Scope"
          value={scopeObsCount.toLocaleString('en-IN')}
          subtitle={`Ignav: ${data.ignav_observations_count} • CSV: ${data.csv_observations_count} • Synthetic: ${data.synthetic_observations_count}`}
          icon={<Database className="h-5 w-5" />}
          accent="slate"
        />
        <StatCard
          title="Routes Covered"
          value={`${data.routes_covered} / ${data.active_routes_count}`}
          subtitle="Observed routes vs active domestic routes"
          icon={<MapPin className="h-5 w-5" />}
          accent="blue"
        />
      </div>

      {/* Collection Status & Notes */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900">Data Collection Status</h3>
            <Activity className="h-4 w-4 text-slate-400" />
          </div>
          <div className="mt-4 space-y-3 text-sm">
            <div className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2">
              <span className="text-slate-600">Ignav API Key (.env)</span>
              {data.ignav_api_configured ? (
                <span className="inline-flex items-center gap-1 font-medium text-emerald-700">
                  <CheckCircle2 className="h-4 w-4" /> Configured
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 font-medium text-amber-700">
                  <AlertCircle className="h-4 w-4" /> Placeholder / Missing
                </span>
              )}
            </div>
            <div className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2">
              <span className="text-slate-600">Target Market</span>
              <span className="font-semibold text-slate-800">{data.ignav_market} (India / INR)</span>
            </div>
            <div className="grid grid-cols-3 gap-2 pt-1 text-center">
              <div className="rounded-lg bg-emerald-50 p-2">
                <p className="text-lg font-bold text-emerald-700">
                  {data.collection_status_summary.success ?? 0}
                </p>
                <p className="text-[11px] text-emerald-700">Success</p>
              </div>
              <div className="rounded-lg bg-slate-100 p-2">
                <p className="text-lg font-bold text-slate-700">
                  {data.collection_status_summary.empty ?? 0}
                </p>
                <p className="text-[11px] text-slate-600">Empty</p>
              </div>
              <div className="rounded-lg bg-rose-50 p-2">
                <p className="text-lg font-bold text-rose-700">
                  {data.collection_status_summary.error ?? 0}
                </p>
                <p className="text-[11px] text-rose-700">Errors</p>
              </div>
            </div>
            <button
              type="button"
              onClick={onNavigateCollection}
              className="w-full rounded-lg bg-blue-700 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-800 transition"
            >
              Open Data Collection
            </button>
          </div>
        </div>

        {/* Monthly Trends Chart */}
        <div className="lg:col-span-2 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">Monthly Airfare & Index Trends</h3>
              <p className="text-xs text-slate-500">
                Mean fare (₹) and Jevons / Arithmetic indices across observed months
              </p>
            </div>
          </div>
          {data.monthly_trends.length === 0 ? (
            <div className="flex h-60 items-center justify-center rounded-lg border border-dashed border-slate-200 text-sm text-slate-500">
              No monthly observations yet in "{data.source_scope}". Collect Ignav fares, import CSV, or run Synthetic Benchmark.
            </div>
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.monthly_trends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="period" tick={{ fontSize: 12 }} />
                  <YAxis yAxisId="left" tick={{ fontSize: 12 }} />
                  <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Legend />
                  <Line
                    yAxisId="left"
                    type="monotone"
                    dataKey="mean_fare"
                    name="Mean Fare (INR)"
                    stroke="#0f766e"
                    strokeWidth={2}
                    dot={{ r: 4 }}
                  />
                  <Line
                    yAxisId="right"
                    type="monotone"
                    dataKey="jevons_index"
                    name="Jevons Index"
                    stroke="#1d4ed8"
                    strokeWidth={2.5}
                    dot={{ r: 4 }}
                  />
                  <Line
                    yAxisId="right"
                    type="monotone"
                    dataKey="arithmetic_mean_index"
                    name="Arithmetic Index"
                    stroke="#f59e0b"
                    strokeWidth={2}
                    strokeDasharray="4 4"
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Status Notes */}
      {data.status_notes.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-2">
            System & Methodological Notes
          </h3>
          <ul className="list-disc pl-5 space-y-1 text-xs text-slate-600">
            {data.status_notes.map((note, idx) => (
              <li key={idx}>{note}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Recent Collection Activity */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="text-sm font-semibold text-slate-900 mb-3">Recent Collection Activity</h3>
        {data.recent_activity.length === 0 ? (
          <p className="text-sm text-slate-500">No collection attempts recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-4 font-semibold">Attempt #</th>
                  <th className="py-2 pr-4 font-semibold">Route / Batch</th>
                  <th className="py-2 pr-4 font-semibold">Travel Date</th>
                  <th className="py-2 pr-4 font-semibold">Status</th>
                  <th className="py-2 pr-4 font-semibold">Offers</th>
                  <th className="py-2 pr-4 font-semibold">Saved</th>
                  <th className="py-2 font-semibold">Error Code</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.recent_activity.map((item) => (
                  <tr key={item.id}>
                    <td className="py-2 pr-4 font-mono text-slate-700">#{item.id}</td>
                    <td className="py-2 pr-4 font-medium text-slate-800">{item.route}</td>
                    <td className="py-2 pr-4 text-slate-600">{item.travel_date || 'Batch'}</td>
                    <td className="py-2 pr-4">
                      <span
                        className={`inline-flex rounded-full px-2 py-0.5 text-[11px] font-medium ${
                          item.status === 'success'
                            ? 'bg-emerald-50 text-emerald-700'
                            : item.status === 'empty'
                            ? 'bg-slate-100 text-slate-700'
                            : 'bg-rose-50 text-rose-700'
                        }`}
                      >
                        {item.status}
                      </span>
                    </td>
                    <td className="py-2 pr-4">{item.offers_found}</td>
                    <td className="py-2 pr-4 font-semibold">{item.observations_saved}</td>
                    <td className="py-2 text-slate-500">{item.error_code || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
