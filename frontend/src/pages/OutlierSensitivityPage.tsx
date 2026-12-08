import React from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useAsyncData } from '../hooks/useAsyncData';
import { api } from '../services/api';
import type { SourceScope } from '../types/api';

interface OutlierSensitivityPageProps {
  sourceScope: SourceScope;
}

export const OutlierSensitivityPage: React.FC<OutlierSensitivityPageProps> = ({
  sourceScope,
}) => {
  const { data, loading, error } = useAsyncData(
    () => api.getOutlierSensitivity(sourceScope),
    [sourceScope]
  );

  if (loading && !data) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
        Computing IQR &amp; MAD outlier sensitivity...
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800">
        {error}
      </div>
    );
  }

  if (!data) return null;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Outlier Sensitivity Analysis (IQR vs MAD)</h2>
        <p className="text-sm text-slate-500">
          Evaluates how extreme airfare spikes affect the Arithmetic Mean Index versus the Jevons Index.
        </p>
      </div>

      {/* Threshold Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-2">
          <h3 className="text-sm font-bold text-slate-900">Tukey IQR Bounds (1.5 × IQR)</h3>
          <p className="text-xs text-slate-500">
            Flags observations outside [Q1 − 1.5·IQR, Q3 + 1.5·IQR]
          </p>
          <div className="grid grid-cols-3 gap-3 pt-2 text-xs">
            <div className="rounded-lg bg-slate-50 p-2.5">
              <span className="text-slate-500 block">Lower Bound</span>
              <strong className="text-sm text-slate-900">
                {data.iqr_lower_bound !== null ? `₹${data.iqr_lower_bound.toLocaleString('en-IN')}` : 'N/A'}
              </strong>
            </div>
            <div className="rounded-lg bg-slate-50 p-2.5">
              <span className="text-slate-500 block">Upper Bound</span>
              <strong className="text-sm text-slate-900">
                {data.iqr_upper_bound !== null ? `₹${data.iqr_upper_bound.toLocaleString('en-IN')}` : 'N/A'}
              </strong>
            </div>
            <div className="rounded-lg bg-blue-50 p-2.5">
              <span className="text-blue-700 block">IQR Outliers</span>
              <strong className="text-sm text-blue-900">{data.iqr_outliers_count}</strong>
            </div>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-2">
          <h3 className="text-sm font-bold text-slate-900">
            Median Absolute Deviation (Modified Z &gt; 3.5)
          </h3>
          <p className="text-xs text-slate-500">
            Robust scale estimator: Median ± 3.5 × (1.4826 × MAD)
          </p>
          <div className="grid grid-cols-3 gap-3 pt-2 text-xs">
            <div className="rounded-lg bg-slate-50 p-2.5">
              <span className="text-slate-500 block">Median / MAD</span>
              <strong className="text-sm text-slate-900">
                {data.mad_median !== null
                  ? `₹${data.mad_median.toLocaleString('en-IN')} / ${data.mad_value}`
                  : 'N/A'}
              </strong>
            </div>
            <div className="rounded-lg bg-slate-50 p-2.5">
              <span className="text-slate-500 block">Upper Bound</span>
              <strong className="text-sm text-slate-900">
                {data.mad_upper_bound !== null ? `₹${data.mad_upper_bound.toLocaleString('en-IN')}` : 'N/A'}
              </strong>
            </div>
            <div className="rounded-lg bg-emerald-50 p-2.5">
              <span className="text-emerald-700 block">MAD Outliers</span>
              <strong className="text-sm text-emerald-900">{data.mad_outliers_count}</strong>
            </div>
          </div>
        </div>
      </div>

      {/* Index Comparison Chart & Table */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <h3 className="text-sm font-semibold text-slate-900">
          Index Value Comparison Across Outlier Treatments
        </h3>
        {data.comparisons.length === 0 ? (
          <p className="text-xs text-slate-500">No observations available in "{sourceScope}".</p>
        ) : (
          <>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.comparisons}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis domain={['auto', 'auto']} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="arithmetic_mean_index" name="Arithmetic Mean Index" fill="#f59e0b" />
                  <Bar dataKey="jevons_index" name="Jevons Index" fill="#1d4ed8" />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500">
                    <th className="py-2 pr-3 font-semibold">Treatment</th>
                    <th className="py-2 pr-3 font-semibold">Obs. Used</th>
                    <th className="py-2 pr-3 font-semibold">Excluded</th>
                    <th className="py-2 pr-3 font-semibold">Base Mean</th>
                    <th className="py-2 pr-3 font-semibold">Comp Mean</th>
                    <th className="py-2 pr-3 font-semibold">Arithmetic Index</th>
                    <th className="py-2 font-semibold">Jevons Index</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.comparisons.map((c) => (
                    <tr key={c.mode}>
                      <td className="py-2 pr-3 font-semibold text-slate-800">{c.label}</td>
                      <td className="py-2 pr-3">{c.observations_used}</td>
                      <td className="py-2 pr-3">{c.excluded_outliers_count}</td>
                      <td className="py-2 pr-3">
                        {c.base_mean_fare !== null ? `₹${c.base_mean_fare.toLocaleString('en-IN')}` : '—'}
                      </td>
                      <td className="py-2 pr-3">
                        {c.comparison_mean_fare !== null
                          ? `₹${c.comparison_mean_fare.toLocaleString('en-IN')}`
                          : '—'}
                      </td>
                      <td className="py-2 pr-3 font-semibold">
                        {c.arithmetic_mean_index !== null ? c.arithmetic_mean_index.toFixed(2) : '—'}
                      </td>
                      <td className="py-2 font-semibold text-blue-700">
                        {c.jevons_index !== null ? c.jevons_index.toFixed(2) : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>

      {/* Excluded Outliers Detail */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900 mb-2">
            Observations Excluded by IQR ({data.excluded_iqr_samples.length})
          </h3>
          {data.excluded_iqr_samples.length === 0 ? (
            <p className="text-xs text-slate-500">None flagged by IQR.</p>
          ) : (
            <ul className="space-y-1.5 text-xs">
              {data.excluded_iqr_samples.map((s, idx) => (
                <li key={idx} className="rounded bg-slate-50 px-3 py-1.5 flex justify-between">
                  <span>
                    #{String(s.id)} • {String(s.route_code)} • {String(s.airline)} ({String(s.travel_date)})
                  </span>
                  <strong className="text-rose-700">₹{Number(s.fare_amount).toLocaleString('en-IN')}</strong>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900 mb-2">
            Observations Excluded by MAD ({data.excluded_mad_samples.length})
          </h3>
          {data.excluded_mad_samples.length === 0 ? (
            <p className="text-xs text-slate-500">None flagged by MAD.</p>
          ) : (
            <ul className="space-y-1.5 text-xs">
              {data.excluded_mad_samples.map((s, idx) => (
                <li key={idx} className="rounded bg-slate-50 px-3 py-1.5 flex justify-between">
                  <span>
                    #{String(s.id)} • {String(s.route_code)} • {String(s.airline)} ({String(s.travel_date)})
                  </span>
                  <strong className="text-rose-700">₹{Number(s.fare_amount).toLocaleString('en-IN')}</strong>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {data.notes.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white p-4 text-xs text-slate-600">
          <ul className="list-disc pl-5 space-y-1">
            {data.notes.map((n, i) => (
              <li key={i}>{n}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
};
