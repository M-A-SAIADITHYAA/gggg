import React, { useState } from 'react';
import { TriboDataPayload, Finding } from '../types';
import { CheckCircle2, BookOpen, Lightbulb, Binary } from 'lucide-react';

interface ProofsViewProps {
  data: TriboDataPayload;
}

export const ProofsView: React.FC<ProofsViewProps> = ({ data }) => {
  const { findings } = data;
  const [selectedCategory, setSelectedCategory] = useState<string>('ALL');

  const categories = ['ALL', ...Array.from(new Set(findings.map((f) => f.category)))];

  const filteredFindings = findings.filter((f) => {
    if (selectedCategory === 'ALL') return true;
    return f.category === selectedCategory;
  });

  return (
    <div className="space-y-6">
      {/* View Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 border-b border-zinc-200 pb-4">
        <div>
          <h2 className="text-lg font-semibold text-zinc-900 tracking-tight">Empirical Findings Proof Suite (F1–F10)</h2>
          <p className="text-xs text-zinc-500 mt-0.5">
            Mathematical formalization and quantitative verification of ten qualitative polymer tribology literature hypotheses.
          </p>
        </div>

        {/* Category Filters */}
        <div className="flex items-center gap-1 overflow-x-auto pb-1 sm:pb-0 text-xs font-mono">
          {categories.map((c) => (
            <button
              key={c}
              onClick={() => setSelectedCategory(c)}
              className={`px-2.5 py-1 rounded transition-colors whitespace-nowrap ${
                selectedCategory === c
                  ? 'bg-zinc-900 text-white font-medium'
                  : 'border border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50'
              }`}
            >
              {c === 'ALL' ? 'All (10)' : c}
            </button>
          ))}
        </div>
      </div>

      {/* Grid of Hypotheses Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {filteredFindings.map((finding) => (
          <div
            key={finding.id}
            className="rounded border border-zinc-200 bg-white p-4 flex flex-col justify-between space-y-3 hover:border-zinc-300 transition-colors"
          >
            {/* Top Row: ID, Name, Status */}
            <div>
              <div className="flex items-center justify-between pb-2 border-b border-zinc-100">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs font-bold text-zinc-900 bg-zinc-100 px-2 py-0.5 rounded border border-zinc-200">
                    {finding.id}
                  </span>
                  <span className="text-[10px] font-mono text-zinc-500 uppercase tracking-wider">
                    {finding.category}
                  </span>
                </div>
                <span className="inline-flex items-center gap-1 text-[10px] font-mono font-medium text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded border border-emerald-100">
                  <CheckCircle2 className="h-3 w-3 text-emerald-600" />
                  {finding.status}
                </span>
              </div>

              <h3 className="text-sm font-semibold text-zinc-900 mt-2.5">
                {finding.name}
              </h3>
              <p className="text-xs text-zinc-600 mt-1 leading-relaxed">
                {finding.shortDesc}
              </p>
            </div>

            {/* Middle: Quantitative Proof Criterion */}
            <div className="rounded border border-zinc-100 bg-zinc-50 p-2.5 space-y-1 font-mono text-xs">
              <span className="text-[10px] uppercase text-zinc-400 font-semibold tracking-wider block">
                Mathematical Verification Proof:
              </span>
              <p className="text-zinc-800 font-sans text-xs leading-relaxed">
                {finding.proof}
              </p>
              <div className="text-[11px] text-zinc-500 pt-1 font-mono flex items-center justify-between">
                <span>Metric:</span>
                <span className="font-semibold text-zinc-900">{finding.metric}</span>
              </div>
            </div>

            {/* Bottom: Materials Compounding Heuristic */}
            <div className="pt-1 text-xs text-zinc-600 border-t border-zinc-100 font-sans">
              <span className="font-semibold text-zinc-900 font-mono text-[11px]">Compounding Rule: </span>
              {finding.heuristic}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
