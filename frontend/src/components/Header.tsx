import React from 'react';
import { Download, Copy, Check, Database, Cpu } from 'lucide-react';
import { Meta } from '../types';

interface HeaderProps {
  meta: Meta;
  activeTab: string;
}

export const Header: React.FC<HeaderProps> = ({ meta, activeTab }) => {
  const [copied, setCopied] = React.useState(false);

  const handleCopyJSON = () => {
    navigator.clipboard.writeText(JSON.stringify(meta, null, 2));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleExportCSV = () => {
    // Generate simple metadata CSV
    const csvContent = "data:text/csv;charset=utf-8," + 
      "Key,Value\n" +
      `System,${meta.projectName}\n` +
      `Environment,${meta.environment}\n` +
      `Model_Version,${meta.modelVersion}\n` +
      `Validated_Records,${meta.totalTests}\n` +
      `Curated_Papers,${meta.totalPapers}\n` +
      `Feature_Dimensions,${meta.totalFeatures}\n` +
      `Sync_Timestamp,${meta.syncTimestamp}\n`;
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement("a");
    link.setAttribute("href", encodedUri);
    link.setAttribute("download", `triboengine_meta_${Date.now()}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  const tabLabels: Record<string, string> = {
    overview: 'Overview & System Health',
    simulator: 'Virtual Tribometer & Formulation Simulator',
    optimizer: 'Inverse Formulation Optimizer (NSGA-II + TOPSIS)',
    models: 'Model Benchmark & SHAP Interpretability',
    dataset: 'Curated Literature Dataset Browser',
    proofs: 'Empirical Hypotheses Proofs (F1–F10)',
    taxonomy: '80-Feature Physics Taxonomy',
  };

  return (
    <header className="sticky top-0 z-30 flex h-14 w-full items-center justify-between border-b border-zinc-200 bg-white px-6">
      {/* Left: Breadcrumbs & Context */}
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-2">
          <span className="font-semibold text-zinc-900 tracking-tight text-sm">TriboEngine</span>
          <span className="text-zinc-300 font-normal">/</span>
          <span className="text-xs font-mono text-zinc-500 bg-zinc-100 px-1.5 py-0.5 rounded border border-zinc-200">
            {meta.modelVersion}
          </span>
        </div>
        <span className="text-zinc-300">/</span>
        <h1 className="text-sm font-medium text-zinc-600 truncate">
          {tabLabels[activeTab] || 'Overview'}
        </h1>
      </div>

      {/* Right: Operational Status & System Actions */}
      <div className="flex items-center gap-3">
        {/* Quick status pill */}
        <div className="hidden sm:flex items-center gap-2 border border-zinc-200 rounded px-2.5 py-1 text-xs text-zinc-600 bg-zinc-50">
          <span className="flex h-1.5 w-1.5 rounded-full bg-emerald-600" />
          <span className="text-zinc-500">Pipeline:</span>
          <span className="font-mono tabular-nums text-zinc-700">1,353 records</span>
          <span className="text-zinc-300">|</span>
          <span className="font-mono tabular-nums text-zinc-700">80 feats</span>
        </div>

        {/* Action: Copy JSON */}
        <button
          onClick={handleCopyJSON}
          className="inline-flex items-center gap-1.5 rounded border border-zinc-200 bg-white px-2.5 py-1 text-xs font-medium text-zinc-700 hover:bg-zinc-50 hover:text-zinc-900 active:bg-zinc-100 transition-colors"
          title="Copy system metadata to clipboard"
        >
          {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5 text-zinc-500" />}
          <span>{copied ? 'Copied' : 'Metadata'}</span>
        </button>

        {/* Action: Export CSV */}
        <button
          onClick={handleExportCSV}
          className="inline-flex items-center gap-1.5 rounded border border-zinc-900 bg-zinc-900 px-2.5 py-1 text-xs font-medium text-white hover:bg-zinc-800 active:bg-zinc-950 transition-colors"
        >
          <Download className="h-3.5 w-3.5 text-zinc-300" />
          <span>Export Summary</span>
        </button>
      </div>
    </header>
  );
};
