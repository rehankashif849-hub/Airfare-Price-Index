import React from 'react';

export const MethodologyPage: React.FC = () => {
  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Methodology &amp; Academic Integrity</h2>
        <p className="text-sm text-slate-500">
          Statistical and engineering documentation for Problem Statement SIH26056 (MoSPI) — CSE-276 CA1.
        </p>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-2">
        <h3 className="text-base font-bold text-slate-900">1. Data Collection Process (Ignav API)</h3>
        <p className="text-sm text-slate-700 leading-relaxed">
          This prototype uses the <strong>Ignav Flight Prices API</strong> (
          <code>POST https://ignav.com/api/fares/one-way</code>) as its primary structured external
          provider with <code>market=&quot;IN&quot;</code> for Indian Rupee (INR) pricing. Rather than
          brittle HTML scraping of airline portals, structured itinerary JSON payloads are retrieved
          on-demand via user-initiated requests to respect free-tier API quotas.
        </p>
        <p className="text-xs text-slate-600">
          <strong>Freshness &amp; Reuse Caveat:</strong> Per Ignav documentation, fare results may be
          reused/cached upstream for up to 30 minutes. Every saved observation records the API&apos;s{' '}
          <code>observed_at</code> UTC timestamp alongside the local retrieval timestamp.
        </p>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-2">
        <h3 className="text-base font-bold text-slate-900">2. Data Preprocessing &amp; Cleaning</h3>
        <p className="text-sm text-slate-700 leading-relaxed">
          All raw API responses and CSV imports are preserved verbatim in SQLite for auditability. The
          cleaning pipeline evaluates missing required fields, non-positive fares, currency mismatches
          (expected INR), route consistency, and SHA-256 fingerprint duplicates without deleting raw rows.
        </p>
        <ul className="list-disc pl-5 text-xs text-slate-700 space-y-1">
          <li>
            <strong>Tukey IQR Rule:</strong> Outliers are values outside{' '}
            <code>[Q1 - 1.5 * IQR, Q3 + 1.5 * IQR]</code>.
          </li>
          <li>
            <strong>Median Absolute Deviation (MAD):</strong> Scale-robust outlier detection using{' '}
            <code>Median +/- 3.5 * (1.4826 * MAD)</code>.
          </li>
        </ul>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-3">
        <h3 className="text-base font-bold text-slate-900">3. Price Index Formulas</h3>
        <div className="rounded-lg bg-slate-50 p-4 text-xs font-mono text-slate-800 space-y-2">
          <p>
            <strong>Method 1 — Arithmetic Mean Index:</strong> I_Mean(t/0) = (Mean_t / Mean_0) × 100
          </p>
          <p>
            <strong>Method 2 — Jevons Index (Matched-Route Geometric Mean):</strong> I_Jevons(t/0) =
            100 × exp((1 / N) × Σ ln(P_r,t / P_r,0)) for matched routes r ∈ M
          </p>
        </div>
        <p className="text-sm text-slate-700 leading-relaxed">
          The <strong>Jevons Index</strong> is aligned with international CPI elementary aggregate
          standards because it satisfies time-reversal symmetry and dampens distortion from extreme
          short-notice airfare spikes compared to simple arithmetic averages.
        </p>
      </section>

      <section className="rounded-xl border border-amber-200 bg-amber-50 p-6 space-y-2">
        <h3 className="text-base font-bold text-amber-950">4. Limitations &amp; Source Separation</h3>
        <ul className="list-disc pl-5 text-xs text-amber-900 space-y-1.5">
          <li>
            <strong>Strict Source Isolation:</strong> Live Ignav API observations, CSV imports, and
            Synthetic Benchmark records are stored with explicit source flags and are never silently
            combined.
          </li>
          <li>
            <strong>Coverage Limitations:</strong> Ignav does not guarantee coverage of every Indian
            domestic carrier or regional airport on every date.
          </li>
          <li>
            <strong>No Fabricated Real Data:</strong> Missing itinerary fields (e.g. flight numbers or
            stops) are stored as null rather than guessed. Synthetic benchmark rows are strictly labelled{' '}
            <code>is_synthetic=true</code>.
          </li>
        </ul>
      </section>
    </div>
  );
};
