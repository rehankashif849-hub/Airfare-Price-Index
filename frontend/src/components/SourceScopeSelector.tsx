import React from 'react';
import { AlertTriangle, CheckCircle2, Database } from 'lucide-react';
import type { SourceScope } from '../types/api';

interface SourceScopeSelectorProps {
  value: SourceScope;
  onChange: (scope: SourceScope) => void;
}

const SCOPE_OPTIONS: { value: SourceScope; label: string; badge: string }[] = [
  { value: 'real_combined', label: 'Real Data (Ignav + CSV)', badge: 'Real' },
  { value: 'live_api', label: 'Ignav Live API Only', badge: 'Primary API' },
  { value: 'csv', label: 'CSV Imports Only', badge: 'CSV' },
  { value: 'synthetic', label: 'Synthetic Benchmark', badge: 'Non-Real' },
];

export const SourceScopeSelector: React.FC<SourceScopeSelectorProps> = ({ value, onChange }) => {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
        <Database className="h-3.5 w-3.5" />
        Data Scope:
      </span>
      <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1 shadow-sm">
        {SCOPE_OPTIONS.map((opt) => {
          const active = value === opt.value;
          const isSynth = opt.value === 'synthetic';
          return (
            <button
              key={opt.value}
              type="button"
              onClick={() => onChange(opt.value)}
              className={`rounded-md px-3 py-1.5 text-xs font-medium transition ${
                active
                  ? isSynth
                    ? 'bg-amber-600 text-white shadow-sm'
                    : 'bg-blue-700 text-white shadow-sm'
                  : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              {opt.label}
            </button>
          );
        })}
      </div>
      {value === 'synthetic' ? (
        <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-100 px-3 py-1 text-xs font-semibold text-amber-800 border border-amber-300">
          <AlertTriangle className="h-3.5 w-3.5" />
          Synthetic Benchmark Only (Isolated from Real CPI Data)
        </span>
      ) : (
        <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700 border border-emerald-200">
          <CheckCircle2 className="h-3.5 w-3.5" />
          Strict Real-Data Isolation Active
        </span>
      )}
    </div>
  );
};
