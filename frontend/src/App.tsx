import React, { useState, useEffect } from 'react';
import rawData from './data/triboData.json';
import { TriboDataPayload } from './types';
import { Header } from './components/Header';
import { Sidebar } from './components/Sidebar';
import { OverviewView } from './components/OverviewView';
import { SimulatorView } from './components/SimulatorView';
import { OptimizerView } from './components/OptimizerView';
import { ModelsView } from './components/ModelsView';
import { DatasetView } from './components/DatasetView';
import { ProofsView } from './components/ProofsView';
import { TaxonomyView } from './components/TaxonomyView';
import { ErrorBoundary } from './components/ErrorBoundary';
import { RefreshCw } from 'lucide-react';

const data = rawData as unknown as TriboDataPayload;

export function App() {
  const [activeTab, setActiveTab] = useState<string>('overview');
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [, setSelectedRecipe] = useState<unknown>(null);

  // Subtle tab transition simulation without flashy animations
  const handleTabChange = (tab: string) => {
    if (tab === activeTab) return;
    setIsLoading(true);
    setActiveTab(tab);
    setTimeout(() => {
      setIsLoading(false);
    }, 120); // 120ms lightweight state update
  };

  return (
    <div className="flex h-screen w-full bg-[#fcfcfd] text-zinc-900 overflow-hidden font-sans">
      {/* 1. Left Sidebar (Fixed 240px width, high information density) */}
      <Sidebar
        activeTab={activeTab}
        setActiveTab={handleTabChange}
        meta={data.meta}
      />

      {/* 2. Main Content Canvas */}
      <div className="flex-1 flex flex-col min-w-0 h-full overflow-hidden">
        {/* Sticky Top Header (56px) */}
        <Header meta={data.meta} activeTab={activeTab} />

        {/* Scrollable Viewport */}
        <main className="flex-1 overflow-y-auto px-6 py-5">
          <div className="max-w-7xl mx-auto w-full">
            {isLoading ? (
              <div className="py-24 flex flex-col items-center justify-center space-y-3">
                <div className="h-5 w-5 animate-spin rounded-full border-2 border-zinc-200 border-t-zinc-800" />
                <span className="text-xs font-mono text-zinc-400">Loading module state...</span>
              </div>
            ) : (
              <ErrorBoundary key={activeTab}>
                {activeTab === 'overview' && (
                  <OverviewView data={data} setActiveTab={handleTabChange} />
                )}
                {activeTab === 'simulator' && (
                  <SimulatorView data={data} />
                )}
                {activeTab === 'optimizer' && (
                  <OptimizerView onSelectRecipe={setSelectedRecipe} />
                )}
                {activeTab === 'models' && (
                  <ModelsView data={data} />
                )}
                {activeTab === 'dataset' && (
                  <DatasetView data={data} />
                )}
                {activeTab === 'proofs' && (
                  <ProofsView data={data} />
                )}
                {activeTab === 'taxonomy' && (
                  <TaxonomyView data={data} />
                )}
              </ErrorBoundary>
            )}
          </div>
        </main>
      </div>
    </div>
  );
}

export default App;
