import React, { useState } from 'react';
import { TriboDataPayload, LeaderboardItem } from '../types';
import { Trophy, HelpCircle, ArrowUpRight, BarChart2 } from 'lucide-react';

interface ModelsViewProps {
  data: TriboDataPayload;
}

export const ModelsView: React.FC<ModelsViewProps> = ({ data }) => {
  const { leaderboard, shapCof, shapWear } = data;
  const [filterTarget, setFilterTarget] = useState<'ALL' | 'CoF' | 'Wear'>('ALL');
  const [activeShapTab, setActiveShapTab] = useState<'CoF' | 'Wear'>('CoF');

  const filteredLeaderboard = leaderboard.filter((item) => {
    if (filterTarget === 'ALL') return true;
    return item.Target === filterTarget;
  });

  return (
    <div className="space-y-6">
      {/* View Header & Filter */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 border-b border-zinc-200 pb-4">
        <div>
          <h2 className="text-lg font-semibold text-zinc-900 tracking-tight">Model Benchmark & Explainable AI (SHAP)</h2>
          <p className="text-xs text-zinc-500 mt-0.5">
            5-Fold cross-validated comparison across 9 regression architectures with strict zero-leakage preprocessing.
          </p>
        </div>

        {/* Filter Pills */}
        <div className="flex items-center gap-1 border border-zinc-200 rounded p-0.5 bg-zinc-50 text-xs font-mono">
          {(['ALL', 'CoF', 'Wear'] as const).map((t) => (
            <button
              key={t}
              onClick={() => setFilterTarget(t)}
              className={`px-2.5 py-1 rounded transition-colors ${
                filterTarget === t
                  ? 'bg-white text-zinc-900 font-semibold shadow-sm border border-zinc-200'
                  : 'text-zinc-500 hover:text-zinc-900'
              }`}
            >
              {t === 'ALL' ? 'All Targets (18)' : t === 'CoF' ? 'CoF (μ)' : 'Wear Rate (log₁₀ kv)'}
            </button>
          ))}
        </div>
      </div>

      {/* High Density Architecture Benchmark Table */}
      <div className="rounded border border-zinc-200 bg-white overflow-hidden">
        <div className="p-3.5 border-b border-zinc-200 flex items-center justify-between bg-zinc-50/50">
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-zinc-900">Leaderboard Rankings</span>
            <span className="text-[10px] text-zinc-400 font-mono">Sorted by Out-of-Fold R²</span>
          </div>
          <span className="text-[11px] text-zinc-500 font-mono">N=1,353 records</span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-zinc-50 border-b border-zinc-200 text-zinc-500 font-mono text-[11px]">
              <tr>
                <th className="py-2.5 px-3 font-medium">Rank</th>
                <th className="py-2.5 px-3 font-medium">Target</th>
                <th className="py-2.5 px-3 font-medium">Model Architecture</th>
                <th className="py-2.5 px-3 font-medium text-right">OOF R²</th>
                <th className="py-2.5 px-3 font-medium text-right">MAE</th>
                <th className="py-2.5 px-3 font-medium text-right">RMSE</th>
                <th className="py-2.5 px-3 font-medium text-right">5-Fold Mean R²</th>
                <th className="py-2.5 px-3 font-medium text-right">5-Fold Std</th>
                <th className="py-2.5 px-3 font-medium text-right">Gain vs Baseline</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100 font-mono tabular-nums text-zinc-700">
              {filteredLeaderboard.map((row, idx) => {
                const isWinner = row.Rank === 1;
                return (
                  <tr
                    key={idx}
                    className={`hover:bg-zinc-50/80 transition-colors ${
                      isWinner ? 'bg-emerald-50/30' : ''
                    }`}
                  >
                    <td className="py-2.5 px-3 text-zinc-400 font-bold">
                      {isWinner ? (
                        <span className="inline-flex items-center gap-1 text-emerald-800 font-semibold">
                          #{row.Rank}
                        </span>
                      ) : (
                        `#${row.Rank}`
                      )}
                    </td>
                    <td className="py-2.5 px-3 text-zinc-600 font-sans">{row.Target}</td>
                    <td className="py-2.5 px-3 font-semibold text-zinc-900 flex items-center gap-1.5">
                      <span>{row.Model}</span>
                      {isWinner && (
                        <span className="text-[9px] uppercase px-1 py-0.2 rounded bg-emerald-100 text-emerald-800 font-mono font-medium">
                          Best
                        </span>
                      )}
                    </td>
                    <td className="py-2.5 px-3 text-right font-bold text-zinc-900">
                      {row.OOF_R2.toFixed(4)}
                    </td>
                    <td className="py-2.5 px-3 text-right text-zinc-600">{row.MAE.toFixed(4)}</td>
                    <td className="py-2.5 px-3 text-right text-zinc-500">{row.RMSE.toFixed(4)}</td>
                    <td className="py-2.5 px-3 text-right text-zinc-600">{row.Fold_R2_Mean.toFixed(4)}</td>
                    <td className="py-2.5 px-3 text-right text-zinc-400">±{row.Fold_R2_Std.toFixed(4)}</td>
                    <td className="py-2.5 px-3 text-right">
                      <span
                        className={`inline-block font-medium ${
                          row.Pct_Gain_over_Baseline > 0
                            ? 'text-emerald-700'
                            : 'text-zinc-400'
                        }`}
                      >
                        {row.Pct_Gain_over_Baseline > 0
                          ? `+${row.Pct_Gain_over_Baseline.toFixed(1)}%`
                          : 'Baseline'}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Global Tree SHAP Interpretability Section */}
      <div className="rounded border border-zinc-200 bg-white p-4 space-y-4">
        <div className="flex items-center justify-between pb-3 border-b border-zinc-100">
          <div>
            <span className="text-xs font-semibold text-zinc-900">Tree SHAP Global Feature Importance</span>
            <p className="text-[11px] text-zinc-500 mt-0.5">
              Exact game-theoretic feature attribution: identifies which physical factors drive predictions up or down.
            </p>
          </div>

          {/* Toggle between CoF and Wear SHAP */}
          <div className="flex items-center gap-1 border border-zinc-200 rounded p-0.5 bg-zinc-50 text-xs font-mono">
            <button
              onClick={() => setActiveShapTab('CoF')}
              className={`px-2.5 py-1 rounded transition-colors ${
                activeShapTab === 'CoF'
                  ? 'bg-white text-zinc-900 font-medium shadow-sm border border-zinc-200'
                  : 'text-zinc-500 hover:text-zinc-900'
              }`}
            >
              CoF Drivers (μ)
            </button>
            <button
              onClick={() => setActiveShapTab('Wear')}
              className={`px-2.5 py-1 rounded transition-colors ${
                activeShapTab === 'Wear'
                  ? 'bg-white text-zinc-900 font-medium shadow-sm border border-zinc-200'
                  : 'text-zinc-500 hover:text-zinc-900'
              }`}
            >
              Wear Drivers (log₁₀ kv)
            </button>
          </div>
        </div>

        {/* SHAP List with restrained bars */}
        <div className="space-y-2.5 pt-1">
          {(activeShapTab === 'CoF' ? shapCof : shapWear).map((item) => {
            const maxVal = activeShapTab === 'CoF' ? 0.09 : 0.5;
            const barWidth = Math.min(100, Math.max(8, (item.importance / maxVal) * 100));

            return (
              <div
                key={item.rank}
                className="rounded border border-zinc-100 bg-zinc-50/50 p-2.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs"
              >
                {/* Feature Name & Rank */}
                <div className="flex items-center gap-2.5 min-w-[220px]">
                  <span className="font-mono text-zinc-400 font-bold text-[11px] w-5">#{item.rank}</span>
                  <div>
                    <span className="font-semibold text-zinc-900">{item.feature}</span>
                    <span className="text-[10px] text-zinc-400 font-mono block">{item.tag}</span>
                  </div>
                </div>

                {/* Bar representation */}
                <div className="flex-1 max-w-xs">
                  <div className="flex justify-between text-[10px] font-mono text-zinc-500 mb-1">
                    <span>Mean |SHAP|</span>
                    <span className="font-semibold text-zinc-800 tabular-nums">{item.importance.toFixed(4)}</span>
                  </div>
                  <div className="w-full bg-zinc-200 h-1.5 rounded-full overflow-hidden">
                    <div
                      className="bg-zinc-800 h-full rounded-full"
                      style={{ width: `${barWidth}%` }}
                    />
                  </div>
                </div>

                {/* Physics Impact Note */}
                <div className="sm:max-w-xs text-[11px] text-zinc-600 font-sans">
                  <span className="font-mono text-[10px] text-zinc-400 uppercase tracking-wider block">Impact:</span>
                  {item.note}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};
