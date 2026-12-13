import React, { useState, useEffect, useMemo, useCallback } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Download,
  Play,
  RotateCcw,
  Target,
} from 'lucide-react';
import { DutyConfig, GuardSummary, OptimizeResponse, ParetoCandidate } from '../types';

interface OptimizerViewProps {
  onSelectRecipe?: (recipe: (ParetoCandidate & DutyConfig) | null) => void;
}

type PriorityPreset =
  | 'Low-Friction Bearing 70/30'
  | 'Balanced 50/50'
  | 'Heavy-Duty Gear 30/70'
  | 'Custom';

const DEFAULT_DUTY: DutyConfig = {
  load_N: 50,
  speed_ms: 1.0,
  distance_m: 1000,
  temperature_C: 25,
  humidity_pct: 50,
  environment: 'dry',
  counterface: 'steel',
  test_type: 'PoD',
  fabrication: 'injection',
};

const DEFAULT_GUARD: GuardSummary = {
  k: 5,
  alpha: 0.05,
  n_train_ad: 1202,
  p95: 0.8125,
  p99: 2.6654,
  q_cof: 0.0864,
  q_wear: 0.8113,
  coverage_cof: 0.9509,
  coverage_wear: 0.9511,
};

function rankParetoTopsisClient(
  candidates: ParetoCandidate[],
  wCof: number,
  wWear: number
): ParetoCandidate[] {
  if (candidates.length === 0) return [];

  const wcRaw = Math.max(0, wCof);
  const wwRaw = Math.max(0, wWear);
  const wSum = wcRaw + wwRaw;
  const wc = wSum > 1e-12 ? wcRaw / wSum : 0.5;
  const ww = wSum > 1e-12 ? wwRaw / wSum : 0.5;

  const cofs = candidates.map((c) => c.pred_cof);
  const wears = candidates.map((c) => c.pred_log10_wear);

  const cMin = Math.min(...cofs);
  const cMax = Math.max(...cofs);
  const wMin = Math.min(...wears);
  const wMax = Math.max(...wears);

  const cSpan = cMax - cMin;
  const wSpan = wMax - wMin;

  const v1Arr = cofs.map((c) => wc * (cSpan > 1e-12 ? (c - cMin) / cSpan : 0));
  const v2Arr = wears.map((w) => ww * (wSpan > 1e-12 ? (w - wMin) / wSpan : 0));

  const v1Best = Math.min(...v1Arr);
  const v1Worst = Math.max(...v1Arr);
  const v2Best = Math.min(...v2Arr);
  const v2Worst = Math.max(...v2Arr);

  const scored = candidates.map((cand, idx) => {
    const sPlus = Math.hypot(v1Arr[idx] - v1Best, v2Arr[idx] - v2Best);
    const sMinus = Math.hypot(v1Arr[idx] - v1Worst, v2Arr[idx] - v2Worst);
    const denom = sPlus + sMinus;
    const score = denom > 1e-12 ? sMinus / denom : 1.0;
    return {
      ...cand,
      topsis_score: Number(score.toFixed(6)),
    };
  });

  scored.sort((a, b) => {
    if (b.topsis_score !== a.topsis_score) return b.topsis_score - a.topsis_score;
    return a.ad_distance - b.ad_distance;
  });

  return scored.map((item, idx) => ({
    ...item,
    rank: idx + 1,
  }));
}

function getAdBadgeClass(status: string): string {
  if (status === 'In-Domain') {
    return 'text-emerald-700 bg-emerald-50 border-emerald-200';
  }
  if (status === 'Borderline') {
    return 'text-amber-700 bg-amber-50 border-amber-200';
  }
  return 'text-rose-700 bg-rose-50 border-rose-200';
}

function getAdStrokeHex(status: string): string {
  if (status === 'In-Domain') return '#047857';
  if (status === 'Borderline') return '#b45309';
  return '#be123c';
}

export const OptimizerView: React.FC<OptimizerViewProps> = ({ onSelectRecipe }) => {
  // Duty & Constraint Parameters
  const [duty, setDuty] = useState<DutyConfig>(DEFAULT_DUTY);
  const [maxFiller, setMaxFiller] = useState<number>(40);
  const [thermalMargin, setThermalMargin] = useState<number>(15);
  const [enforceF8, setEnforceF8] = useState<boolean>(true);

  // TOPSIS Weight Preference State (Decoupled from NSGA-II execution)
  const [preset, setPreset] = useState<PriorityPreset>('Balanced 50/50');
  const [customWCof, setCustomWCof] = useState<number>(0.5);

  // Optimization Results & API Status
  const [paretoRaw, setParetoRaw] = useState<ParetoCandidate[] | null>(null);
  const [lastDuty, setLastDuty] = useState<DutyConfig>(DEFAULT_DUTY);
  const [guard, setGuard] = useState<GuardSummary>(DEFAULT_GUARD);
  const [runtimeSec, setRuntimeSec] = useState<number | null>(null);
  const [isOptimizing, setIsOptimizing] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [hoveredRank, setHoveredRank] = useState<number | null>(null);

  const { wCof, wWear } = useMemo(() => {
    if (preset === 'Low-Friction Bearing 70/30') return { wCof: 0.7, wWear: 0.3 };
    if (preset === 'Balanced 50/50') return { wCof: 0.5, wWear: 0.5 };
    if (preset === 'Heavy-Duty Gear 30/70') return { wCof: 0.3, wWear: 0.7 };
    return { wCof: customWCof, wWear: Number((1 - customWCof).toFixed(2)) };
  }, [preset, customWCof]);

  const executeOptimization = useCallback(async () => {
    setIsOptimizing(true);
    setErrorMsg(null);
    try {
      const response = await fetch('/api/optimize', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          duty,
          max_filler: maxFiller,
          thermal_margin: thermalMargin,
          enforce_f8: enforceF8,
          w_cof: wCof,
          w_wear: wWear,
          pop_size: 80,
          n_gen: 60,
        }),
      });
      const payload = (await response.json()) as OptimizeResponse;
      if (!response.ok || payload.status !== 'ok') {
        throw new Error(payload.error || `Optimization endpoint returned HTTP ${response.status}`);
      }
      setParetoRaw(payload.pareto);
      setLastDuty(payload.duty);
      setGuard(payload.guard);
      setRuntimeSec(payload.runtime_sec);
      setHoveredRank(null);
    } catch (err) {
      setErrorMsg(
        err instanceof Error
          ? err.message
          : 'Failed to reach inverse optimization service (/api/optimize).'
      );
    } finally {
      setIsOptimizing(false);
    }
  }, [duty, maxFiller, thermalMargin, enforceF8, wCof, wWear]);

  // Run initial baseline optimization once on mount so the Pareto Front is ready immediately
  useEffect(() => {
    void executeOptimization();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Client-side TOPSIS re-ranking whenever weights or raw Pareto candidates change
  const rankedPareto = useMemo(() => {
    if (!paretoRaw) return [];
    return rankParetoTopsisClient(paretoRaw, wCof, wWear);
  }, [paretoRaw, wCof, wWear]);

  const top1 = rankedPareto.length > 0 ? rankedPareto[0] : null;
  const inspected = useMemo(() => {
    if (rankedPareto.length === 0) return null;
    if (hoveredRank !== null) {
      return rankedPareto.find((r) => r.rank === hoveredRank) || rankedPareto[0];
    }
    return rankedPareto[0];
  }, [rankedPareto, hoveredRank]);

  // Keep parent/selected_recipe synced to TOPSIS Rank #1
  useEffect(() => {
    if (onSelectRecipe) {
      onSelectRecipe(top1 ? { ...top1, ...lastDuty } : null);
    }
  }, [top1, lastDuty, onSelectRecipe]);

  const handleExportCSV = () => {
    if (rankedPareto.length === 0) return;
    const headers = [
      'rank',
      'topsis_score',
      'pa6_pct',
      'pa66_pct',
      'glass_fiber_pct',
      'graphite_pct',
      'mos2_pct',
      'lubricant_reinforcement_ratio',
      'pred_cof',
      'cof_ci_low',
      'cof_ci_high',
      'pred_log10_wear',
      'wear_ci_low',
      'wear_ci_high',
      'estimated_contact_temp_C',
      'thermal_margin_C',
      'ad_distance',
      'ad_status',
      'all_constraints_met',
    ];
    const rows = rankedPareto.map((r) =>
      headers.map((h) => JSON.stringify((r as unknown as Record<string, unknown>)[h] ?? '')).join(',')
    );
    const csv = [headers.join(','), ...rows].join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `triboengine_inverse_pareto_${Date.now()}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  // Compute SVG chart coordinates for Pareto Front
  const chartGeom = useMemo(() => {
    const W = 620;
    const H = 220;
    const padL = 54;
    const padR = 24;
    const padT = 18;
    const padB = 34;

    if (rankedPareto.length === 0) {
      return { W, H, padL, padR, padT, padB, xMin: 0.2, xMax: 0.4, yMin: -7, yMax: -4, points: [] };
    }

    const xs = rankedPareto.map((d) => d.pred_cof);
    const ys = rankedPareto.map((d) => d.pred_log10_wear);

    const rawXMin = Math.min(...xs);
    const rawXMax = Math.max(...xs);
    const rawYMin = Math.min(...ys);
    const rawYMax = Math.max(...ys);

    const xPad = Math.max(0.015, (rawXMax - rawXMin) * 0.18);
    const yPad = Math.max(0.15, (rawYMax - rawYMin) * 0.18);

    const xMin = rawXMin - xPad;
    const xMax = rawXMax + xPad;
    const yMin = rawYMin - yPad;
    const yMax = rawYMax + yPad;

    const toPxX = (v: number) => padL + ((v - xMin) / Math.max(1e-9, xMax - xMin)) * (W - padL - padR);
    const toPxY = (v: number) => H - padB - ((v - yMin) / Math.max(1e-9, yMax - yMin)) * (H - padT - padB);

    const points = rankedPareto.map((cand) => ({
      cand,
      cx: toPxX(cand.pred_cof),
      cy: toPxY(cand.pred_log10_wear),
      ciX1: toPxX(cand.cof_ci_low),
      ciX2: toPxX(cand.cof_ci_high),
      ciY1: toPxY(cand.wear_ci_low),
      ciY2: toPxY(cand.wear_ci_high),
    }));

    return { W, H, padL, padR, padT, padB, xMin, xMax, yMin, yMax, points };
  }, [rankedPareto]);

  const updateDutyField = <K extends keyof DutyConfig>(key: K, value: DutyConfig[K]) => {
    setDuty((prev) => ({ ...prev, [key]: value }));
  };

  return (
    <div className="space-y-5">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 border-b border-zinc-200 pb-4">
        <div>
          <h2 className="text-lg font-semibold text-zinc-900 tracking-tight">
            Inverse Formulation Designer (NSGA-II + TOPSIS)
          </h2>
          <p className="text-xs text-zinc-500 mt-0.5">
            Constrained multi-objective PA6/PA66 synthesis calibrated with finite-sample 95% conformal CIs and{' '}
            {guard.k}-NN Applicability Domain guardrails.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {runtimeSec !== null && (
            <span className="text-[11px] font-mono tabular-nums text-zinc-500 border border-zinc-200 rounded bg-white px-2.5 py-1">
              Last solve: <strong className="text-zinc-900">{runtimeSec.toFixed(2)}s</strong> ·{' '}
              {rankedPareto.length} Pareto pts
            </span>
          )}
          <button
            onClick={handleExportCSV}
            disabled={rankedPareto.length === 0}
            className="inline-flex items-center gap-1.5 rounded border border-zinc-200 bg-white px-2.5 py-1 text-xs font-medium text-zinc-700 hover:bg-zinc-50 disabled:opacity-40 transition-colors"
          >
            <Download className="h-3.5 w-3.5 text-zinc-500" />
            <span>Export Pareto CSV</span>
          </button>
        </div>
      </div>

      {/* Main Split Grid: Left Controls (4 cols) | Right Results (8 cols) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Left Column: Operating Duty & Guardrail Bounds */}
        <div className="lg:col-span-4 space-y-4">
          <div className="rounded border border-zinc-200 bg-white p-4 space-y-3.5">
            <div className="flex items-center justify-between pb-2 border-b border-zinc-100">
              <span className="text-xs font-semibold text-zinc-900">1. Target Operating Duty</span>
              <span className="text-[10px] font-mono text-zinc-400">
                PV: {((duty.load_N * duty.speed_ms) / 100).toFixed(2)} MPa·m/s
              </span>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <label className="text-[11px] text-zinc-500 block">Normal Load (N)</label>
                <input
                  type="number"
                  min={1}
                  max={500}
                  step={5}
                  value={duty.load_N}
                  onChange={(e) => updateDutyField('load_N', Math.max(1, Number(e.target.value)))}
                  className="w-full text-xs font-mono tabular-nums rounded border border-zinc-200 bg-white px-2 py-1.5 text-zinc-900 focus:outline-none focus:border-zinc-400"
                />
              </div>
              <div className="space-y-1">
                <label className="text-[11px] text-zinc-500 block">Sliding Speed (m/s)</label>
                <input
                  type="number"
                  min={0.01}
                  max={5.0}
                  step={0.05}
                  value={duty.speed_ms}
                  onChange={(e) => updateDutyField('speed_ms', Math.max(0.01, Number(e.target.value)))}
                  className="w-full text-xs font-mono tabular-nums rounded border border-zinc-200 bg-white px-2 py-1.5 text-zinc-900 focus:outline-none focus:border-zinc-400"
                />
              </div>
              <div className="space-y-1">
                <label className="text-[11px] text-zinc-500 block">Sliding Distance (m)</label>
                <input
                  type="number"
                  min={1}
                  max={50000}
                  step={100}
                  value={duty.distance_m}
                  onChange={(e) => updateDutyField('distance_m', Math.max(1, Number(e.target.value)))}
                  className="w-full text-xs font-mono tabular-nums rounded border border-zinc-200 bg-white px-2 py-1.5 text-zinc-900 focus:outline-none focus:border-zinc-400"
                />
              </div>
              <div className="space-y-1">
                <label className="text-[11px] text-zinc-500 block">Ambient Temp (°C)</label>
                <input
                  type="number"
                  min={10}
                  max={150}
                  step={1}
                  value={duty.temperature_C}
                  onChange={(e) => updateDutyField('temperature_C', Number(e.target.value))}
                  className="w-full text-xs font-mono tabular-nums rounded border border-zinc-200 bg-white px-2 py-1.5 text-zinc-900 focus:outline-none focus:border-zinc-400"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <label className="text-[11px] text-zinc-500 block">Humidity (% RH)</label>
                <input
                  type="number"
                  min={0}
                  max={100}
                  step={5}
                  value={duty.humidity_pct}
                  onChange={(e) => updateDutyField('humidity_pct', Math.min(100, Math.max(0, Number(e.target.value))))}
                  className="w-full text-xs font-mono tabular-nums rounded border border-zinc-200 bg-white px-2 py-1.5 text-zinc-900 focus:outline-none focus:border-zinc-400"
                />
              </div>
              <div className="space-y-1">
                <label className="text-[11px] text-zinc-500 block">Environment</label>
                <select
                  value={duty.environment}
                  onChange={(e) => updateDutyField('environment', e.target.value)}
                  className="w-full text-xs font-mono rounded border border-zinc-200 bg-white px-2 py-1.5 text-zinc-800 focus:outline-none focus:border-zinc-400"
                >
                  <option value="dry">dry</option>
                  <option value="humid">humid</option>
                  <option value="lubricated">lubricated</option>
                  <option value="water">water</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-3 gap-2">
              <div className="space-y-1">
                <label className="text-[11px] text-zinc-500 block">Counterface</label>
                <select
                  value={duty.counterface}
                  onChange={(e) => updateDutyField('counterface', e.target.value)}
                  className="w-full text-xs font-mono rounded border border-zinc-200 bg-white px-1.5 py-1.5 text-zinc-800 focus:outline-none focus:border-zinc-400"
                >
                  <option value="steel">steel</option>
                  <option value="alumina">alumina</option>
                  <option value="PA6">PA6</option>
                  <option value="cast-iron">cast-iron</option>
                  <option value="other">other</option>
                </select>
              </div>
              <div className="space-y-1">
                <label className="text-[11px] text-zinc-500 block">Rig Type</label>
                <select
                  value={duty.test_type}
                  onChange={(e) => updateDutyField('test_type', e.target.value)}
                  className="w-full text-xs font-mono rounded border border-zinc-200 bg-white px-1.5 py-1.5 text-zinc-800 focus:outline-none focus:border-zinc-400"
                >
                  <option value="PoD">PoD</option>
                  <option value="BoP">BoP</option>
                  <option value="BoR">BoR</option>
                  <option value="scratch">scratch</option>
                  <option value="other">other</option>
                </select>
              </div>
              <div className="space-y-1">
                <label className="text-[11px] text-zinc-500 block">Fabrication</label>
                <select
                  value={duty.fabrication}
                  onChange={(e) => updateDutyField('fabrication', e.target.value)}
                  className="w-full text-xs font-mono rounded border border-zinc-200 bg-white px-1.5 py-1.5 text-zinc-800 focus:outline-none focus:border-zinc-400"
                >
                  <option value="injection">injection</option>
                  <option value="cast">cast</option>
                  <option value="extrusion">extrusion</option>
                  <option value="AM">AM</option>
                  <option value="unknown">unknown</option>
                </select>
              </div>
            </div>
          </div>

          {/* Formulation & Physics Constraints Card */}
          <div className="rounded border border-zinc-200 bg-white p-4 space-y-3.5">
            <div className="flex items-center justify-between pb-2 border-b border-zinc-100">
              <span className="text-xs font-semibold text-zinc-900">2. Constraints & Guardrails</span>
              <span className="text-[10px] font-mono text-zinc-400">NSGA-II (80×60)</span>
            </div>

            <div className="space-y-1">
              <div className="flex justify-between text-xs">
                <span className="text-zinc-600">Max Total Filler Ceiling</span>
                <span className="font-mono tabular-nums font-semibold text-zinc-900">{maxFiller} wt%</span>
              </div>
              <input
                type="range"
                min={10}
                max={50}
                step={1}
                value={maxFiller}
                onChange={(e) => setMaxFiller(Number(e.target.value))}
                className="w-full h-1.5 bg-zinc-200 rounded-lg appearance-none cursor-pointer accent-zinc-900"
              />
            </div>

            <div className="space-y-1">
              <div className="flex justify-between text-xs">
                <span className="text-zinc-600">Min Margin to Matrix Tm</span>
                <span className="font-mono tabular-nums font-semibold text-zinc-900">{thermalMargin}°C</span>
              </div>
              <input
                type="range"
                min={0}
                max={100}
                step={1}
                value={thermalMargin}
                onChange={(e) => setThermalMargin(Number(e.target.value))}
                className="w-full h-1.5 bg-zinc-200 rounded-lg appearance-none cursor-pointer accent-zinc-900"
              />
            </div>

            <label className="flex items-center justify-between pt-1 cursor-pointer select-none">
              <span className="text-xs text-zinc-700">
                Enforce F8 Window (<code className="font-mono text-[11px]">0.25 ≤ R ≤ 0.60</code>)
              </span>
              <input
                type="checkbox"
                checked={enforceF8}
                onChange={(e) => setEnforceF8(e.target.checked)}
                className="h-4 w-4 accent-zinc-900 rounded border-zinc-300"
              />
            </label>

            {/* Calibrated Guardrail Summary Box */}
            <div className="rounded border border-zinc-200 bg-zinc-50 p-2.5 text-[11px] font-mono text-zinc-600 space-y-1">
              <div className="flex justify-between">
                <span>Conformal CoF 95% CI</span>
                <span className="text-zinc-900 tabular-nums">±{guard.q_cof.toFixed(4)} μ</span>
              </div>
              <div className="flex justify-between">
                <span>Conformal Wear 95% CI</span>
                <span className="text-zinc-900 tabular-nums">±{guard.q_wear.toFixed(4)} log₁₀</span>
              </div>
              <div className="flex justify-between">
                <span>AD Thresholds (k={guard.k})</span>
                <span className="text-zinc-900 tabular-nums">
                  P95={guard.p95.toFixed(3)} · P99={guard.p99.toFixed(3)}
                </span>
              </div>
            </div>

            {/* Trigger Button */}
            <button
              onClick={() => void executeOptimization()}
              disabled={isOptimizing}
              className="w-full inline-flex items-center justify-center gap-2 rounded border border-zinc-900 bg-zinc-900 px-3 py-2 text-xs font-medium text-white hover:bg-zinc-800 active:bg-zinc-950 disabled:opacity-60 transition-colors duration-150"
            >
              {isOptimizing ? (
                <>
                  <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-zinc-400 border-t-white" />
                  <span>Optimizing Pareto Front...</span>
                </>
              ) : (
                <>
                  <Play className="h-3.5 w-3.5" />
                  <span>Run Inverse Optimizer</span>
                </>
              )}
            </button>
          </div>
        </div>

        {/* Right Column: TOPSIS Preference + Pareto Visualization + Table */}
        <div className="lg:col-span-8 space-y-4">
          {/* Priority Weight Preset Card (Instant client-side TOPSIS re-ranking) */}
          <div className="rounded border border-zinc-200 bg-white p-3.5 space-y-3">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <span className="text-xs font-semibold text-zinc-900">
                  3. TOPSIS Decision Preference (Instant Re-Ranking)
                </span>
                <p className="text-[11px] text-zinc-500">
                  Adjust engineering weights without re-running evolutionary search.
                </p>
              </div>
              <span className="text-[11px] font-mono tabular-nums text-zinc-600 bg-zinc-50 border border-zinc-200 px-2 py-0.5 rounded">
                w_cof = {wCof.toFixed(2)} · w_wear = {wWear.toFixed(2)}
              </span>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-1.5">
              {(
                [
                  'Low-Friction Bearing 70/30',
                  'Balanced 50/50',
                  'Heavy-Duty Gear 30/70',
                  'Custom',
                ] as PriorityPreset[]
              ).map((p) => (
                <button
                  key={p}
                  onClick={() => setPreset(p)}
                  className={`px-2.5 py-1.5 rounded border text-xs font-mono transition-colors duration-150 ${
                    preset === p
                      ? 'border-zinc-900 bg-zinc-900 text-white font-medium'
                      : 'border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900'
                  }`}
                >
                  {p}
                </button>
              ))}
            </div>

            {preset === 'Custom' && (
              <div className="pt-1 space-y-1">
                <div className="flex justify-between text-xs font-mono text-zinc-600">
                  <span>Friction Priority (w_cof)</span>
                  <span className="tabular-nums font-semibold text-zinc-900">
                    {(customWCof * 100).toFixed(0)}% CoF / {((1 - customWCof) * 100).toFixed(0)}% Wear
                  </span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.05}
                  value={customWCof}
                  onChange={(e) => setCustomWCof(Number(e.target.value))}
                  className="w-full h-1.5 bg-zinc-200 rounded-lg appearance-none cursor-pointer accent-zinc-900"
                />
              </div>
            )}
          </div>

          {/* Error / Graceful Retry Panel */}
          {errorMsg && (
            <div className="rounded border border-rose-200 bg-rose-50 p-4 flex items-center justify-between gap-3">
              <div className="flex items-start gap-2.5 text-xs text-rose-800">
                <AlertCircle className="h-4 w-4 text-rose-700 flex-shrink-0 mt-0.5" />
                <div>
                  <div className="font-semibold">Optimization Request Failed</div>
                  <div className="font-mono text-[11px] mt-0.5 text-rose-700">{errorMsg}</div>
                </div>
              </div>
              <button
                onClick={() => void executeOptimization()}
                className="inline-flex items-center gap-1.5 rounded border border-rose-300 bg-white px-2.5 py-1 text-xs font-mono font-medium text-rose-800 hover:bg-rose-100 transition-colors flex-shrink-0"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                <span>Retry</span>
              </button>
            </div>
          )}

          {/* Initial Loading Placeholder */}
          {isOptimizing && rankedPareto.length === 0 && !errorMsg && (
            <div className="rounded border border-zinc-200 bg-white py-20 flex flex-col items-center justify-center space-y-3">
              <div className="h-5 w-5 animate-spin rounded-full border-2 border-zinc-200 border-t-zinc-900" />
              <span className="text-xs font-mono text-zinc-500">
                Evaluating constrained NSGA-II generation batches...
              </span>
            </div>
          )}

          {/* Results Section */}
          {top1 && (
            <>
              {/* Constraint Fallback Alert Banner */}
              {!top1.all_constraints_met && (
                <div className="rounded border border-amber-200 bg-amber-50 p-3 flex items-start gap-2 text-xs text-amber-800">
                  <AlertTriangle className="h-4 w-4 text-amber-700 flex-shrink-0 mt-0.5" />
                  <span>
                    No formulation satisfied all simultaneous constraints under this duty (min constraint
                    violation = <strong className="font-mono tabular-nums">{top1.constraint_violation.toFixed(2)}</strong>
                    ). Returning lowest-violation fallback candidates.
                  </span>
                </div>
              )}

              {/* Rank #1 Highlighted KPI Row */}
              <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3">
                <div className="rounded border border-zinc-200 bg-white p-3 flex flex-col justify-between">
                  <div className="flex items-center justify-between text-[11px] text-zinc-500">
                    <span>Rank #1 Composition</span>
                    <Target className="h-3.5 w-3.5 text-zinc-400" />
                  </div>
                  <div className="mt-1.5 font-mono text-xs font-semibold tabular-nums text-zinc-900 space-y-0.5">
                    <div>
                      PA6 {top1.pa6_pct.toFixed(1)}% · PA66 {top1.pa66_pct.toFixed(1)}%
                    </div>
                    <div className="text-zinc-700">
                      GF {top1.glass_fiber_pct.toFixed(1)}% · Gr {top1.graphite_pct.toFixed(1)}% · MoS₂{' '}
                      {top1.mos2_pct.toFixed(1)}%
                    </div>
                  </div>
                  <div className="mt-2 text-[11px] font-mono text-zinc-500">
                    R_lub/fiber = {top1.lubricant_reinforcement_ratio.toFixed(2)}
                  </div>
                </div>

                <div className="rounded border border-zinc-200 bg-white p-3 flex flex-col justify-between">
                  <span className="text-[11px] text-zinc-500">Predicted CoF (95% CI)</span>
                  <div className="mt-1.5 font-mono text-2xl font-bold tabular-nums text-zinc-900">
                    {top1.pred_cof.toFixed(4)}
                  </div>
                  <div className="mt-2 text-[11px] font-mono tabular-nums text-zinc-600">
                    [{top1.cof_ci_low.toFixed(3)}, {top1.cof_ci_high.toFixed(3)}] μ
                  </div>
                </div>

                <div className="rounded border border-zinc-200 bg-white p-3 flex flex-col justify-between">
                  <span className="text-[11px] text-zinc-500">Predicted log₁₀ Wear (95% CI)</span>
                  <div className="mt-1.5 font-mono text-2xl font-bold tabular-nums text-zinc-900">
                    {top1.pred_log10_wear.toFixed(3)}
                  </div>
                  <div className="mt-2 text-[11px] font-mono tabular-nums text-zinc-600">
                    [{top1.wear_ci_low.toFixed(2)}, {top1.wear_ci_high.toFixed(2)}] log₁₀
                  </div>
                </div>

                <div className="rounded border border-zinc-200 bg-white p-3 flex flex-col justify-between">
                  <div className="flex items-center justify-between text-[11px] text-zinc-500">
                    <span>AD & TOPSIS Guardrail</span>
                    <span className="font-mono text-[10px] text-zinc-400">
                      Tm margin {top1.thermal_margin_C.toFixed(1)}°C
                    </span>
                  </div>
                  <div className="mt-1.5 font-mono text-2xl font-bold tabular-nums text-zinc-900">
                    {top1.topsis_score.toFixed(3)}
                  </div>
                  <div className="mt-2 flex items-center justify-between">
                    <span
                      className={`inline-flex items-center gap-1 text-[10px] font-mono font-medium px-1.5 py-0.5 rounded border ${getAdBadgeClass(
                        top1.ad_status
                      )}`}
                    >
                      <CheckCircle2 className="h-3 w-3" />
                      {top1.ad_status}
                    </span>
                    <span className="text-[11px] font-mono tabular-nums text-zinc-500">
                      d={top1.ad_distance.toFixed(3)}
                    </span>
                  </div>
                </div>
              </div>

              {/* Restrained Interactive SVG Pareto Scatter Plot */}
              <div className="rounded border border-zinc-200 bg-white p-4 space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-2 border-b border-zinc-100">
                  <div>
                    <span className="text-xs font-semibold text-zinc-900">
                      Pareto Trade-Off Surface (Predicted CoF vs. log₁₀ Wear Rate)
                    </span>
                    <span className="block text-[11px] text-zinc-500">
                      Click or hover any solution to inspect 95% conformal intervals and compounding ratios.
                    </span>
                  </div>
                  <div className="flex items-center gap-3 text-[11px] font-mono text-zinc-600">
                    <span className="inline-flex items-center gap-1">
                      <span className="h-2 w-2 rounded-full bg-emerald-700" />
                      In-Domain
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <span className="h-2 w-2 rounded-full bg-amber-700" />
                      Borderline
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <span className="h-2 w-2 rounded-full bg-rose-700" />
                      Extrapolation
                    </span>
                  </div>
                </div>

                <div className="w-full overflow-x-auto">
                  <svg
                    className="w-full min-w-[460px] h-56 select-none"
                    viewBox={`0 0 ${chartGeom.W} ${chartGeom.H}`}
                  >
                    {/* Grid lines */}
                    {[0.2, 0.5, 0.8].map((frac, idx) => {
                      const y =
                        chartGeom.padT + frac * (chartGeom.H - chartGeom.padT - chartGeom.padB);
                      const yVal =
                        chartGeom.yMax - frac * (chartGeom.yMax - chartGeom.yMin);
                      return (
                        <g key={`gy-${idx}`}>
                          <line
                            x1={chartGeom.padL}
                            y1={y}
                            x2={chartGeom.W - chartGeom.padR}
                            y2={y}
                            stroke="#f4f4f5"
                            strokeWidth="1"
                          />
                          <text
                            x={chartGeom.padL - 6}
                            y={y + 3}
                            textAnchor="end"
                            fontSize="9"
                            fill="#71717a"
                            fontFamily="monospace"
                          >
                            {yVal.toFixed(2)}
                          </text>
                        </g>
                      );
                    })}

                    {[0.2, 0.5, 0.8].map((frac, idx) => {
                      const x =
                        chartGeom.padL + frac * (chartGeom.W - chartGeom.padL - chartGeom.padR);
                      const xVal =
                        chartGeom.xMin + frac * (chartGeom.xMax - chartGeom.xMin);
                      return (
                        <g key={`gx-${idx}`}>
                          <line
                            x1={x}
                            y1={chartGeom.padT}
                            x2={x}
                            y2={chartGeom.H - chartGeom.padB}
                            stroke="#f4f4f5"
                            strokeWidth="1"
                          />
                          <text
                            x={x}
                            y={chartGeom.H - chartGeom.padB + 14}
                            textAnchor="middle"
                            fontSize="9"
                            fill="#71717a"
                            fontFamily="monospace"
                          >
                            {xVal.toFixed(3)}
                          </text>
                        </g>
                      );
                    })}

                    {/* Axes frame */}
                    <line
                      x1={chartGeom.padL}
                      y1={chartGeom.padT}
                      x2={chartGeom.padL}
                      y2={chartGeom.H - chartGeom.padB}
                      stroke="#e4e4e7"
                      strokeWidth="1"
                    />
                    <line
                      x1={chartGeom.padL}
                      y1={chartGeom.H - chartGeom.padB}
                      x2={chartGeom.W - chartGeom.padR}
                      y2={chartGeom.H - chartGeom.padB}
                      stroke="#e4e4e7"
                      strokeWidth="1"
                    />

                    {/* Axis titles */}
                    <text
                      x={(chartGeom.padL + chartGeom.W - chartGeom.padR) / 2}
                      y={chartGeom.H - 4}
                      textAnchor="middle"
                      fontSize="9.5"
                      fill="#52525b"
                      fontFamily="sans-serif"
                    >
                      Predicted Coefficient of Friction (μ)
                    </text>

                    {/* Subtle Pareto connecting trace */}
                    {chartGeom.points.length > 1 && (
                      <polyline
                        fill="none"
                        stroke="#d4d4d8"
                        strokeWidth="1.2"
                        strokeDasharray="3 3"
                        points={[...chartGeom.points]
                          .sort((a, b) => a.cx - b.cx)
                          .map((p) => `${p.cx},${p.cy}`)
                          .join(' ')}
                      />
                    )}

                    {/* Points */}
                    {chartGeom.points.map((pt) => {
                      const isRank1 = pt.cand.rank === 1;
                      const isSelected = inspected?.rank === pt.cand.rank;
                      const fill = getAdStrokeHex(pt.cand.ad_status);
                      return (
                        <g
                          key={pt.cand.rank}
                          className="cursor-pointer"
                          onMouseEnter={() => setHoveredRank(pt.cand.rank)}
                          onClick={() => setHoveredRank(pt.cand.rank)}
                        >
                          {isSelected && (
                            <circle
                              cx={pt.cx}
                              cy={pt.cy}
                              r={10}
                              fill="none"
                              stroke="#18181b"
                              strokeWidth="1.2"
                            />
                          )}
                          <circle
                            cx={pt.cx}
                            cy={pt.cy}
                            r={isRank1 ? 6 : 4.5}
                            fill={fill}
                            stroke={isRank1 ? '#18181b' : '#ffffff'}
                            strokeWidth={isRank1 ? 1.8 : 1}
                          />
                          <text
                            x={pt.cx + 8}
                            y={pt.cy + 3}
                            fontSize="9"
                            fontFamily="monospace"
                            fontWeight={isRank1 ? 'bold' : 'normal'}
                            fill="#3f3f46"
                          >
                            #{pt.cand.rank}
                          </text>
                        </g>
                      );
                    })}
                  </svg>
                </div>

                {/* Inspected Solution Details Strip */}
                {inspected && (
                  <div className="rounded border border-zinc-200 bg-zinc-50 px-3 py-2 flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-zinc-700">
                    <div>
                      <strong className="text-zinc-900">Inspected #{inspected.rank}</strong> · TOPSIS{' '}
                      {inspected.topsis_score.toFixed(3)} · PA6 {inspected.pa6_pct.toFixed(1)}% / PA66{' '}
                      {inspected.pa66_pct.toFixed(1)}% / GF {inspected.glass_fiber_pct.toFixed(1)}% / Gr{' '}
                      {inspected.graphite_pct.toFixed(1)}% / MoS₂ {inspected.mos2_pct.toFixed(1)}%
                    </div>
                    <div className="tabular-nums text-zinc-600">
                      CoF {inspected.pred_cof.toFixed(4)} [{inspected.cof_ci_low.toFixed(3)},{' '}
                      {inspected.cof_ci_high.toFixed(3)}] · Wear {inspected.pred_log10_wear.toFixed(3)} [
                      {inspected.wear_ci_low.toFixed(2)}, {inspected.wear_ci_high.toFixed(2)}] · T_c{' '}
                      {inspected.estimated_contact_temp_C.toFixed(1)}°C
                    </div>
                  </div>
                )}
              </div>

              {/* Top-5 Ranked Formulations Table */}
              <div className="rounded border border-zinc-200 bg-white overflow-hidden">
                <div className="p-3 border-b border-zinc-200 flex items-center justify-between bg-zinc-50/60">
                  <span className="text-xs font-semibold text-zinc-900">
                    Top-5 Ranked Pareto Formulations
                  </span>
                  <span className="text-[11px] font-mono text-zinc-500">
                    Showing min(5, {rankedPareto.length}) · Duty: {lastDuty.load_N}N, {lastDuty.speed_ms}
                    m/s, {lastDuty.environment}
                  </span>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-zinc-50 border-b border-zinc-200 text-zinc-500 font-mono text-[11px]">
                      <tr>
                        <th className="py-2 px-2.5 font-medium">Rank</th>
                        <th className="py-2 px-2.5 font-medium text-right">TOPSIS</th>
                        <th className="py-2 px-2.5 font-medium text-right">PA6%</th>
                        <th className="py-2 px-2.5 font-medium text-right">PA66%</th>
                        <th className="py-2 px-2.5 font-medium text-right">GF%</th>
                        <th className="py-2 px-2.5 font-medium text-right">Gr%</th>
                        <th className="py-2 px-2.5 font-medium text-right">MoS₂%</th>
                        <th className="py-2 px-2.5 font-medium text-right">R_lub/f</th>
                        <th className="py-2 px-2.5 font-medium text-right">CoF (95% CI)</th>
                        <th className="py-2 px-2.5 font-medium text-right">log₁₀ Wear (95% CI)</th>
                        <th className="py-2 px-2.5 font-medium text-right">AD Dist</th>
                        <th className="py-2 px-2.5 font-medium text-right">AD Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-zinc-100 font-mono tabular-nums text-zinc-700">
                      {rankedPareto.slice(0, 5).map((row) => (
                        <tr
                          key={row.rank}
                          onMouseEnter={() => setHoveredRank(row.rank)}
                          onClick={() => setHoveredRank(row.rank)}
                          className={`cursor-pointer transition-colors ${
                            row.rank === 1 ? 'bg-emerald-50/25' : 'hover:bg-zinc-50/80'
                          }`}
                        >
                          <td className="py-2 px-2.5 font-bold text-zinc-900">#{row.rank}</td>
                          <td className="py-2 px-2.5 text-right font-semibold text-zinc-900">
                            {row.topsis_score.toFixed(3)}
                          </td>
                          <td className="py-2 px-2.5 text-right">{row.pa6_pct.toFixed(1)}</td>
                          <td className="py-2 px-2.5 text-right">{row.pa66_pct.toFixed(1)}</td>
                          <td className="py-2 px-2.5 text-right">{row.glass_fiber_pct.toFixed(1)}</td>
                          <td className="py-2 px-2.5 text-right">{row.graphite_pct.toFixed(1)}</td>
                          <td className="py-2 px-2.5 text-right">{row.mos2_pct.toFixed(1)}</td>
                          <td className="py-2 px-2.5 text-right text-zinc-500">
                            {row.lubricant_reinforcement_ratio.toFixed(2)}
                          </td>
                          <td className="py-2 px-2.5 text-right text-zinc-900">
                            {row.pred_cof.toFixed(4)}{' '}
                            <span className="text-[10px] text-zinc-400">
                              [{row.cof_ci_low.toFixed(2)},{row.cof_ci_high.toFixed(2)}]
                            </span>
                          </td>
                          <td className="py-2 px-2.5 text-right text-zinc-900">
                            {row.pred_log10_wear.toFixed(3)}{' '}
                            <span className="text-[10px] text-zinc-400">
                              [{row.wear_ci_low.toFixed(1)},{row.wear_ci_high.toFixed(1)}]
                            </span>
                          </td>
                          <td className="py-2 px-2.5 text-right text-zinc-600">
                            {row.ad_distance.toFixed(3)}
                          </td>
                          <td className="py-2 px-2.5 text-right">
                            <span
                              className={`inline-block text-[10px] font-medium px-1.5 py-0.5 rounded border ${getAdBadgeClass(
                                row.ad_status
                              )}`}
                            >
                              {row.ad_status}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
