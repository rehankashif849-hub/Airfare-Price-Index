import React, { useState } from 'react';
import { Plus, Power, PowerOff } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useAsyncData } from '../hooks/useAsyncData';
import { api } from '../services/api';
import type { SourceScope } from '../types/api';

interface RouteAnalysisPageProps {
  sourceScope: SourceScope;
}

export const RouteAnalysisPage: React.FC<RouteAnalysisPageProps> = ({ sourceScope }) => {
  const [selectedRoute, setSelectedRoute] = useState<string>('');
  const [originInput, setOriginInput] = useState('');
  const [destInput, setDestInput] = useState('');
  const [originCityInput, setOriginCityInput] = useState('');
  const [destCityInput, setDestCityInput] = useState('');
  const [routeMsg, setRouteMsg] = useState<string | null>(null);
  const [routeError, setRouteError] = useState<string | null>(null);

  const analysisQuery = useAsyncData(
    () => api.getRouteAnalysis(sourceScope, selectedRoute || undefined),
    [sourceScope, selectedRoute]
  );

  const routesQuery = useAsyncData(() => api.listRoutes(false), []);

  const handleCreateRoute = async (e: React.FormEvent) => {
    e.preventDefault();
    setRouteMsg(null);
    setRouteError(null);
    try {
      const created = await api.createRoute({
        origin_airport: originInput.trim().toUpperCase(),
        destination_airport: destInput.trim().toUpperCase(),
        origin_city: originCityInput.trim() || undefined,
        destination_city: destCityInput.trim() || undefined,
      });
      setRouteMsg(`Added route ${created.route_code}.`);
      setOriginInput('');
      setDestInput('');
      setOriginCityInput('');
      setDestCityInput('');
      await routesQuery.reload();
    } catch (err) {
      setRouteError(err instanceof Error ? err.message : 'Failed to create route');
    }
  };

  const handleToggleRoute = async (routeId: number, currentActive: boolean) => {
    setRouteMsg(null);
    setRouteError(null);
    try {
      const updated = await api.toggleRouteActive(routeId, !currentActive);
      setRouteMsg(
        `Route ${updated.route_code} is now ${updated.is_active ? 'active' : 'inactive'}.`
      );
      await routesQuery.reload();
    } catch (err) {
      setRouteError(err instanceof Error ? err.message : 'Failed to update route');
    }
  };

  const analysis = analysisQuery.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Route Analysis & Management</h2>
          <p className="text-sm text-slate-500">
            Route-wise fares, airline comparisons, price trends, and domestic corridor configuration.
          </p>
        </div>
        {analysis && analysis.available_routes.length > 0 && (
          <div className="flex items-center gap-2">
            <label htmlFor="route-select" className="text-xs font-semibold text-slate-600">
              Inspect Route:
            </label>
            <select
              id="route-select"
              value={analysis.selected_route || ''}
              onChange={(e) => setSelectedRoute(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-800"
            >
              {analysis.available_routes.map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {/* Charts */}
      {!analysis || analysis.route_summaries.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
          No eligible observations available for route analysis in scope "{sourceScope}".
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="text-sm font-semibold text-slate-900 mb-3">
                Average Fare by Route (INR)
              </h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={analysis.route_summaries}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="route_code" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="average_fare" name="Avg Fare (INR)" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="text-sm font-semibold text-slate-900 mb-3">
                Price Trend — {analysis.selected_route}
              </h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={analysis.route_trend}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Line
                      type="monotone"
                      dataKey="average_fare"
                      name="Avg Fare (INR)"
                      stroke="#0f766e"
                      strokeWidth={2.5}
                      dot={{ r: 4 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Airline Comparison */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="text-sm font-semibold text-slate-900 mb-3">
                Airline Comparison — {analysis.selected_route}
              </h3>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500">
                      <th className="py-2 pr-3 font-semibold">Airline</th>
                      <th className="py-2 pr-3 font-semibold">Obs.</th>
                      <th className="py-2 pr-3 font-semibold">Avg Fare</th>
                      <th className="py-2 pr-3 font-semibold">Min</th>
                      <th className="py-2 font-semibold">Max</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {analysis.airline_comparison.map((a) => (
                      <tr key={a.airline}>
                        <td className="py-2 pr-3 font-medium text-slate-800">{a.airline}</td>
                        <td className="py-2 pr-3">{a.observations_count}</td>
                        <td className="py-2 pr-3 font-semibold">₹{a.average_fare.toLocaleString('en-IN')}</td>
                        <td className="py-2 pr-3 text-slate-600">₹{a.min_fare.toLocaleString('en-IN')}</td>
                        <td className="py-2 text-slate-600">₹{a.max_fare.toLocaleString('en-IN')}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="text-sm font-semibold text-slate-900 mb-3">
                Available Observations — {analysis.selected_route} ({analysis.observations_count})
              </h3>
              <div className="max-h-64 overflow-y-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500">
                      <th className="py-2 pr-3 font-semibold">Date</th>
                      <th className="py-2 pr-3 font-semibold">Airline</th>
                      <th className="py-2 pr-3 font-semibold">Flight</th>
                      <th className="py-2 pr-3 font-semibold">Fare</th>
                      <th className="py-2 font-semibold">Source</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {analysis.recent_observations.map((obs, idx) => (
                      <tr key={idx}>
                        <td className="py-1.5 pr-3 text-slate-700">{String(obs.travel_date)}</td>
                        <td className="py-1.5 pr-3">{String(obs.airline || 'N/A')}</td>
                        <td className="py-1.5 pr-3 font-mono">{String(obs.flight_number || '—')}</td>
                        <td className="py-1.5 pr-3 font-semibold">
                          ₹{Number(obs.fare_amount).toLocaleString('en-IN')}
                        </td>
                        <td className="py-1.5 text-slate-500">{String(obs.source_type)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </>
      )}

      {/* Domestic Route Management */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <h3 className="text-sm font-semibold text-slate-900">
          Configured Indian Domestic Routes
        </h3>

        <form onSubmit={(e) => void handleCreateRoute(e)} className="grid grid-cols-1 sm:grid-cols-5 gap-2.5">
          <input
            type="text"
            placeholder="Origin (e.g. DEL)"
            maxLength={3}
            required
            value={originInput}
            onChange={(e) => setOriginInput(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-xs uppercase"
          />
          <input
            type="text"
            placeholder="Destination (e.g. PNQ)"
            maxLength={3}
            required
            value={destInput}
            onChange={(e) => setDestInput(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-xs uppercase"
          />
          <input
            type="text"
            placeholder="Origin City (optional)"
            value={originCityInput}
            onChange={(e) => setOriginCityInput(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
          />
          <input
            type="text"
            placeholder="Dest City (optional)"
            value={destCityInput}
            onChange={(e) => setDestCityInput(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
          />
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-blue-700 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-800"
          >
            <Plus className="h-3.5 w-3.5" /> Add Route
          </button>
        </form>

        {routeMsg && <p className="text-xs font-medium text-emerald-700">{routeMsg}</p>}
        {routeError && <p className="text-xs font-medium text-rose-700">{routeError}</p>}

        {routesQuery.data && (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3 font-semibold">Route</th>
                  <th className="py-2 pr-3 font-semibold">Corridor</th>
                  <th className="py-2 pr-3 font-semibold">Status</th>
                  <th className="py-2 font-semibold">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {routesQuery.data.map((r) => (
                  <tr key={r.id}>
                    <td className="py-2 pr-3 font-mono font-semibold text-slate-800">{r.route_code}</td>
                    <td className="py-2 pr-3 text-slate-600">
                      {r.origin_city} ({r.origin_airport}) → {r.destination_city} ({r.destination_airport})
                    </td>
                    <td className="py-2 pr-3">
                      <span
                        className={`inline-flex rounded-full px-2 py-0.5 text-[11px] font-medium ${
                          r.is_active
                            ? 'bg-emerald-50 text-emerald-700'
                            : 'bg-slate-100 text-slate-500'
                        }`}
                      >
                        {r.is_active ? 'Active' : 'Inactive'}
                      </span>
                    </td>
                    <td className="py-2">
                      <button
                        type="button"
                        onClick={() => void handleToggleRoute(r.id, r.is_active)}
                        className="inline-flex items-center gap-1 rounded border border-slate-200 px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
                      >
                        {r.is_active ? (
                          <>
                            <PowerOff className="h-3 w-3 text-rose-600" /> Deactivate
                          </>
                        ) : (
                          <>
                            <Power className="h-3 w-3 text-emerald-600" /> Activate
                          </>
                        )}
                      </button>
                    </td>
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
