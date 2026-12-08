import React from 'react';
import {
  Activity,
  BarChart3,
  BookOpen,
  CloudDownload,
  GitCompare,
  LayoutDashboard,
  MapPin,
  ShieldCheck,
} from 'lucide-react';
import type { SourceScope } from '../types/api';
import { SourceScopeSelector } from './SourceScopeSelector';

export type PageKey =
  | 'overview'
  | 'routes'
  | 'index'
  | 'collection'
  | 'quality'
  | 'sensitivity'
  | 'methodology';

interface LayoutProps {
  activePage: PageKey;
  onNavigate: (page: PageKey) => void;
  sourceScope: SourceScope;
  onSourceScopeChange: (scope: SourceScope) => void;
  children: React.ReactNode;
}

const NAV_ITEMS: { key: PageKey; label: string; icon: React.ReactNode }[] = [
  { key: 'overview', label: 'Overview Dashboard', icon: <LayoutDashboard className="h-4 w-4" /> },
  { key: 'routes', label: 'Route Analysis', icon: <MapPin className="h-4 w-4" /> },
  { key: 'index', label: 'Index Analysis', icon: <BarChart3 className="h-4 w-4" /> },
  { key: 'collection', label: 'Data Collection', icon: <CloudDownload className="h-4 w-4" /> },
  { key: 'quality', label: 'Data Quality', icon: <ShieldCheck className="h-4 w-4" /> },
  { key: 'sensitivity', label: 'Outlier Sensitivity', icon: <GitCompare className="h-4 w-4" /> },
  { key: 'methodology', label: 'Methodology', icon: <BookOpen className="h-4 w-4" /> },
];

export const Layout: React.FC<LayoutProps> = ({
  activePage,
  onNavigate,
  sourceScope,
  onSourceScopeChange,
  children,
}) => {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col lg:flex-row">
      {/* Sidebar */}
      <aside className="w-full lg:w-64 shrink-0 border-b lg:border-b-0 lg:border-r border-slate-200 bg-slate-900 text-slate-100">
        <div className="p-5 border-b border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-600 text-white">
              <Activity className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-sm font-bold leading-tight text-white">
                Airfare CPI Index
              </h1>
              <p className="text-[11px] text-slate-400">SIH26056 • MoSPI • CSE-276</p>
            </div>
          </div>
        </div>

        <nav className="p-3 space-y-1 flex lg:flex-col overflow-x-auto lg:overflow-visible">
          {NAV_ITEMS.map((item) => {
            const active = activePage === item.key;
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => onNavigate(item.key)}
                className={`flex items-center gap-2.5 whitespace-nowrap rounded-lg px-3 py-2.5 text-sm font-medium transition w-full text-left ${
                  active
                    ? 'bg-blue-600 text-white shadow-sm'
                    : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                }`}
              >
                {item.icon}
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="hidden lg:block p-4 mt-auto border-t border-slate-800 text-[11px] text-slate-400 space-y-1">
          <p className="font-semibold text-slate-300">Primary Provider: Ignav API</p>
          <p>Market: India (IN / INR)</p>
          <p>30-min upstream cache policy respected via observed_at.</p>
        </div>
      </aside>

      {/* Main content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-10 border-b border-slate-200 bg-white/95 backdrop-blur px-6 py-3.5">
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
            <div>
              <p className="text-xs font-medium text-slate-500">
                Ministry of Statistics and Programme Implementation (MoSPI) — CPI Augmentation Prototype
              </p>
            </div>
            <SourceScopeSelector value={sourceScope} onChange={onSourceScopeChange} />
          </div>
        </header>

        <main className="flex-1 p-6 max-w-7xl w-full mx-auto space-y-6">{children}</main>
      </div>
    </div>
  );
};
