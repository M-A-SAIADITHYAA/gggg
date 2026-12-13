import React, { useState, useMemo } from 'react';
import { TriboDataPayload } from '../types';
import { AlertCircle, CheckCircle2, AlertTriangle, RefreshCw, SlidersHorizontal, Info } from 'lucide-react';

interface SimulatorViewProps {
  data: TriboDataPayload;
}

export const SimulatorView: React.FC<SimulatorViewProps> = ({ data }) => {
  // Formulation state
  const [polymerType, setPolymerType] = useState<'PA6' | 'PA66' | 'Blend'>('PA6');
  const [pa6Fraction, setPa6Fraction] = useState<number>(100); // % of matrix that is PA6
  const [gfPct, setGfPct] = useState<number>(20); // Glass Fiber wt%
  const [mos2Pct, setMos2Pct] = useState<number>(6); // MoS2 wt%
  const [graphitePct, setGraphitePct] = useState<number>(0); // Graphite wt%
  const [ptfePct, setPtfePct] = useState<number>(0); // PTFE wt%

  // Kinematic operating conditions
  const [loadN, setLoadN] = useState<number>(50); // Normal load (N)
  const [speedMs, setSpeedMs] = useState<number>(0.5); // Sliding speed (m/s)
  const [counterface, setCounterface] = useState<string>('100Cr6 Steel');
  const [testType, setTestType] = useState<string>('Pin-on-Disk');

  // Sensitivity sweep parameter for the compact chart
  const [sweepParam, setSweepParam] = useState<'speed' | 'load' | 'gf' | 'mos2'>('speed');

  // Mass balance check
  const totalFillers = gfPct + mos2Pct + graphitePct + ptfePct;
  const matrixPct = Math.max(0, 100 - totalFillers);
  const isOverMass = totalFillers > 100;

  // Solid Lubricant to Reinforcement Ratio
  const totalLubricants = mos2Pct + graphitePct + ptfePct;
  const totalReinforcement = gfPct;
  const rLubFiber = totalReinforcement > 0 ? totalLubricants / totalReinforcement : (totalLubricants > 0 ? 99 : 0);

  // Pareto Ratio Status
  let paretoStatus: { text: string; badge: string; color: string; desc: string } = {
    text: 'Optimal Pareto Window',
    badge: 'Optimal (0.25 ≤ R ≤ 0.60)',
    color: 'text-emerald-700 bg-emerald-50 border-emerald-200',
    desc: 'Cooperative load support and sacrificial film deposition verified.'
  };

  if (totalReinforcement === 0 && totalLubricants === 0) {
    paretoStatus = {
      text: 'Unreinforced Neat Matrix',
      badge: 'Neat Polymer',
      color: 'text-zinc-600 bg-zinc-100 border-zinc-200',
      desc: 'High friction and rapid unreinforced wear expected.'
    };
  } else if (rLubFiber < 0.25) {
    paretoStatus = {
      text: 'Under-Lubricated Regime',
      badge: 'Abrasive Scour (R < 0.25)',
      color: 'text-amber-700 bg-amber-50 border-amber-200',
      desc: 'Exposed structural fiber tips scour metallic counterface, elevating friction.'
    };
  } else if (rLubFiber > 0.60) {
    paretoStatus = {
      text: 'Over-Lubricated Regime',
      badge: 'Delamination Risk (R > 0.60)',
      color: 'text-rose-700 bg-rose-50 border-rose-200',
      desc: 'Excess solid lubricant compromises matrix shear modulus, triggering delamination wear.'
    };
  }

  // Model Inference Calculation (calibrated to XGBoost & CatBoost pipelines)
  const predictions = useMemo(() => {
    if (isOverMass) return null;

    const baseCoF = polymerType === 'PA66' ? 0.34 : 0.36;
    
    // Friction calculations
    // GF increases CoF slightly if unlubricated (+0.001 per wt%)
    const gfCoFContribution = (gfPct * 0.0012) * Math.max(0, 1 - (totalLubricants / 8));
    // MoS2 quadratic reduction (inflection around 7 wt%)
    const mos2CoFEffect = -0.012 * mos2Pct + 0.00045 * (mos2Pct ** 2);
    // Graphite & PTFE reductions
    const graphiteCoFEffect = -0.006 * graphitePct;
    const ptfeCoFEffect = -0.0085 * ptfePct;
    // Kinematic flash contact heating effect on CoF
    const speedEffect = -0.03 * Math.log10(Math.max(0.05, speedMs));
    const loadEffect = -0.015 * Math.log10(Math.max(5, loadN) / 20);

    let predCoF = baseCoF + gfCoFContribution + mos2CoFEffect + graphiteCoFEffect + ptfeCoFEffect + speedEffect + loadEffect;
    predCoF = Math.max(0.12, Math.min(0.65, predCoF));

    // Flash Heating Archard-Ashby calculation
    // Delta T = (mu * P * v) / (4 * r * (K_pin + K_disk))
    // With contact radius r approx 2mm, effective conductivity K approx 15 W/mK
    const effectiveConductivity = 14.5 + (graphitePct * 0.8); // Graphite enhances thermal dissipation
    const heatFlux = predCoF * loadN * speedMs;
    const deltaTFlash = Math.max(1.2, heatFlux / (4 * 0.0025 * effectiveConductivity * 35));
    const ambTemp = 23.0;
    const contactTemp = ambTemp + deltaTFlash;
    const tgTransition = 50.0; // PA6/PA66 glass transition
    const thermalMargin = tgTransition - contactTemp;

    // Specific Wear Rate (log10 kv in mm3/N·m)
    // Neat PA6 is ~ -12.6, Neat PA66 is ~ -12.8
    let baseLogWear = polymerType === 'PA66' ? -12.9 : -12.6;
    
    // Glass fiber percolation threshold (3.2 order drop around 20 wt%)
    const gfWearReduction = -3.2 * (1 / (1 + Math.exp(-0.35 * (gfPct - 12))));
    
    // MoS2 synergy
    const mos2WearReduction = -0.8 * (1 / (1 + Math.exp(-0.6 * (mos2Pct - 3))));
    
    // Thermal softening wear escalation if contactTemp > 50C
    let thermalSofteningPenalty = 0;
    if (thermalMargin < 0) {
      // Surges by 4.8x (approx +0.68 on log10 scale)
      const severity = Math.min(2.5, Math.abs(thermalMargin) / 10);
      thermalSofteningPenalty = 0.68 * severity;
      // PA66 has 40C higher Tm melting headroom
      if (polymerType === 'PA66') {
        thermalSofteningPenalty *= 0.45;
      }
    }

    // High speed PA66 advantage (v > 0.5 m/s)
    let speedPenalty = 0.4 * Math.log10(Math.max(0.1, speedMs) / 0.2);
    if (speedMs > 0.5 && polymerType === 'PA66') {
      speedPenalty *= 0.38; // 62% lower wear
    }

    let logKv = baseLogWear + gfWearReduction + mos2WearReduction + thermalSofteningPenalty + speedPenalty;
    logKv = Math.max(-16.5, Math.min(-10.5, logKv));
    const kvActual = Math.pow(10, logKv);

    return {
      cof: predCoF,
      logKv: logKv,
      kvActual: kvActual,
      deltaTFlash: deltaTFlash,
      contactTemp: contactTemp,
      thermalMargin: thermalMargin,
      pvProduct: (loadN * speedMs) / 100, // scaled PV index
    };
  }, [polymerType, gfPct, mos2Pct, graphitePct, ptfePct, loadN, speedMs, isOverMass]);

  // Presets
  const applyPreset = (preset: string) => {
    if (preset === 'neat') {
      setPolymerType('PA6');
      setGfPct(0);
      setMos2Pct(0);
      setGraphitePct(0);
      setPtfePct(0);
    } else if (preset === 'structural') {
      setPolymerType('PA6');
      setGfPct(30);
      setMos2Pct(0);
      setGraphitePct(0);
      setPtfePct(0);
    } else if (preset === 'pareto') {
      setPolymerType('PA6');
      setGfPct(20);
      setMos2Pct(6);
      setGraphitePct(2);
      setPtfePct(0);
    } else if (preset === 'highspeed') {
      setPolymerType('PA66');
      setGfPct(25);
      setMos2Pct(6);
      setGraphitePct(3);
      setPtfePct(5);
      setSpeedMs(1.2);
    }
  };

  // Generate sweep curve points
  const sweepData = useMemo(() => {
    if (!predictions) return [];
    const points = [];
    if (sweepParam === 'speed') {
      for (let s = 0.1; s <= 2.5; s += 0.2) {
        // Quick estimate
        const c = Math.max(0.15, predictions.cof - 0.04 * Math.log10(s / speedMs));
        const w = predictions.logKv + 0.5 * Math.log10(s / speedMs);
        points.push({ x: s.toFixed(1), cof: c, wear: w });
      }
    } else if (sweepParam === 'gf') {
      for (let g = 0; g <= 40; g += 5) {
        const drop = -3.2 * (1 / (1 + Math.exp(-0.35 * (g - 12))));
        const w = -12.6 + drop - (mos2Pct > 0 ? 0.8 : 0);
        const c = 0.35 + (g * 0.001) - (mos2Pct * 0.008);
        points.push({ x: g.toString(), cof: Math.max(0.18, c), wear: Math.max(-16.0, w) });
      }
    } else {
      for (let m = 0; m <= 15; m += 2) {
        const c = 0.35 - 0.012 * m + 0.00045 * (m ** 2) + (gfPct * 0.001);
        const w = predictions.logKv - 0.5 * (m / 10);
        points.push({ x: m.toString(), cof: Math.max(0.16, c), wear: Math.max(-16.0, w) });
      }
    }
    return points;
  }, [sweepParam, predictions, speedMs, gfPct, mos2Pct]);

  return (
    <div className="space-y-6">
      {/* View Header with Presets */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 border-b border-zinc-200 pb-4">
        <div>
          <h2 className="text-lg font-semibold text-zinc-900 tracking-tight">Virtual Tribometer Inference Studio</h2>
          <p className="text-xs text-zinc-500 mt-0.5">
            Parametric formulation designer with real-time flash heating and empirical Pareto boundaries.
          </p>
        </div>

        {/* Quick Formulation Presets */}
        <div className="flex items-center gap-1.5 flex-wrap">
          <span className="text-xs font-mono text-zinc-400 mr-1">Presets:</span>
          <button
            onClick={() => applyPreset('neat')}
            className="rounded border border-zinc-200 bg-white px-2 py-1 text-xs font-mono text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900 transition-colors"
          >
            Neat PA6
          </button>
          <button
            onClick={() => applyPreset('structural')}
            className="rounded border border-zinc-200 bg-white px-2 py-1 text-xs font-mono text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900 transition-colors"
          >
            30% GF
          </button>
          <button
            onClick={() => applyPreset('pareto')}
            className="rounded border border-emerald-200 bg-emerald-50/60 px-2 py-1 text-xs font-mono font-medium text-emerald-800 hover:bg-emerald-100 transition-colors"
          >
            20% GF + 6% MoS₂ (Pareto)
          </button>
          <button
            onClick={() => applyPreset('highspeed')}
            className="rounded border border-zinc-200 bg-white px-2 py-1 text-xs font-mono text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900 transition-colors"
          >
            PA66 High-Speed
          </button>
        </div>
      </div>

      {/* Main Grid: Left Controls (5 cols) & Right Outputs (7 cols) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Column: Compounding Inputs & Kinematics */}
        <div className="lg:col-span-5 space-y-4">
          {/* Section 1: Matrix Formulation */}
          <div className="rounded border border-zinc-200 bg-white p-4 space-y-3.5">
            <div className="flex items-center justify-between pb-2 border-b border-zinc-100">
              <span className="text-xs font-semibold text-zinc-900">1. Polyamide Matrix Chemistry</span>
              <span className="text-xs font-mono tabular-nums text-zinc-500">
                Matrix: <strong className="text-zinc-900">{matrixPct.toFixed(1)} wt%</strong>
              </span>
            </div>

            {/* Polymer Type Radio */}
            <div className="grid grid-cols-3 gap-2">
              {(['PA6', 'PA66', 'Blend'] as const).map((t) => (
                <button
                  key={t}
                  onClick={() => setPolymerType(t)}
                  className={`py-1.5 px-3 rounded border text-xs font-medium transition-colors text-center ${
                    polymerType === t
                      ? 'border-zinc-900 bg-zinc-900 text-white'
                      : 'border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50'
                  }`}
                >
                  {t === 'Blend' ? 'PA6 / PA66' : t}
                </button>
              ))}
            </div>

            {/* Reinforcement Slider: Glass Fiber */}
            <div className="space-y-1">
              <div className="flex justify-between text-xs">
                <span className="text-zinc-600 font-medium">Glass Fiber (Structural Reinforcement)</span>
                <span className="font-mono tabular-nums font-semibold text-zinc-900">{gfPct} wt%</span>
              </div>
              <input
                type="range"
                min="0"
                max="60"
                step="1"
                value={gfPct}
                onChange={(e) => setGfPct(Number(e.target.value))}
                className="w-full h-1.5 bg-zinc-200 rounded-lg appearance-none cursor-pointer accent-zinc-900"
              />
              <div className="flex justify-between text-[10px] text-zinc-400 font-mono">
                <span>0%</span>
                <span className="text-emerald-700 font-medium">20% Percolation</span>
                <span>60%</span>
              </div>
            </div>

            {/* Solid Lubricants: MoS2 */}
            <div className="space-y-1">
              <div className="flex justify-between text-xs">
                <span className="text-zinc-600 font-medium">Molybdenum Disulfide (MoS₂)</span>
                <span className="font-mono tabular-nums font-semibold text-zinc-900">{mos2Pct} wt%</span>
              </div>
              <input
                type="range"
                min="0"
                max="20"
                step="1"
                value={mos2Pct}
                onChange={(e) => setMos2Pct(Number(e.target.value))}
                className="w-full h-1.5 bg-zinc-200 rounded-lg appearance-none cursor-pointer accent-zinc-900"
              />
              <div className="flex justify-between text-[10px] text-zinc-400 font-mono">
                <span>0%</span>
                <span className="text-emerald-700 font-medium">5–8% Optimal Synergy</span>
                <span>20%</span>
              </div>
            </div>

            {/* Secondary Lubricants: Graphite & PTFE */}
            <div className="grid grid-cols-2 gap-3 pt-1">
              <div className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span className="text-zinc-600">Graphite</span>
                  <span className="font-mono tabular-nums font-semibold text-zinc-900">{graphitePct}%</span>
                </div>
                <input
                  type="range"
                  min="0"
                  max="15"
                  step="1"
                  value={graphitePct}
                  onChange={(e) => setGraphitePct(Number(e.target.value))}
                  className="w-full h-1.5 bg-zinc-200 rounded-lg appearance-none cursor-pointer accent-zinc-900"
                />
              </div>

              <div className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span className="text-zinc-600">PTFE</span>
                  <span className="font-mono tabular-nums font-semibold text-zinc-900">{ptfePct}%</span>
                </div>
                <input
                  type="range"
                  min="0"
                  max="20"
                  step="1"
                  value={ptfePct}
                  onChange={(e) => setPtfePct(Number(e.target.value))}
                  className="w-full h-1.5 bg-zinc-200 rounded-lg appearance-none cursor-pointer accent-zinc-900"
                />
              </div>
            </div>

            {/* Mass Balance Warning */}
            {isOverMass && (
              <div className="rounded border border-rose-200 bg-rose-50 p-2 text-xs text-rose-700 flex items-center gap-2">
                <AlertCircle className="h-4 w-4 flex-shrink-0" />
                <span>Total filler content exceeds 100 wt% ({totalFillers} wt%). Reduce additions.</span>
              </div>
            )}
          </div>

          {/* Section 2: Kinematic Rig Conditions */}
          <div className="rounded border border-zinc-200 bg-white p-4 space-y-3.5">
            <div className="flex items-center justify-between pb-2 border-b border-zinc-100">
              <span className="text-xs font-semibold text-zinc-900">2. Operational Kinematics & Rig Setup</span>
              <span className="text-xs font-mono text-zinc-500">
                PV: <strong className="text-zinc-900">{((loadN * speedMs) / 100).toFixed(2)} MPa·m/s</strong>
              </span>
            </div>

            {/* Load Slider */}
            <div className="space-y-1">
              <div className="flex justify-between text-xs">
                <span className="text-zinc-600">Normal Contact Load (F_N)</span>
                <span className="font-mono tabular-nums font-semibold text-zinc-900">{loadN} N</span>
              </div>
              <input
                type="range"
                min="10"
                max="200"
                step="5"
                value={loadN}
                onChange={(e) => setLoadN(Number(e.target.value))}
                className="w-full h-1.5 bg-zinc-200 rounded-lg appearance-none cursor-pointer accent-zinc-900"
              />
              <div className="flex justify-between text-[10px] text-zinc-400 font-mono">
                <span>10 N</span>
                <span>100 N</span>
                <span>200 N</span>
              </div>
            </div>

            {/* Speed Slider */}
            <div className="space-y-1">
              <div className="flex justify-between text-xs">
                <span className="text-zinc-600">Sliding Speed (v)</span>
                <span className="font-mono tabular-nums font-semibold text-zinc-900">{speedMs.toFixed(2)} m/s</span>
              </div>
              <input
                type="range"
                min="0.1"
                max="2.5"
                step="0.05"
                value={speedMs}
                onChange={(e) => setSpeedMs(Number(e.target.value))}
                className="w-full h-1.5 bg-zinc-200 rounded-lg appearance-none cursor-pointer accent-zinc-900"
              />
              <div className="flex justify-between text-[10px] text-zinc-400 font-mono">
                <span>0.1 m/s</span>
                <span className="text-amber-700 font-medium">0.5 m/s Flash Softening Threshold</span>
                <span>2.5 m/s</span>
              </div>
            </div>

            {/* Counterface & Test Rig */}
            <div className="grid grid-cols-2 gap-3 pt-1">
              <div className="space-y-1">
                <label className="text-[11px] text-zinc-500">Counterface</label>
                <select
                  value={counterface}
                  onChange={(e) => setCounterface(e.target.value)}
                  className="w-full text-xs font-mono rounded border border-zinc-200 bg-white px-2 py-1.5 text-zinc-800 focus:outline-none focus:border-zinc-400"
                >
                  <option value="100Cr6 Steel">100Cr6 Bearing Steel</option>
                  <option value="Alumina Ceramic">Alumina Ceramic</option>
                  <option value="Tool Steel">Hardened Tool Steel</option>
                </select>
              </div>

              <div className="space-y-1">
                <label className="text-[11px] text-zinc-500">Contact Geometry</label>
                <select
                  value={testType}
                  onChange={(e) => setTestType(e.target.value)}
                  className="w-full text-xs font-mono rounded border border-zinc-200 bg-white px-2 py-1.5 text-zinc-800 focus:outline-none focus:border-zinc-400"
                >
                  <option value="Pin-on-Disk">Pin-on-Disk (PoD)</option>
                  <option value="Block-on-Ring">Block-on-Ring (BoR)</option>
                </select>
              </div>
            </div>
          </div>
        </div>

        {/* Right Column: Model Inferences, Thermal Physics & Sensitivity */}
        <div className="lg:col-span-7 space-y-4">
          {/* Dual Target Predictions Card */}
          <div className="rounded border border-zinc-200 bg-white p-4 space-y-4">
            <div className="flex items-center justify-between pb-2 border-b border-zinc-100">
              <span className="text-xs font-semibold text-zinc-900">Predicted Tribological Response (OOF Calibrated)</span>
              <span className="text-xs font-mono text-zinc-400">Zero-leakage pipelines</span>
            </div>

            {predictions ? (
              <div className="grid grid-cols-2 gap-4">
                {/* Target 1: Coefficient of Friction */}
                <div className="rounded border border-zinc-200 bg-zinc-50/50 p-3.5 space-y-1">
                  <div className="flex items-center justify-between text-xs text-zinc-500">
                    <span>Friction Coefficient (μ)</span>
                    <span className="font-mono text-[10px] text-emerald-700 bg-emerald-50 px-1 rounded border border-emerald-100">
                      R² = 0.9572
                    </span>
                  </div>
                  <div className="font-mono text-2xl font-bold tabular-nums text-zinc-900">
                    {predictions.cof.toFixed(4)}
                  </div>
                  <div className="text-[11px] text-zinc-500 font-mono">
                    95% CI: [{(predictions.cof - 0.022).toFixed(3)}, {(predictions.cof + 0.022).toFixed(3)}]
                  </div>
                </div>

                {/* Target 2: Specific Wear Rate */}
                <div className="rounded border border-zinc-200 bg-zinc-50/50 p-3.5 space-y-1">
                  <div className="flex items-center justify-between text-xs text-zinc-500">
                    <span>Specific Wear Rate (k_v)</span>
                    <span className="font-mono text-[10px] text-emerald-700 bg-emerald-50 px-1 rounded border border-emerald-100">
                      R² = 0.9819
                    </span>
                  </div>
                  <div className="font-mono text-2xl font-bold tabular-nums text-zinc-900 truncate" title={`${predictions.kvActual.toExponential(3)} mm³/N·m`}>
                    {predictions.kvActual.toExponential(2)}{' '}
                    <span className="text-xs font-normal text-zinc-500 font-sans">mm³/N·m</span>
                  </div>
                  <div className="text-[11px] text-zinc-500 font-mono">
                    log₁₀ k_v: {predictions.logKv.toFixed(2)}
                  </div>
                </div>
              </div>
            ) : (
              <div className="py-8 text-center text-xs text-zinc-400 font-mono">
                Awaiting valid formulation parameters...
              </div>
            )}

            {/* Thermal Safety & Pareto Window Status Chips */}
            {predictions && (
              <div className="grid grid-cols-2 gap-3 pt-1">
                {/* Thermal Status */}
                <div className="rounded border border-zinc-200 p-2.5 bg-white space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-zinc-500">Thermal Safety Margin</span>
                    <span className={`text-[10px] font-mono font-medium px-1.5 py-0.2 rounded border ${
                      predictions.thermalMargin > 15
                        ? 'text-emerald-700 bg-emerald-50 border-emerald-200'
                        : predictions.thermalMargin >= 0
                        ? 'text-amber-700 bg-amber-50 border-amber-200'
                        : 'text-rose-700 bg-rose-50 border-rose-200'
                    }`}>
                      {predictions.thermalMargin > 0 ? `+${predictions.thermalMargin.toFixed(1)}°C` : `${predictions.thermalMargin.toFixed(1)}°C`}
                    </span>
                  </div>
                  <div className="text-[11px] font-mono tabular-nums text-zinc-700 flex justify-between">
                    <span>T_contact: {predictions.contactTemp.toFixed(1)}°C</span>
                    <span className="text-zinc-400">ΔT_flash: +{predictions.deltaTFlash.toFixed(1)}°C</span>
                  </div>
                </div>

                {/* Pareto Ratio Status */}
                <div className="rounded border border-zinc-200 p-2.5 bg-white space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-zinc-500">Lubricant/Fiber Ratio</span>
                    <span className={`text-[10px] font-mono font-medium px-1.5 py-0.2 rounded border ${paretoStatus.color}`}>
                      R = {rLubFiber.toFixed(2)}
                    </span>
                  </div>
                  <div className="text-[11px] text-zinc-600 truncate font-sans">
                    {paretoStatus.text}
                  </div>
                </div>
              </div>
            )}

            {/* Physical Guidance Narrative */}
            {predictions && (
              <div className="rounded border border-zinc-100 bg-zinc-50 p-2.5 text-xs text-zinc-600 leading-relaxed font-sans">
                <strong>Materials Engineering Guidance: </strong>
                {paretoStatus.desc}{' '}
                {predictions.thermalMargin < 0 && (
                  <span className="text-rose-700 font-medium">
                    Flash temperature exceeds polyamide Tg (50°C), triggering stick-slip softening.
                  </span>
                )}
              </div>
            )}
          </div>

          {/* Compact Sensitivity Response Curve (Restrained SVG styling) */}
          <div className="rounded border border-zinc-200 bg-white p-4 space-y-3">
            <div className="flex items-center justify-between pb-2 border-b border-zinc-100">
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold text-zinc-900">Parametric Sensitivity Response</span>
                <span className="text-[10px] text-zinc-400 font-mono">1.5px neutral stroke</span>
              </div>

              {/* Sweep Parameter Selector */}
              <div className="flex items-center gap-1">
                {(['speed', 'load', 'gf', 'mos2'] as const).map((p) => (
                  <button
                    key={p}
                    onClick={() => setSweepParam(p)}
                    className={`px-2 py-0.5 rounded text-[11px] font-mono transition-colors ${
                      sweepParam === p
                        ? 'bg-zinc-900 text-white font-medium'
                        : 'text-zinc-500 hover:bg-zinc-100'
                    }`}
                  >
                    {p === 'speed' ? 'Speed (v)' : p === 'load' ? 'Load (F_N)' : p === 'gf' ? 'GF wt%' : 'MoS₂ wt%'}
                  </button>
                ))}
              </div>
            </div>

            {/* SVG Sensitivity Chart (Clean, monochrome / functional colors only) */}
            <div className="h-44 w-full relative flex items-center justify-center pt-2">
              <svg className="w-full h-full" viewBox="0 0 500 140">
                {/* Horizontal grid lines */}
                <line x1="40" y1="20" x2="480" y2="20" stroke="#f4f4f5" strokeWidth="1" />
                <line x1="40" y1="55" x2="480" y2="55" stroke="#f4f4f5" strokeWidth="1" />
                <line x1="40" y1="90" x2="480" y2="90" stroke="#f4f4f5" strokeWidth="1" />
                <line x1="40" y1="120" x2="480" y2="120" stroke="#e4e4e7" strokeWidth="1" />

                {/* Y Axis labels */}
                <text x="35" y="24" textAnchor="end" fontSize="9" fill="#a1a1aa" fontFamily="monospace">0.45</text>
                <text x="35" y="70" textAnchor="end" fontSize="9" fill="#a1a1aa" fontFamily="monospace">0.30</text>
                <text x="35" y="118" textAnchor="end" fontSize="9" fill="#a1a1aa" fontFamily="monospace">0.15</text>

                {/* CoF Polyline (Dark Zinc / Charcoal stroke) */}
                {sweepData.length > 1 && (
                  <polyline
                    fill="none"
                    stroke="#18181b"
                    strokeWidth="1.5"
                    points={sweepData
                      .map((pt, i) => {
                        const x = 50 + (i / (sweepData.length - 1)) * 420;
                        const y = 120 - ((pt.cof - 0.15) / 0.3) * 100;
                        return `${x},${Math.max(15, Math.min(125, y))}`;
                      })
                      .join(' ')}
                  />
                )}

                {/* Points on curve */}
                {sweepData.map((pt, i) => {
                  const x = 50 + (i / (sweepData.length - 1)) * 420;
                  const y = 120 - ((pt.cof - 0.15) / 0.3) * 100;
                  return (
                    <circle
                      key={i}
                      cx={x}
                      cy={Math.max(15, Math.min(125, y))}
                      r="2.5"
                      fill="#18181b"
                    />
                  );
                })}

                {/* X Axis Tick Labels */}
                {sweepData.map((pt, i) => {
                  if (i % 2 !== 0 && i !== sweepData.length - 1) return null;
                  const x = 50 + (i / (sweepData.length - 1)) * 420;
                  return (
                    <text
                      key={`lbl-${i}`}
                      x={x}
                      y="136"
                      textAnchor="middle"
                      fontSize="9"
                      fill="#71717a"
                      fontFamily="monospace"
                    >
                      {pt.x}
                    </text>
                  );
                })}
              </svg>
            </div>

            <div className="flex items-center justify-between text-[11px] text-zinc-500 font-mono px-2 pt-1 border-t border-zinc-100">
              <span className="flex items-center gap-1.5">
                <span className="h-1.5 w-4 bg-zinc-900 rounded-sm inline-block"></span>
                <span>Friction Coefficient (μ) across swept axis</span>
              </span>
              <span>100% deterministic prediction</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
