import React, { useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  CloudDownload,
  FileSpreadsheet,
  FlaskConical,
  Plane,
  Trash2,
} from 'lucide-react';
import { useAsyncData } from '../hooks/useAsyncData';
import { api } from '../services/api';
import type { CabinClass, CollectionSummary } from '../types/api';

const DEFAULT_AIRPORTS = ['DEL', 'BOM', 'BLR', 'HYD', 'MAA', 'CCU', 'GOA', 'PNQ', 'AMD', 'COK'];

export const DataCollectionPage: React.FC = () => {
  const [origin, setOrigin] = useState('DEL');
  const [destination, setDestination] = useState('BOM');
  const [departureDate, setDepartureDate] = useState('2026-12-20');
  const [passengers, setPassengers] = useState(1);
  const [cabinClass, setCabinClass] = useState<CabinClass>('economy');

  const [ignavLoading, setIgnavLoading] = useState(false);
  const [ignavResult, setIgnavResult] = useState<CollectionSummary | null>(null);
  const [ignavError, setIgnavError] = useState<string | null>(null);

  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [csvLoading, setCsvLoading] = useState(false);
  const [csvResult, setCsvResult] = useState<CollectionSummary | null>(null);
  const [csvError, setCsvError] = useState<string | null>(null);

  const [synthBaseMonth, setSynthBaseMonth] = useState('2026-09');
  const [synthMonths, setSynthMonths] = useState(3);
  const [synthObsPerRoute, setSynthObsPerRoute] = useState(4);
  const [synthAnomalies, setSynthAnomalies] = useState(true);
  const [synthLoading, setSynthLoading] = useState(false);
  const [synthResult, setSynthResult] = useState<CollectionSummary | null>(null);
  const [synthError, setSynthError] = useState<string | null>(null);

  const attemptsQuery = useAsyncData(() => api.listAttempts(20), []);

  const handleIgnavCollect = async (e: React.FormEvent) => {
    e.preventDefault();
    setIgnavLoading(true);
    setIgnavError(null);
    setIgnavResult(null);
    try {
      const res = await api.collectIgnav({
        origin_airport: origin.trim().toUpperCase(),
        destination_airport: destination.trim().toUpperCase(),
        departure_date: departureDate,
        passengers,
        cabin_class: cabinClass,
        market: 'IN',
      });
      setIgnavResult(res);
      await attemptsQuery.reload();
    } catch (err) {
      setIgnavError(err instanceof Error ? err.message : 'Ignav collection failed');
      await attemptsQuery.reload();
    } finally {
      setIgnavLoading(false);
    }
  };

  const handleCsvUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!csvFile) return;
    setCsvLoading(true);
    setCsvError(null);
    setCsvResult(null);
    try {
      const res = await api.uploadCsv(csvFile);
      setCsvResult(res);
      await attemptsQuery.reload();
    } catch (err) {
      setCsvError(err instanceof Error ? err.message : 'CSV import failed');
    } finally {
      setCsvLoading(false);
    }
  };

  const handleSyntheticGenerate = async () => {
    setSynthLoading(true);
    setSynthError(null);
    setSynthResult(null);
    try {
      const res = await api.generateSynthetic({
        base_month: synthBaseMonth,
        months_count: synthMonths,
        observations_per_route_month: synthObsPerRoute,
        include_injected_anomalies: synthAnomalies,
      });
      setSynthResult(res);
      await attemptsQuery.reload();
    } catch (err) {
      setSynthError(err instanceof Error ? err.message : 'Synthetic generation failed');
    } finally {
      setSynthLoading(false);
    }
  };

  const handleClearSynthetic = async () => {
    await api.clearSynthetic();
    setSynthResult(null);
    await attemptsQuery.reload();
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Data Collection</h2>
        <p className="text-sm text-slate-500">
          Primary live collection via Ignav Flight Prices API (India market), plus isolated CSV import and Synthetic Benchmark tools.
        </p>
      </div>

      {/* Primary Ignav Collection Card */}
      <div className="rounded-xl border-2 border-blue-200 bg-white p-6 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <div className="rounded-lg bg-blue-700 p-2 text-white">
              <Plane className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-900">
                Ignav Flight Prices API (Primary Live Source)
              </h3>
              <p className="text-xs text-slate-500">
                POST https://ignav.com/api/fares/one-way • Market: IN (INR) • 30-min upstream cache policy
              </p>
            </div>
          </div>
          <span className="inline-flex rounded-full bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-700 border border-blue-200">
            On-Demand Single Query (Quota Safe)
          </span>
        </div>

        <form onSubmit={(e) => void handleIgnavCollect(e)} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
          <div>
            <label htmlFor="ignav-origin" className="block text-xs font-semibold text-slate-600 mb-1">
              Origin Airport
            </label>
            <input
              id="ignav-origin"
              list="indian-airports"
              maxLength={3}
              required
              value={origin}
              onChange={(e) => setOrigin(e.target.value.toUpperCase())}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm uppercase font-mono"
            />
          </div>

          <div>
            <label htmlFor="ignav-dest" className="block text-xs font-semibold text-slate-600 mb-1">
              Destination Airport
            </label>
            <input
              id="ignav-dest"
              list="indian-airports"
              maxLength={3}
              required
              value={destination}
              onChange={(e) => setDestination(e.target.value.toUpperCase())}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm uppercase font-mono"
            />
          </div>

          <div>
            <label htmlFor="ignav-date" className="block text-xs font-semibold text-slate-600 mb-1">
              Departure Date
            </label>
            <input
              id="ignav-date"
              type="date"
              required
              value={departureDate}
              onChange={(e) => setDepartureDate(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label htmlFor="ignav-passengers" className="block text-xs font-semibold text-slate-600 mb-1">
              Passengers
            </label>
            <input
              id="ignav-passengers"
              type="number"
              min={1}
              max={9}
              required
              value={passengers}
              onChange={(e) => setPassengers(Number(e.target.value))}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label htmlFor="ignav-cabin" className="block text-xs font-semibold text-slate-600 mb-1">
              Travel Class
            </label>
            <select
              id="ignav-cabin"
              value={cabinClass}
              onChange={(e) => setCabinClass(e.target.value as CabinClass)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="economy">Economy</option>
              <option value="premium_economy">Premium Economy</option>
              <option value="business">Business</option>
              <option value="first">First</option>
            </select>
          </div>

          <div className="flex items-end">
            <button
              type="submit"
              disabled={ignavLoading}
              className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-blue-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60 transition"
            >
              <CloudDownload className="h-4 w-4" />
              {ignavLoading ? 'Collecting...' : 'Collect Flights'}
            </button>
          </div>
        </form>

        <datalist id="indian-airports">
          {DEFAULT_AIRPORTS.map((code) => (
            <option key={code} value={code} />
          ))}
        </datalist>

        {ignavError && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800">
            <p className="font-semibold">Ignav Collection Error</p>
            <p className="mt-1">{ignavError}</p>
          </div>
        )}

        {ignavResult && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-900 space-y-2">
            <div className="flex items-center gap-2 font-semibold">
              <CheckCircle2 className="h-4 w-4 text-emerald-700" />
              Collection Completed ({ignavResult.route_code} — Status: {ignavResult.status})
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-1">
              <div>
                <span className="text-emerald-700">Offers Found:</span>{' '}
                <strong>{ignavResult.offers_found}</strong>
              </div>
              <div>
                <span className="text-emerald-700">Observations Saved:</span>{' '}
                <strong>{ignavResult.observations_saved}</strong>
              </div>
              <div>
                <span className="text-emerald-700">Duplicates Skipped:</span>{' '}
                <strong>{ignavResult.duplicates_skipped}</strong>
              </div>
              <div>
                <span className="text-emerald-700">Observed At (UTC):</span>{' '}
                <strong>{ignavResult.observed_at_utc || 'N/A'}</strong>
              </div>
            </div>
            <p className="text-[11px] text-emerald-800">{ignavResult.freshness_note}</p>
          </div>
        )}
      </div>

      {/* Secondary CSV & Synthetic Benchmark */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* CSV Import */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <FileSpreadsheet className="h-5 w-5 text-emerald-700" />
              <div>
                <h3 className="text-sm font-bold text-slate-900">CSV Airfare Data Import</h3>
                <p className="text-xs text-slate-500">
                  Stored with source_type=&quot;csv&quot; (separate from live Ignav API)
                </p>
              </div>
            </div>
            <a
              href="/api/collect/csv/sample"
              className="text-xs font-semibold text-blue-700 hover:underline"
            >
              Download Sample CSV
            </a>
          </div>

          <form onSubmit={(e) => void handleCsvUpload(e)} className="space-y-3">
            <input
              type="file"
              accept=".csv"
              onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
              className="block w-full text-xs text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-slate-100 file:px-3 file:py-2 file:text-xs file:font-semibold file:text-slate-700 hover:file:bg-slate-200"
            />
            <button
              type="submit"
              disabled={!csvFile || csvLoading}
              className="rounded-lg bg-emerald-700 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-800 disabled:opacity-50"
            >
              {csvLoading ? 'Importing...' : 'Import CSV Observations'}
            </button>
          </form>

          {csvError && <p className="text-xs text-rose-700">{csvError}</p>}
          {csvResult && (
            <div className="rounded-lg bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-900">
              Imported <strong>{csvResult.observations_saved}</strong> of{' '}
              <strong>{csvResult.offers_found}</strong> rows (Duplicates:{' '}
              {csvResult.duplicates_skipped}, Invalid: {csvResult.invalid_skipped}).
            </div>
          )}
        </div>

        {/* Synthetic Benchmark */}
        <div className="rounded-xl border border-amber-200 bg-white p-5 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <FlaskConical className="h-5 w-5 text-amber-600" />
              <div>
                <h3 className="text-sm font-bold text-slate-900">
                  Synthetic Benchmark Generator
                </h3>
                <p className="text-xs text-slate-500">
                  Isolated with is_synthetic=true for testing &amp; demonstration only
                </p>
              </div>
            </div>
            <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800">
              <AlertTriangle className="h-3 w-3" /> Non-Real
            </span>
          </div>

          <div className="grid grid-cols-3 gap-2">
            <div>
              <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                Base Month
              </label>
              <input
                type="month"
                value={synthBaseMonth}
                onChange={(e) => setSynthBaseMonth(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                Months
              </label>
              <input
                type="number"
                min={2}
                max={12}
                value={synthMonths}
                onChange={(e) => setSynthMonths(Number(e.target.value))}
                className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                Samples/Route
              </label>
              <input
                type="number"
                min={2}
                max={10}
                value={synthObsPerRoute}
                onChange={(e) => setSynthObsPerRoute(Number(e.target.value))}
                className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
              />
            </div>
          </div>

          <label className="flex items-center gap-2 text-xs text-slate-700">
            <input
              type="checkbox"
              checked={synthAnomalies}
              onChange={(e) => setSynthAnomalies(e.target.checked)}
            />
            Inject synthetic anomalies (outliers &amp; invalid fares) to demonstrate cleaning pipeline
          </label>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={synthLoading}
              onClick={() => void handleSyntheticGenerate()}
              className="rounded-lg bg-amber-600 px-4 py-2 text-xs font-semibold text-white hover:bg-amber-700 disabled:opacity-50"
            >
              {synthLoading ? 'Generating...' : 'Generate Synthetic Benchmark'}
            </button>
            <button
              type="button"
              onClick={() => void handleClearSynthetic()}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <Trash2 className="h-3.5 w-3.5" /> Clear Synthetic
            </button>
          </div>

          {synthError && <p className="text-xs text-rose-700">{synthError}</p>}
          {synthResult && (
            <div className="rounded-lg bg-amber-50 border border-amber-200 p-3 text-xs text-amber-900">
              Generated <strong>{synthResult.observations_saved}</strong> synthetic benchmark observations. Switch header Data Scope to &quot;Synthetic Benchmark&quot; to inspect them.
            </div>
          )}
        </div>
      </div>

      {/* Collection Attempt History */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="text-sm font-semibold text-slate-900 mb-3">Collection Attempt Audit Log</h3>
        {attemptsQuery.data && attemptsQuery.data.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3 font-semibold">ID</th>
                  <th className="py-2 pr-3 font-semibold">Route</th>
                  <th className="py-2 pr-3 font-semibold">Travel Date</th>
                  <th className="py-2 pr-3 font-semibold">Status</th>
                  <th className="py-2 pr-3 font-semibold">Offers</th>
                  <th className="py-2 pr-3 font-semibold">Saved</th>
                  <th className="py-2 pr-3 font-semibold">Observed At UTC</th>
                  <th className="py-2 font-semibold">Error</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {attemptsQuery.data.map((a) => (
                  <tr key={a.id}>
                    <td className="py-2 pr-3 font-mono">#{a.id}</td>
                    <td className="py-2 pr-3 font-medium">
                      {a.origin_airport && a.destination_airport
                        ? `${a.origin_airport}-${a.destination_airport}`
                        : 'BATCH'}
                    </td>
                    <td className="py-2 pr-3">{a.travel_date || '—'}</td>
                    <td className="py-2 pr-3">{a.status}</td>
                    <td className="py-2 pr-3">{a.offers_found}</td>
                    <td className="py-2 pr-3 font-semibold">{a.observations_saved}</td>
                    <td className="py-2 pr-3 font-mono text-[11px]">{a.observed_at_utc || '—'}</td>
                    <td className="py-2 text-rose-700">{a.error_message || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-xs text-slate-500">No collection attempts recorded yet.</p>
        )}
      </div>
    </div>
  );
};
