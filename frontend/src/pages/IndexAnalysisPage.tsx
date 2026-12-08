import React, { useState } from 'react';
import { Calculator, Percent, TrendingUp } from 'lucide-react';
import {
  Bar,
  BarChart,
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
import type { OutlierFilterMode, SourceScope } from '../types/api';

interface IndexAnalysisPageProps {
  sourceScope: SourceScope;
}

export const IndexAnalysisPage: React.FC<IndexAnalysisPageProps> = ({ sourceScope }) => {
  const [basePeriod, setBasePeriod] = useState<string>('');
  const [comparisonPeriod, setComparisonPeriod] = useState<string>('');
  const [outlierMode, setOutlierMode] = useState<OutlierFilterMode>('none');

  const { data, loading, error, reload } = useAsyncData(
    () =>
      api.calculateIndex({
        source_scope: sourceScope,
        base_period: basePeriod || undefined,
        comparison_period: comparisonPeriod || undefined,
        outlier_filter_mode: outlierMode,
        save_record: false,
      }),
    [sourceScope, basePeriod, comparisonPeriod, outlierMode]
  );

  const handlePersistCalculation = async () => {
    await api.calculateIndex({
      source_scope: sourceScope,
      base_period: basePeriod || undefined,
      comparison_period: comparisonPeriod || undefined,
      outlier_filter_mode: outlierMode,
      save_record: true,
    });
    await reload();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Airfare Price Index Analysis</h2>
          <p className="text-sm text-slate-500">
            Arithmetic Mean Index and matched-route Jevons (Geometric) Index with period comparison.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Base Period"
            value={basePeriod || data?.base_period || ''}
            onChange={(e) => setBasePeriod(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium"
          >
            {(data?.available_periods || []).map((p) => (
              <option key={p} value={p}>
                Base: {p}
              </option>
            ))}
          </select>

          <select
            aria-label="Comparison Period"
            value={comparisonPeriod || data?.comparison_period || ''}
            onChange={(e) => setComparisonPeriod(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium"
          >
            {(data?.available_periods || []).map((p) => (
              <option key={p} value={p}>
                Comp: {p}
              </option>
            ))}
          </select>

          <select
            aria-label="Outlier Filter"
            value={outlierMode}
            onChange={(e) => setOutlierMode(e.target.value as OutlierFilterMode)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium"
          >
            <option value="none">Filter: All Valid</option>
            <option value="iqr">Filter: Exclude IQR Outliers</option>
            <option value="mad">Filter: Exclude MAD Outliers</option>
          </select>

          <button
            type="button"
            onClick={() => void handlePersistCalculation()}
            className="rounded-lg bg-blue-700 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-blue-800"
          >
            Save Index Snapshot
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800">
          {error}
        </div>
      )}

      {loading && !data ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          Calculating indices...
        </div>
      ) : data ? (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <StatCard
              title="Arithmetic Mean Index"
              value={
                data.arithmetic_mean_index !== null ? data.arithmetic_mean_index.toFixed(2) : 'N/A'
              }
              subtitle={
                data.base_mean_fare && data.comparison_mean_fare
                  ? `₹${data.base_mean_fare.toLocaleString('en-IN')} → ₹${data.comparison_mean_fare.toLocaleString('en-IN')}`
                  : 'Insufficient base/comparison observations'
              }
              icon={<Calculator className="h-5 w-5" />}
              accent="blue"
            />
            <StatCard
              title="Jevons Index (Geometric)"
              value={data.jevons_index !== null ? data.jevons_index.toFixed(2) : 'N/A'}
              subtitle={`Matched routes: ${data.matched_routes_count}`}
              icon={<TrendingUp className="h-5 w-5" />}
              accent="emerald"
            />
            <StatCard
              title="% Change (Mean / Jevons)"
              value={
                data.percentage_change_jevons !== null
                  ? `${data.percentage_change_jevons >= 0 ? '+' : ''}${data.percentage_change_jevons.toFixed(2)}%`
                  : 'N/A'
              }
              subtitle={
                data.percentage_change_mean !== null
                  ? `Mean Δ: ${data.percentage_change_mean >= 0 ? '+' : ''}${data.percentage_change_mean.toFixed(2)}%`
                  : 'Requires base & comparison period'
              }
              icon={<Percent className="h-5 w-5" />}
              accent="slate"
            />
            <StatCard
              title="Sample Coverage"
              value={`${data.total_base_observations} / ${data.total_comparison_observations}`}
              subtitle="Base obs. / Comparison obs."
              icon={<Calculator className="h-5 w-5" />}
              accent={data.sufficient_data ? 'emerald' : 'amber'}
            />
          </div>

          {data.limitations_notes.length > 0 && (
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
              <p className="font-semibold mb-1">Calculation Scope & Limitations</p>
              <ul className="list-disc pl-5 space-y-1">
                {data.limitations_notes.map((n, i) => (
                  <li key={i}>{n}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Monthly Index Trend & Route Contributions */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="text-sm font-semibold text-slate-900 mb-3">Monthly Index Trend</h3>
              {data.monthly_trend.length === 0 ? (
                <p className="text-xs text-slate-500">No trend points available.</p>
              ) : (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={data.monthly_trend}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                      <YAxis domain={['auto', 'auto']} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend />
                      <Line
                        type="monotone"
                        dataKey="arithmetic_mean_index"
                        name="Arithmetic Mean Index"
                        stroke="#f59e0b"
                        strokeWidth={2}
                      />
                      <Line
                        type="monotone"
                        dataKey="jevons_index"
                        name="Jevons Index"
                        stroke="#1d4ed8"
                        strokeWidth={2.5}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="text-sm font-semibold text-slate-900 mb-3">
                Route-Wise Index Breakdown
              </h3>
              {data.route_breakdown.length === 0 ? (
                <p className="text-xs text-slate-500">No routes in period comparison.</p>
              ) : (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.route_breakdown.filter((r) => r.matched)}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="route_code" tick={{ fontSize: 11 }} />
                      <YAxis domain={['auto', 'auto']} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="route_index" name="Route Index (Base=100)" fill="#0f766e" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          {/* Route Table */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="text-sm font-semibold text-slate-900 mb-3">
              Route Contribution & Matched Status
            </h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500">
                    <th className="py-2 pr-3 font-semibold">Route</th>
                    <th className="py-2 pr-3 font-semibold">Base Mean</th>
                    <th className="py-2 pr-3 font-semibold">Comp Mean</th>
                    <th className="py-2 pr-3 font-semibold">Price Relative</th>
                    <th className="py-2 pr-3 font-semibold">Route Index</th>
                    <th className="py-2 pr-3 font-semibold">% Change</th>
                    <th className="py-2 pr-3 font-semibold">Contribution (pts)</th>
                    <th className="py-2 font-semibold">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.route_breakdown.map((r) => (
                    <tr key={r.route_code}>
                      <td className="py-2 pr-3 font-mono font-semibold text-slate-800">
                        {r.route_code}
                      </td>
                      <td className="py-2 pr-3">
                        {r.base_mean_fare !== null ? `₹${r.base_mean_fare.toLocaleString('en-IN')}` : '—'}
                      </td>
                      <td className="py-2 pr-3">
                        {r.comparison_mean_fare !== null
                          ? `₹${r.comparison_mean_fare.toLocaleString('en-IN')}`
                          : '—'}
                      </td>
                      <td className="py-2 pr-3 font-mono">
                        {r.price_relative !== null ? r.price_relative.toFixed(4) : '—'}
                      </td>
                      <td className="py-2 pr-3 font-semibold">
                        {r.route_index !== null ? r.route_index.toFixed(2) : '—'}
                      </td>
                      <td className="py-2 pr-3">
                        {r.percentage_change !== null
                          ? `${r.percentage_change >= 0 ? '+' : ''}${r.percentage_change.toFixed(2)}%`
                          : '—'}
                      </td>
                      <td className="py-2 pr-3">
                        {r.contribution_pct_points !== null
                          ? `${r.contribution_pct_points >= 0 ? '+' : ''}${r.contribution_pct_points.toFixed(2)}`
                          : '—'}
                      </td>
                      <td className="py-2">
                        <span
                          className={`inline-flex rounded-full px-2 py-0.5 text-[11px] font-medium ${
                            r.matched
                              ? 'bg-emerald-50 text-emerald-700'
                              : 'bg-slate-100 text-slate-600'
                          }`}
                        >
                          {r.matched ? 'Matched' : 'Unmatched'}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      ) : null}
    </div>
  );
};
