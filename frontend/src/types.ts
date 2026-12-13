export interface Meta {
  projectName: string;
  subtitle: string;
  domain: string;
  targetAudience: string;
  environment: string;
  replicaStatus: string;
  modelVersion: string;
  syncTimestamp: string;
  totalTests: number;
  totalFeatures: number;
  totalPapers: number;
}

export interface KpiSummary {
  cof: {
    r2: number;
    baselineR2: number;
    deltaR2: string;
    mae: number;
    rmse: number;
    model: string;
  };
  wear: {
    r2: number;
    baselineR2: number;
    deltaR2: string;
    mae: number;
    rmse: number;
    model: string;
  };
  physics: {
    orthogonality: number;
    orthogonalityP: string;
    paretoMin: number;
    paretoMax: number;
    tgThresholdC: number;
    pa66MeltingHeadroomC: number;
  };
}

export interface Narrative {
  title: string;
  badge: string;
  type: 'neutral' | 'positive' | 'warning' | 'error';
  text: string;
}

export interface LeaderboardItem {
  Target: string;
  Rank: number;
  Model: string;
  OOF_R2: number;
  MAE: number;
  RMSE: number;
  Fold_R2_Mean: number;
  Fold_R2_Std: number;
  Baseline_R2: number;
  Delta_R2_vs_Ridge: number;
  Pct_Gain_over_Baseline: number;
}

export interface Finding {
  id: string;
  name: string;
  shortDesc: string;
  proof: string;
  metric: string;
  status: string;
  category: string;
  heuristic: string;
}

export interface TaxonomyCategory {
  category: string;
  count: number;
  features: string[];
  rationale: string;
}

export interface ShapItem {
  rank: number;
  feature: string;
  tag: string;
  importance: number;
  direction: string;
  note: string;
}

export interface DatasetRecord {
  id?: number;
  paper_id: string;
  material_base: string;
  pa6_pct: number;
  pa66_pct: number;
  glass_fiber_pct: number;
  graphite_pct: number;
  mos2_pct: number;
  other_ingredients: string;
  other_ingredients_wt_pct: number;
  load_N: number;
  speed_ms: number;
  distance_m: number;
  PV_factor: number;
  counterface: string;
  test_type: string;
  COF: number | null;
  wear_rate_mm3Nm: number | null;
}

export interface TriboDataPayload {
  meta: Meta;
  kpiSummary: KpiSummary;
  narratives: Narrative[];
  leaderboard: LeaderboardItem[];
  findings: Finding[];
  taxonomy: TaxonomyCategory[];
  shapCof: ShapItem[];
  shapWear: ShapItem[];
  sampleDataset: DatasetRecord[];
}

export interface GuardSummary {
  k: number;
  alpha: number;
  n_train_ad: number;
  p95: number;
  p99: number;
  q_cof: number;
  q_wear: number;
  coverage_cof: number;
  coverage_wear: number;
}

export interface DutyConfig {
  load_N: number;
  speed_ms: number;
  distance_m: number;
  temperature_C: number;
  humidity_pct: number;
  counterface: string;
  test_type: string;
  environment: string;
  fabrication: string;
}

export interface ParetoCandidate {
  rank: number;
  topsis_score: number;
  pa6_fraction: number;
  pa6_pct: number;
  pa66_pct: number;
  matrix_pct: number;
  glass_fiber_pct: number;
  graphite_pct: number;
  mos2_pct: number;
  total_filler_pct: number;
  lubricant_reinforcement_ratio: number;
  pred_cof: number;
  cof_ci_low: number;
  cof_ci_high: number;
  pred_log10_wear: number;
  wear_ci_low: number;
  wear_ci_high: number;
  pred_wear_rate: number;
  delta_T_flash_C: number;
  estimated_contact_temp_C: number;
  tm_blend_C: number;
  thermal_margin_C: number;
  ad_distance: number;
  ad_status: 'In-Domain' | 'Borderline' | 'Extrapolation' | string;
  constraint_violation: number;
  all_constraints_met: boolean;
}

export interface OptimizeResponse {
  status: string;
  runtime_sec: number;
  all_constraints_met: boolean;
  duty: DutyConfig;
  guard: GuardSummary;
  pareto: ParetoCandidate[];
  error?: string;
}
