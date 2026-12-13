import React from 'react';
import { TriboDataPayload } from '../types';
import { ArrowUpRight, ArrowRight, ShieldCheck, AlertCircle, Sparkles, CheckCircle2 } from 'lucide-react';

interface OverviewViewProps {
  data: TriboDataPayload;
  setActiveTab: (tab: string) => void;
}

export const OverviewView: React.FC<OverviewViewProps> = ({ data, setActiveTab }) => {
  const { kpiSummary, narratives, leaderboard, findings } = data;

  return (
    <div className="space-y-6">
      {/* Page Header Title & Subtext */}
      <div>
        <h2 className="text-lg font-semibold text-zinc-900 tracking-tight">Executive Performance & System Health</h2>
        <p className="text-xs text-zinc-500 mt-0.5">
          Dual-target machine learning benchmark and physics validation across 1,353 standardized sliding wear observations.
        </p>
      </div>

      {/* KPI Stat Row: High density, tabular numbers, small delta chip */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {/* KPI 1: CoF Model */}
        <div className="rounded border border-zinc-200 bg-white p-3.5 flex flex-col justify-between">
          <div className="flex items-center justify-between text-xs text-zinc-500">
            <span>CoF Accuracy (OOF R²)</span>
            <span className="font-mono text-[10px] text-zinc-400">XGBoost Tuned</span>
          </div>
          <div className="mt-2 flex items-baseline justify-between">
            <span className="font-mono text-2xl font-bold tabular-nums text-zinc-900">
              {kpiSummary.cof.r2.toFixed(4)}
            </span>
            <span className="inline-flex items-center text-xs font-mono font-medium text-emerald-700 bg-emerald-50 px-1.5 py-0.5 rounded border border-emerald-100">
              {kpiSummary.cof.deltaR2}
            </span>
          </div>
          <div className="mt-2 text-[11px] text-zinc-500 flex justify-between font-mono">
            <span>MAE: {kpiSummary.cof.mae.toFixed(4)} μ</span>
            <span className="text-zinc-400">Baseline: {kpiSummary.cof.baselineR2.toFixed(4)}</span>
          </div>
        </div>

        {/* KPI 2: Wear Rate Model */}
        <div className="rounded border border-zinc-200 bg-white p-3.5 flex flex-col justify-between">
          <div className="flex items-center justify-between text-xs text-zinc-500">
            <span>Wear Rate (OOF R²)</span>
            <span className="font-mono text-[10px] text-zinc-400">CatBoost Tuned</span>
          </div>
          <div className="mt-2 flex items-baseline justify-between">
            <span className="font-mono text-2xl font-bold tabular-nums text-zinc-900">
              {kpiSummary.wear.r2.toFixed(4)}
            </span>
            <span className="inline-flex items-center text-xs font-mono font-medium text-emerald-700 bg-emerald-50 px-1.5 py-0.5 rounded border border-emerald-100">
              {kpiSummary.wear.deltaR2}
            </span>
          </div>
          <div className="mt-2 text-[11px] text-zinc-500 flex justify-between font-mono">
            <span>MAE: {kpiSummary.wear.mae.toFixed(4)} log₁₀</span>
            <span className="text-zinc-400">Baseline: {kpiSummary.wear.baselineR2.toFixed(4)}</span>
          </div>
        </div>

        {/* KPI 3: Target Orthogonality */}
        <div className="rounded border border-zinc-200 bg-white p-3.5 flex flex-col justify-between">
          <div className="flex items-center justify-between text-xs text-zinc-500">
            <span>Target Orthogonality (r)</span>
            <span className="font-mono text-[10px] text-zinc-400">N=957 pairs</span>
          </div>
          <div className="mt-2 flex items-baseline justify-between">
            <span className="font-mono text-2xl font-bold tabular-nums text-zinc-900">
              {kpiSummary.physics.orthogonality.toFixed(4)}
            </span>
            <span className="inline-flex items-center text-xs font-mono font-medium text-zinc-700 bg-zinc-100 px-1.5 py-0.5 rounded border border-zinc-200">
              Decoupled
            </span>
          </div>
          <div className="mt-2 text-[11px] text-zinc-500 flex justify-between font-mono">
            <span>p &lt; 0.0001</span>
            <span className="text-zinc-400">Uncorrelated mechanisms</span>
          </div>
        </div>

        {/* KPI 4: Pareto Synergy Ratio */}
        <div className="rounded border border-zinc-200 bg-white p-3.5 flex flex-col justify-between">
          <div className="flex items-center justify-between text-xs text-zinc-500">
            <span>Optimal Pareto Window</span>
            <span className="font-mono text-[10px] text-zinc-400">R_lub/fiber</span>
          </div>
          <div className="mt-2 flex items-baseline justify-between">
            <span className="font-mono text-xl font-bold tabular-nums text-zinc-900">
              0.25 – 0.60
            </span>
            <span className="inline-flex items-center text-xs font-mono font-medium text-emerald-700 bg-emerald-50 px-1.5 py-0.5 rounded border border-emerald-100">
              Verified
            </span>
          </div>
          <div className="mt-2 text-[11px] text-zinc-500 flex justify-between font-mono">
            <span>Tg Threshold: 50°C</span>
            <span className="text-zinc-400">PA66 ΔTm: +40°C</span>
          </div>
        </div>
      </div>

      {/* Narrative Insight Boxes: Data-derived insights without marketing fluff */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {narratives.map((item, idx) => {
          const badgeStyles = {
            positive: 'text-emerald-700 bg-emerald-50 border-emerald-200',
            warning: 'text-amber-700 bg-amber-50 border-amber-200',
            neutral: 'text-zinc-700 bg-zinc-100 border-zinc-200',
            error: 'text-rose-700 bg-rose-50 border-rose-200',
          }[item.type] || 'text-zinc-700 bg-zinc-100 border-zinc-200';

          return (
            <div key={idx} className="rounded border border-zinc-200 bg-white p-4 flex flex-col justify-between space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-zinc-900">{item.title}</span>
                <span className={`text-[10px] font-mono font-medium px-1.5 py-0.5 rounded border ${badgeStyles}`}>
                  {item.badge}
                </span>
              </div>
              <p className="text-xs text-zinc-600 leading-relaxed font-sans">
                {item.text}
              </p>
            </div>
          );
        })}
      </div>

      {/* Two Column Grid: Top Model Leaderboard & Core Empirical Findings */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left: Model Benchmark Summary */}
        <div className="rounded border border-zinc-200 bg-white flex flex-col overflow-hidden">
          <div className="p-3.5 border-b border-zinc-200 flex items-center justify-between bg-zinc-50/50">
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold text-zinc-900">Leaderboard Highlights</span>
              <span className="text-[10px] text-zinc-400 font-mono">5-Fold Random CV</span>
            </div>
            <button
              onClick={() => setActiveTab('models')}
              className="text-xs font-medium text-zinc-600 hover:text-zinc-900 inline-flex items-center gap-1 transition-colors"
            >
              <span>Full Benchmark (18)</span>
              <ArrowRight className="h-3 w-3" />
            </button>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-zinc-50 border-b border-zinc-200 text-zinc-500 font-mono text-[11px]">
                <tr>
                  <th className="py-2 px-3 font-medium">Target</th>
                  <th className="py-2 px-3 font-medium">Architecture</th>
                  <th className="py-2 px-3 font-medium text-right">OOF R²</th>
                  <th className="py-2 px-3 font-medium text-right">MAE</th>
                  <th className="py-2 px-3 font-medium text-right">Delta vs Ridge</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 font-mono tabular-nums text-zinc-700">
                {leaderboard.slice(0, 6).map((m, idx) => (
                  <tr key={idx} className="hover:bg-zinc-50/80 transition-colors">
                    <td className="py-2 px-3 text-zinc-500 font-sans">{m.Target}</td>
                    <td className="py-2 px-3 font-semibold text-zinc-900">{m.Model}</td>
                    <td className="py-2 px-3 text-right font-medium text-emerald-700">{m.OOF_R2.toFixed(4)}</td>
                    <td className="py-2 px-3 text-right text-zinc-600">{m.MAE.toFixed(4)}</td>
                    <td className="py-2 px-3 text-right text-zinc-500">+{m.Pct_Gain_over_Baseline.toFixed(1)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Right: Scientific Hypotheses Proofs (F1 to F10) */}
        <div className="rounded border border-zinc-200 bg-white flex flex-col overflow-hidden">
          <div className="p-3.5 border-b border-zinc-200 flex items-center justify-between bg-zinc-50/50">
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold text-zinc-900">Empirical Literature Hypotheses</span>
              <span className="text-[10px] text-zinc-400 font-mono">F1–F10 Validation</span>
            </div>
            <button
              onClick={() => setActiveTab('proofs')}
              className="text-xs font-medium text-zinc-600 hover:text-zinc-900 inline-flex items-center gap-1 transition-colors"
            >
              <span>View All Proofs</span>
              <ArrowRight className="h-3 w-3" />
            </button>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-zinc-50 border-b border-zinc-200 text-zinc-500 font-mono text-[11px]">
                <tr>
                  <th className="py-2 px-3 font-medium">ID</th>
                  <th className="py-2 px-3 font-medium">Scientific Finding</th>
                  <th className="py-2 px-3 font-medium">Quantitative Proof Metric</th>
                  <th className="py-2 px-3 font-medium text-right">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 text-zinc-700 text-xs">
                {findings.slice(0, 6).map((f) => (
                  <tr key={f.id} className="hover:bg-zinc-50/80 transition-colors">
                    <td className="py-2 px-3 font-mono font-bold text-zinc-900">{f.id}</td>
                    <td className="py-2 px-3 font-medium text-zinc-800">{f.name}</td>
                    <td className="py-2 px-3 text-zinc-500 font-mono text-[11px] truncate max-w-[200px]" title={f.proof}>
                      {f.metric}
                    </td>
                    <td className="py-2 px-3 text-right">
                      <span className="inline-flex items-center gap-1 text-[10px] font-mono font-medium text-emerald-700 bg-emerald-50 px-1.5 py-0.5 rounded border border-emerald-100">
                        {f.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};
