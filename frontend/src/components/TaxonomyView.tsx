import React from 'react';
import { TriboDataPayload } from '../types';
import { Binary, Layers, Check } from 'lucide-react';

interface TaxonomyViewProps {
  data: TriboDataPayload;
}

export const TaxonomyView: React.FC<TaxonomyViewProps> = ({ data }) => {
  const { taxonomy } = data;
  const totalFeatureCount = taxonomy.reduce((acc, cat) => acc + cat.count, 0);

  return (
    <div className="space-y-6">
      {/* View Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 border-b border-zinc-200 pb-4">
        <div>
          <h2 className="text-lg font-semibold text-zinc-900 tracking-tight">80-Feature Domain Taxonomy & Physics Engineering</h2>
          <p className="text-xs text-zinc-500 mt-0.5">
            Systematic feature transformation space spanning stoichiometry, particulate packing, flash heating, and kinematics.
          </p>
        </div>

        {/* Feature count badge */}
        <div className="flex items-center gap-2 border border-zinc-200 rounded px-3 py-1 bg-white text-xs font-mono">
          <span className="text-zinc-500">Total Dimensions:</span>
          <span className="font-bold text-zinc-900 tabular-nums">{totalFeatureCount} Features</span>
          <span className="text-zinc-300">|</span>
          <span className="text-zinc-500">13 Categories</span>
        </div>
      </div>

      {/* High Density Category Table */}
      <div className="rounded border border-zinc-200 bg-white overflow-hidden">
        <table className="w-full text-left text-xs">
          <thead className="bg-zinc-50 border-b border-zinc-200 text-zinc-500 font-mono text-[11px]">
            <tr>
              <th className="py-2.5 px-3 font-medium w-48">Feature Category</th>
              <th className="py-2.5 px-3 font-medium text-right w-20">Count</th>
              <th className="py-2.5 px-3 font-medium">Engineered Feature Attributes</th>
              <th className="py-2.5 px-3 font-medium w-80">Tribological Engineering Rationale</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-100 text-zinc-700">
            {taxonomy.map((cat, idx) => (
              <tr key={idx} className="hover:bg-zinc-50/80 transition-colors">
                <td className="py-3 px-3 font-semibold text-zinc-900 align-top">
                  {cat.category}
                </td>
                <td className="py-3 px-3 text-right font-mono font-bold text-zinc-800 align-top tabular-nums">
                  {cat.count}
                </td>
                <td className="py-3 px-3 align-top font-mono text-[11px] text-zinc-600">
                  <div className="flex flex-wrap gap-1">
                    {cat.features.map((f, fi) => (
                      <span
                        key={fi}
                        className="rounded border border-zinc-200 bg-zinc-50 px-1.5 py-0.5 text-zinc-700"
                      >
                        {f}
                      </span>
                    ))}
                  </div>
                </td>
                <td className="py-3 px-3 align-top text-xs text-zinc-600 leading-relaxed font-sans">
                  {cat.rationale}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
