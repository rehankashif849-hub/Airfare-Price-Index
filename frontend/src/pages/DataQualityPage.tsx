import React, { useState } from 'react';
import { AlertTriangle, CheckCircle2, Copy, Play, ShieldAlert, XCircle } from 'lucide-react';
import { StatCard } from '../components/StatCard';
import { useAsyncData } from '../hooks/useAsyncData';
import { api } from '../services/api';
import type { SourceScope } from '../types/api';

interface DataQualityPageProps {
  sourceScope: SourceScope;
}

export const DataQualityPage: React.FC<DataQualityPageProps> = ({ sourceScope }) => {
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);

  const { data, loading, reload } = useAsyncData(
    () => api.getDataQuality(sourceScope),
    [sourceScope]
  );

  const handleRunCleaning = async () => {
    setRunning(true);
    setRunError(null);
    try {
      await api.runCleaning({ source_scope: sourceScope });
      await reload();
    } catch (err) {
      setRunError(err instanceof Error ? err.message : 'Cleaning run failed');
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Data Quality & Cleaning Audit</h2>
          <p className="text-sm text-slate-500">
            Non-destructive validation pipeline: raw observations are preserved while invalid, duplicate, and outlier rows are flagged.
          </p>
        </div>
        <button
          type="button"
          disabled={running}
          onClick={() => void handleRunCleaning()}
          className="inline-flex items-center gap-2 rounded-lg bg-blue-700 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
        >
          <Play className="h-3.5 w-3.5" />
          {running ? 'Running Cleaning...' : 'Run Cleaning Pipeline'}
        </button>
      </div>

      {runError && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
          {runError}
        </div>
      )}

      {loading && !data ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          Loading data quality metrics...
        </div>
      ) : data ? (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-3">
            <StatCard
              title="Total Obs."
              value={String(data.total_observations)}
              icon={<AlertTriangle className="h-4 w-4" />}
              accent="slate"
            />
            <StatCard
              title="Valid Obs."
              value={String(data.valid_observations)}
              icon={<CheckCircle2 className="h-4 w-4" />}
              accent="emerald"
            />
            <StatCard
              title="Invalid Obs."
              value={String(data.invalid_observations)}
              icon={<XCircle className="h-4 w-4" />}
              accent="rose"
            />
            <StatCard
              title="Missing Values"
              value={String(data.missing_value_observations)}
              icon={<ShieldAlert className="h-4 w-4" />}
              accent="amber"
            />
            <StatCard
              title="Duplicates"
              value={String(data.duplicate_observations)}
              icon={<Copy className="h-4 w-4" />}
              accent="amber"
            />
            <StatCard
              title="Outliers (IQR/MAD)"
              value={`${data.outlier_iqr_observations} / ${data.outlier_mad_observations}`}
              icon={<AlertTriangle className="h-4 w-4" />}
              accent="blue"
            />
          </div>

          {/* Cleaning History */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="text-sm font-semibold text-slate-900 mb-3">Cleaning Run History</h3>
            {data.cleaning_history.length === 0 ? (
              <p className="text-xs text-slate-500">
                No cleaning runs executed yet for &quot;{sourceScope}&quot;. Click &quot;Run Cleaning Pipeline&quot; to audit observations.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500">
                      <th className="py-2 pr-3 font-semibold">Run #</th>
                      <th className="py-2 pr-3 font-semibold">Checked</th>
                      <th className="py-2 pr-3 font-semibold">Valid</th>
                      <th className="py-2 pr-3 font-semibold">Invalid</th>
                      <th className="py-2 pr-3 font-semibold">Missing</th>
                      <th className="py-2 pr-3 font-semibold">Duplicates</th>
                      <th className="py-2 pr-3 font-semibold">IQR Outliers</th>
                      <th className="py-2 pr-3 font-semibold">MAD Outliers</th>
                      <th className="py-2 font-semibold">Notes</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.cleaning_history.map((run) => (
                      <tr key={run.id}>
                        <td className="py-2 pr-3 font-mono">#{run.id}</td>
                        <td className="py-2 pr-3">{run.total_checked}</td>
                        <td className="py-2 pr-3 font-semibold text-emerald-700">{run.valid_count}</td>
                        <td className="py-2 pr-3 text-rose-700">{run.invalid_count}</td>
                        <td className="py-2 pr-3">{run.missing_value_count}</td>
                        <td className="py-2 pr-3">{run.duplicate_count}</td>
                        <td className="py-2 pr-3">{run.outlier_iqr_count}</td>
                        <td className="py-2 pr-3">{run.outlier_mad_count}</td>
                        <td className="py-2 text-slate-600">{run.run_notes}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Excluded Observations Audit */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="text-sm font-semibold text-slate-900 mb-3">
              Excluded &amp; Flagged Observations Audit Log
            </h3>
            {data.excluded_observations.length === 0 ? (
              <p className="text-xs text-slate-500">No excluded or outlier-flagged observations in this scope.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500">
                      <th className="py-2 pr-3 font-semibold">Obs ID</th>
                      <th className="py-2 pr-3 font-semibold">Route</th>
                      <th className="py-2 pr-3 font-semibold">Airline</th>
                      <th className="py-2 pr-3 font-semibold">Date</th>
                      <th className="py-2 pr-3 font-semibold">Fare</th>
                      <th className="py-2 pr-3 font-semibold">Status</th>
                      <th className="py-2 font-semibold">Exclusion / Flag Reason</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.excluded_observations.map((obs) => (
                      <tr key={obs.observation_id}>
                        <td className="py-2 pr-3 font-mono">#{obs.observation_id}</td>
                        <td className="py-2 pr-3 font-semibold">{obs.route_code}</td>
                        <td className="py-2 pr-3">{obs.airline || 'Missing'}</td>
                        <td className="py-2 pr-3">{obs.travel_date}</td>
                        <td className="py-2 pr-3">
                          {obs.fare_amount} {obs.currency}
                        </td>
                        <td className="py-2 pr-3">
                          <span className="inline-flex rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800">
                            {obs.validity_status}
                          </span>
                        </td>
                        <td className="py-2 text-slate-700">{obs.exclusion_reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      ) : null}
    </div>
  );
};
