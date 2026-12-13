import React from 'react';
import {
  LayoutDashboard,
  FlaskConical,
  Target,
  BarChart3,
  Database,
  CheckCircle2,
  Binary,
  Layers,
  CircleDot
} from 'lucide-react';
import { Meta } from '../types';

interface SidebarProps {
  activeTab: string;
  setActiveTab: (tab: string) => void;
  meta: Meta;
}

export const Sidebar: React.FC<SidebarProps> = ({ activeTab, setActiveTab, meta }) => {
  const navSections = [
    {
      title: 'ANALYTICS & INFERENCE',
      items: [
        { id: 'overview', label: 'Executive Overview', icon: LayoutDashboard },
        { id: 'simulator', label: 'Virtual Tribometer', icon: FlaskConical },
        { id: 'optimizer', label: 'Inverse Optimizer (NSGA-II)', icon: Target },
        { id: 'models', label: 'Model Benchmark & SHAP', icon: BarChart3 },
      ],
    },
    {
      title: 'DATA & EMPIRICAL PROOFS',
      items: [
        { id: 'dataset', label: 'Curated Dataset (1,353)', icon: Database },
        { id: 'proofs', label: 'Scientific Proofs (F1–F10)', icon: CheckCircle2 },
        { id: 'taxonomy', label: '80-Feature Taxonomy', icon: Binary },
      ],
    },
  ];

  return (
    <aside className="w-60 flex-shrink-0 border-r border-zinc-200 bg-white flex flex-col justify-between select-none">
      {/* Top Branding & Nav */}
      <div className="flex flex-col">
        {/* Brand Bar */}
        <div className="h-14 flex items-center px-5 border-b border-zinc-200 gap-2.5">
          <div className="flex h-6 w-6 items-center justify-center rounded bg-zinc-900 text-white font-mono text-xs font-bold">
            T
          </div>
          <div className="flex flex-col">
            <span className="text-xs font-semibold text-zinc-900 tracking-tight leading-none">
              TriboEngine
            </span>
            <span className="text-[10px] text-zinc-400 font-mono tracking-tight mt-0.5">
              Internal Analytics
            </span>
          </div>
        </div>

        {/* Navigation Sections */}
        <div className="py-4 px-3 space-y-6">
          {navSections.map((section) => (
            <div key={section.title} className="space-y-1">
              <div className="px-2 pb-1.5 text-[10px] font-semibold text-zinc-400 uppercase tracking-wider font-mono">
                {section.title}
              </div>
              {section.items.map((item) => {
                const Icon = item.icon;
                const isActive = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    onClick={() => setActiveTab(item.id)}
                    className={`w-full flex items-center gap-2.5 px-2.5 py-1.5 rounded text-xs transition-colors duration-150 text-left ${
                      isActive
                        ? 'bg-zinc-100 text-zinc-900 font-medium'
                        : 'text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900'
                    }`}
                  >
                    <Icon className={`h-4 w-4 flex-shrink-0 ${isActive ? 'text-zinc-900' : 'text-zinc-400'}`} />
                    <span className="truncate">{item.label}</span>
                  </button>
                );
              })}
            </div>
          ))}
        </div>
      </div>

      {/* Bottom System Metadata */}
      <div className="p-3 border-t border-zinc-200 bg-zinc-50">
        <div className="rounded border border-zinc-200 bg-white p-2.5 text-[11px] font-mono space-y-1.5">
          <div className="flex items-center justify-between pb-1 border-b border-zinc-100">
            <span className="text-zinc-400 uppercase tracking-wider text-[9px]">Cluster State</span>
            <span className="inline-flex items-center gap-1 text-[10px] text-emerald-700 bg-emerald-50 px-1.5 py-0.2 rounded font-medium">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-600"></span>
              Healthy
            </span>
          </div>
          <div className="flex justify-between text-zinc-500">
            <span>ENV</span>
            <span className="text-zinc-800">{meta.environment}</span>
          </div>
          <div className="flex justify-between text-zinc-500">
            <span>REPLICA</span>
            <span className="text-zinc-800">{meta.replicaStatus}</span>
          </div>
          <div className="flex justify-between text-zinc-500">
            <span>MODEL</span>
            <span className="text-zinc-800">{meta.modelVersion}</span>
          </div>
          <div className="flex justify-between text-zinc-500 pt-0.5 border-t border-zinc-100 text-[10px]">
            <span>SYNC</span>
            <span className="text-zinc-500 tabular-nums">{meta.syncTimestamp.split(' ')[0]}</span>
          </div>
        </div>
      </div>
    </aside>
  );
};
