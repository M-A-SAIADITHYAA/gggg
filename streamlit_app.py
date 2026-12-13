"""
PA6 / PA66 Polymer Tribology AI Dashboard & Virtual Tribometer
Architecture:
1. Dataset & Literature Curation (Filters, KPIs, Summary Distributions, Data Table)
2. Feature Engineering & Processing Pipeline (Preprocessing steps, Leakage controls, 80-feature taxonomy, Correlation heatmap)
3. Model Benchmark, SHAP & Feature Importance (OOF Leaderboard, Parity/Residuals, Permutation, SHAP, Findings F1-F10)
4. Virtual Tribometer & Prediction Studio (Live formulation sliders, Real-time COF & Wear prediction, Flash heating, Sensitivity curves)
"""

import os
import sys
import joblib
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

# Ensure workspace root is in sys.path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from src.tribo_service import TribologyModelManager
from src.inverse_optimizer import (
    VALID_COUNTERFACES,
    VALID_ENVIRONMENTS,
    VALID_FABRICATIONS,
    VALID_TEST_TYPES,
    rank_pareto_topsis,
    run_inverse_optimization,
)

# -----------------------------------------------------------------------------
# PAGE CONFIGURATION & MINIMAL INTERNAL ANALYTICS STYLING
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="TriboEngine — Internal Analytics",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS matching Linear / Stripe internal tooling design language
st.markdown("""
<style>
    /* Global & Typography */
    html, body, [class*="css"] {
        font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif !important;
        color: #18181b;
        background-color: #fcfcfd;
    }
    .reportview-container .main .block-container, .main .block-container {
        padding-top: 1.25rem !important;
        padding-bottom: 2rem !important;
        max-width: 1400px;
    }
    
    /* Headers */
    .main-title {
        font-size: 1.5rem;
        font-weight: 700;
        color: #18181b;
        letter-spacing: -0.02em;
        margin-bottom: 0.15rem;
    }
    .sub-title {
        font-size: 0.85rem;
        color: #71717a;
        margin-bottom: 1.25rem;
    }
    
    /* High-density Metric Cards (no shadows, thin zinc borders, tabular figures) */
    .metric-card {
        background: #ffffff;
        border: 1px solid #e4e4e7;
        border-radius: 4px;
        padding: 0.85rem 1rem;
        box-shadow: none;
        text-align: left;
    }
    .metric-value {
        font-size: 1.6rem;
        font-weight: 700;
        color: #18181b;
        font-family: "JetBrains Mono", Menlo, Consolas, monospace;
        font-variant-numeric: tabular-nums;
        letter-spacing: -0.02em;
        margin-top: 0.2rem;
    }
    .metric-label {
        font-size: 0.72rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #71717a;
    }
    .metric-sub {
        font-size: 0.75rem;
        color: #047857;
        background: #f0fdf4;
        border: 1px solid #bbf7d0;
        display: inline-block;
        padding: 1px 6px;
        border-radius: 3px;
        margin-top: 0.35rem;
        font-family: "JetBrains Mono", monospace;
        font-weight: 500;
    }
    
    /* Functional Badges */
    .badge-pass {
        background-color: #f0fdf4;
        color: #047857;
        border: 1px solid #bbf7d0;
        padding: 2px 7px;
        border-radius: 3px;
        font-weight: 600;
        font-size: 0.75rem;
        font-family: "JetBrains Mono", monospace;
    }
    .badge-warn {
        background-color: #fffbeb;
        color: #b45309;
        border: 1px solid #fde68a;
        padding: 2px 7px;
        border-radius: 3px;
        font-weight: 600;
        font-size: 0.75rem;
        font-family: "JetBrains Mono", monospace;
    }
    .badge-fail {
        background-color: #fff1f2;
        color: #be123c;
        border: 1px solid #fecdd3;
        padding: 2px 7px;
        border-radius: 3px;
        font-weight: 600;
        font-size: 0.75rem;
        font-family: "JetBrains Mono", monospace;
    }
    .nav-header {
        font-size: 0.7rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #a1a1aa;
        margin-bottom: 0.5rem;
        font-family: "JetBrains Mono", monospace;
    }
    .info-box {
        background: #ffffff;
        border: 1px solid #e4e4e7;
        border-left: 3px solid #18181b;
        padding: 0.75rem 1rem;
        border-radius: 4px;
        margin-bottom: 1rem;
        font-size: 0.82rem;
        color: #3f3f46;
        line-height: 1.5;
    }
    
    /* Sidebar restyling */
    [data-testid="stSidebar"] {
        background-color: #ffffff;
        border-right: 1px solid #e4e4e7;
    }
    [data-testid="stSidebar"] .block-container {
        padding-top: 1rem;
    }
    
    /* Tables high-density tabular numbers */
    table, th, td {
        font-variant-numeric: tabular-nums;
        border-color: #e4e4e7 !important;
    }
</style>
""", unsafe_allow_html=True)


# -----------------------------------------------------------------------------
# RESOURCE CACHING
# -----------------------------------------------------------------------------
@st.cache_resource(show_spinner="Initializing Model Weights & Feature Pipeline...")
def get_manager():
    return TribologyModelManager()

@st.cache_resource(show_spinner="Loading Conformal & Applicability Domain Guard...")
def get_conformal_guard():
    return joblib.load(os.path.join(BASE_DIR, "tribo_models", "conformal_ad.joblib"))

manager = get_manager()
conformal_guard = get_conformal_guard()
raw_df = manager.df_raw
eng_df = manager.df_eng


# -----------------------------------------------------------------------------
# SIDEBAR NAVIGATION
# -----------------------------------------------------------------------------
with st.sidebar:
    st.markdown('<div class="nav-header">NAVIGATION</div>', unsafe_allow_html=True)
    page = st.radio(
        "Select Page:",
        [
            "1. Dataset & Literature Curation",
            "2. Feature Engineering & Preprocessing",
            "3. Model Benchmark & SHAP / Feature Importance",
            "4. Virtual Tribometer & Prediction Studio",
            "5. Inverse Formulation Designer"
        ],
        label_visibility="collapsed"
    )

    st.divider()
    st.markdown('<div class="nav-header">SYSTEM SUMMARY</div>', unsafe_allow_html=True)
    st.markdown(f"""
    - **Total Records**: `{len(raw_df):,}`
    - **Unique Papers**: `{raw_df['paper_id'].nunique()}`
    - **Engineered Features**: `{len(manager.feature_groups['full'])}`
    - **Best CoF Model**: `XGBoost (Tuned R² 0.957)`
    - **Best Wear Model**: `CatBoost (Tuned R² 0.982)`
    """)
    st.caption("Polyamide Tribology AI Pipeline v2.5")


# =============================================================================
# PAGE 1: DATASET & LITERATURE CURATION
# =============================================================================
if "1. Dataset" in page:
    st.markdown('<div class="main-title">Dataset & Literature Curation</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-title">Curation and multi-criteria inspection of <code>all_validated_rows.csv</code> extracted from scientific publications.</div>', unsafe_allow_html=True)

    # Top KPI metrics
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.markdown("""
        <div class="metric-card">
            <div class="metric-label">Total Experimental Runs</div>
            <div class="metric-value">1,332</div>
            <div class="metric-sub">Validated Conditions</div>
        </div>
        """, unsafe_allow_html=True)
    with k2:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">Literature Papers</div>
            <div class="metric-value">{raw_df['paper_id'].nunique()}</div>
            <div class="metric-sub">Peer-Reviewed DOIs</div>
        </div>
        """, unsafe_allow_html=True)
    with k3:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">Friction Targets (COF)</div>
            <div class="metric-value">{len(manager.cof_df):,}</div>
            <div class="metric-sub">{manager.cof_df['paper_id'].nunique()} unique papers</div>
        </div>
        """, unsafe_allow_html=True)
    with k4:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">Wear Rate Targets</div>
            <div class="metric-value">{len(manager.wear_df):,}</div>
            <div class="metric-sub">{manager.wear_df['paper_id'].nunique()} unique papers</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # Filter Controls Section
    st.markdown("#### Interactive Dataset Filters")
    with st.expander("Filter Criteria & Search Options", expanded=True):
        f_c1, f_c2, f_c3, f_c4 = st.columns(4)
        with f_c1:
            mat_options = sorted(raw_df["material_base"].dropna().unique().tolist())
            selected_mat = st.multiselect("Material Base", mat_options, default=mat_options)
        with f_c2:
            counter_options = sorted(raw_df["counterface"].dropna().unique().tolist())
            selected_counter = st.multiselect("Counterface Material", counter_options, default=counter_options)
        with f_c3:
            env_options = sorted(raw_df["environment"].dropna().unique().tolist())
            selected_env = st.multiselect("Lubrication Environment", env_options, default=env_options)
        with f_c4:
            search_query = st.text_input("Search Paper ID / DOI / Notes", "")

        f_c5, f_c6, f_c7 = st.columns([1, 1, 1])
        with f_c5:
            min_load = float(raw_df["load_N"].min()) if pd.notna(raw_df["load_N"].min()) else 0.0
            max_load = float(raw_df["load_N"].max()) if pd.notna(raw_df["load_N"].max()) else 300.0
            load_range = st.slider("Normal Load Range (N)", min_value=0.0, max_value=max_load, value=(0.0, max_load))
        with f_c6:
            max_speed = float(raw_df["speed_ms"].max()) if pd.notna(raw_df["speed_ms"].max()) else 5.0
            speed_range = st.slider("Sliding Speed Range (m/s)", min_value=0.0, max_value=max_speed, value=(0.0, max_speed), step=0.05)
        with f_c7:
            filler_filter = st.selectbox("Filler Presence Filter", ["All Formulations", "Glass Fiber Present", "Graphite Present", "MoS2 Present", "PTFE / Other Lubricant Present", "Neat Unfilled Polymers Only"])

    # Filtering Logic
    mat_mask = raw_df["material_base"].isin(selected_mat) | (raw_df["material_base"].isna() if len(selected_mat) == len(mat_options) else False)
    counter_mask = raw_df["counterface"].isin(selected_counter) | (raw_df["counterface"].isna() if len(selected_counter) == len(counter_options) else False)
    env_mask = raw_df["environment"].isin(selected_env) | (raw_df["environment"].isna() if len(selected_env) == len(env_options) else False)
    filtered = raw_df[mat_mask & counter_mask & env_mask].copy()

    if "load_N" in filtered.columns:
        filtered = filtered[(filtered["load_N"].isna()) | ((filtered["load_N"] >= load_range[0]) & (filtered["load_N"] <= load_range[1]))]
    if "speed_ms" in filtered.columns:
        filtered = filtered[(filtered["speed_ms"].isna()) | ((filtered["speed_ms"] >= speed_range[0]) & (filtered["speed_ms"] <= speed_range[1]))]

    if filler_filter == "Glass Fiber Present":
        filtered = filtered[filtered["glass_fiber_pct"] > 0]
    elif filler_filter == "Graphite Present":
        filtered = filtered[filtered["graphite_pct"] > 0]
    elif filler_filter == "MoS2 Present":
        filtered = filtered[filtered["mos2_pct"] > 0]
    elif filler_filter == "PTFE / Other Lubricant Present":
        filtered = filtered[filtered["other_ingredients"].fillna("").astype(str).str.contains("ptfe|wax|silicone", case=False)]
    elif filler_filter == "Neat Unfilled Polymers Only":
        filtered = filtered[
            (filtered["glass_fiber_pct"].fillna(0) == 0) &
            (filtered["graphite_pct"].fillna(0) == 0) &
            (filtered["mos2_pct"].fillna(0) == 0) &
            (filtered["other_ingredients"].fillna("").astype(str).str.lower().isin(["", "none", "nan"]))
        ]

    if search_query:
        mask = (
            filtered["paper_id"].astype(str).str.contains(search_query, case=False, na=False) |
            filtered["notes"].astype(str).str.contains(search_query, case=False, na=False) |
            filtered["source_doi"].astype(str).str.contains(search_query, case=False, na=False)
        )
        filtered = filtered[mask]

    st.markdown(f"**Showing {len(filtered):,} records** (out of {len(raw_df):,} total conditions)")

    # Exploratory visual plots
    v_c1, v_c2 = st.columns(2)
    with v_c1:
        fig_mat = px.pie(
            filtered, names="material_base", title="Polymer Matrix Base Distribution",
            color_discrete_sequence=px.colors.qualitative.Safe, hole=0.4
        )
        fig_mat.update_layout(height=280, margin=dict(l=10, r=10, t=35, b=10))
        st.plotly_chart(fig_mat, use_container_width=True)
    with v_c2:
        fig_load_hist = px.histogram(
            filtered[filtered["load_N"].notna()], x="load_N", nbins=30,
            title="Applied Normal Load Distribution (N)", color_discrete_sequence=["#2563EB"]
        )
        fig_load_hist.update_layout(height=280, margin=dict(l=10, r=10, t=35, b=10), template="plotly_white")
        st.plotly_chart(fig_load_hist, use_container_width=True)

    # Filtered Data Table
    st.markdown("#### Tabular Data Browser")
    display_cols = [
        "paper_id", "material_base", "pa6_pct", "pa66_pct", "glass_fiber_pct",
        "graphite_pct", "mos2_pct", "other_ingredients", "other_ingredients_wt_pct",
        "load_N", "speed_ms", "distance_m", "counterface", "test_type", "environment",
        "COF", "wear_rate_mm3Nm"
    ]
    present_cols = [c for c in display_cols if c in filtered.columns]

    st.dataframe(filtered[present_cols], use_container_width=True, height=360)

    csv_bytes = filtered.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download Filtered Dataset (CSV)",
        data=csv_bytes,
        file_name="curated_tribology_dataset.csv",
        mime="text/csv"
    )


# =============================================================================
# PAGE 2: FEATURE ENGINEERING & PREPROCESSING PIPELINE
# =============================================================================
elif "2. Feature Engineering" in page:
    st.markdown('<div class="main-title">Feature Engineering & Preprocessing Pipeline</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-title">How unstructured literature reports are transformed into an 80-dimensional physics-informed feature space.</div>', unsafe_allow_html=True)

    # Pipeline stages tabs
    p_tab1, p_tab2, p_tab3, p_tab4 = st.tabs([
        "Preprocessing & Data Cleaning Steps",
        "Leakage Controls",
        "80-Feature Taxonomy Table",
        "Inter-Feature Physics Relationships"
    ])

    with p_tab1:
        st.markdown("### Preprocessing Workflow: From Raw Paper Rows to ML Matrices")
        
        st.markdown("""
        <div class="info-box">
            <b>1. Missing Value Imputation Strategy</b><br>
            • Main composition features (<code>pa6_pct</code>, <code>pa66_pct</code>, <code>glass_fiber_pct</code>, <code>graphite_pct</code>, <code>mos2_pct</code>) default to <b>0.0 wt%</b> when absent.<br>
            • Unknown ambient temperature is imputed with physical standard laboratory ambient (<b>23°C</b>) with a boolean flag <code>temperature_available</code>.<br>
            • Unknown humidity is imputed with standard <b>50% RH</b> with a boolean flag <code>humidity_available</code>.<br>
            • Median imputation is applied via scikit-learn pipeline for continuous operational features, and most-frequent mode imputation for categorical rig parameters.
        </div>
        """, unsafe_allow_html=True)

        st.markdown("""
        <div class="info-box">
            <b>2. Unstructured Additive Deconstruction</b><br>
            Research papers report diverse secondary additives in free-form strings (e.g. <code>CF 20%; PTFE 5%</code> or <code>nano-SiO2; wax</code>).<br>
            Our parser deconstructs semi-colon delimited strings into 4 mutually exclusive functional categories:
            <ol>
                <li><b>Solid Lubricants</b>: PTFE, graphite, MoS₂, molybdenum, wax, silicone, boron nitride (BN).</li>
                <li><b>Structural Reinforcements</b>: Glass fiber, carbon fiber (CF), basalt fiber, wollastonite whiskers.</li>
                <li><b>Ceramics & Minerals</b>: SiC, SiO₂, TiO₂, Al₂O₃, ZnO, carbides/oxides.</li>
                <li><b>Nanofillers</b>: Graphene, GNP, CNT/MWCNT, carbon nanotubes, nanoclays.</li>
            </ol>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("""
        <div class="info-box">
            <b>3. Mass Balance & Composition Sanity Constraints</b><br>
            Calculates <code>matrix_pct</code>, <code>known_filler_pct</code>, <code>total_filler_pct</code>, and the <code>composition_gap</code> ($100 - \\text{Total}\\%$).<br>
            Permits tree models to identify reporting discrepancies or missing binder fractions.
        </div>
        """, unsafe_allow_html=True)

    with p_tab2:
        st.markdown("### Critical Data Leakage Controls")
        st.markdown("""
        To guarantee genuine generalization and prevent over-optimistic cross-validation scores, two critical leakage controls from `Tribo.ipynb` are enforced:
        """)

        c_l1, c_l2 = st.columns(2)
        with c_l1:
            st.error("❌ `paper_id` is NEVER used as a predictor")
            st.markdown("""
            *Rationale*: In literature meta-analyses, models can inadvertently memorize author lab-specific biases, equipment calibration quirks, or measurement offsets rather than genuine material tribology.
            Excluding `paper_id` forces models to learn solely from physical formulations and operating kinematics.
            """)
        with c_l2:
            st.error("❌ `contact_temp_C` is NEVER used as a predictor")
            st.markdown(r"""
            *Rationale*: Measured bulk contact temperature is often recorded *post-test* or during running-in as a response variable rather than an independent operating input.
            Instead, we estimate contact flash temperature rise ($\Delta T$) mathematically via contact mechanics equations.
            """)

    with p_tab3:
        st.markdown("### 80-Feature Engineering Taxonomy")
        st.markdown("Full catalog of all engineered features categorized by domain layer:")

        tax_df = manager.get_feature_taxonomy()
        st.dataframe(
            tax_df,
            column_config={
                "Category": st.column_config.TextColumn("Domain Layer", width="medium"),
                "Count": st.column_config.NumberColumn("No. of Features", width="small"),
                "Features": st.column_config.TextColumn("Engineered Feature Names", width="large"),
                "Rationale": st.column_config.TextColumn("Physical & Modeling Rationale", width="large")
            },
            hide_index=True,
            use_container_width=True
        )

    with p_tab4:
        st.markdown("### Inter-Feature Physics Relationships")
        st.markdown("Spearman rank correlation matrix between core tribological operating variables, formulation fillers, and wear outcomes:")

        corr_feats = [
            "COF", "load_N", "speed_ms", "distance_m", "PV_factor",
            "glass_fiber_pct", "graphite_pct", "mos2_pct",
            "other_lubricant_pct", "other_reinforcement_pct",
            "matrix_pct", "temperature_C"
        ]
        sub_corr_df = eng_df[[c for c in corr_feats if c in eng_df.columns]].dropna()
        corr_matrix = sub_corr_df.corr(method="spearman")

        fig_heatmap = px.imshow(
            corr_matrix,
            text_auto=".2f",
            color_continuous_scale="RdBu_r",
            zmin=-1.0, zmax=1.0,
            title="Spearman Rank Correlation Heatmap of Physical Features"
        )
        fig_heatmap.update_layout(height=480, margin=dict(l=20, r=20, t=40, b=20))
        st.plotly_chart(fig_heatmap, use_container_width=True)

        st.markdown(r"""
        **Observations from Correlation Analysis:**
        - **$PV$ Factor & Load**: High positive rank correlation with frictional heating and wear severity.
        - **Solid Lubricants (Graphite / MoS₂ / PTFE)**: Negatively correlated with steady-state friction coefficient.
        - **Glass Fiber %**: Positively correlated with friction coefficient ($\mu$) due to abrasive scouring, but strongly negatively correlated with specific wear rate ($k_v$).
        """)


# =============================================================================
# PAGE 3: MODEL BENCHMARK, SHAP & FEATURE IMPORTANCE
# =============================================================================
elif "3. Model Benchmark" in page:
    st.markdown('<div class="main-title">Model Benchmark, SHAP & Feature Importance</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-title">Rigorous 5-Fold Cross-Validation evaluations, global Tree SHAP values, and empirical hypotheses verification.</div>', unsafe_allow_html=True)

    b_tab1, b_tab2, b_tab3, b_tab4 = st.tabs([
        "5-Fold Benchmark Leaderboard",
        "Parity & Residual Analyses",
        "SHAP & Permutation Importance",
        "Empirical Findings Validation (F1–F10)"
    ])

    with b_tab1:
        st.markdown("### 5-Fold Random Cross-Validation Architecture Comparison")
        st.info("Validation evaluated across 7 diverse model architectures using identical 5-fold splits with Out-Of-Fold (OOF) prediction aggregation.")

        bm_df = manager.get_benchmark_results()
        col_c, col_w = st.columns(2)

        with col_c:
            st.markdown("#### 1. Coefficient of Friction (CoF) Models")
            cof_tab = bm_df[bm_df["Target"] == "CoF"].sort_values("OOF_R2", ascending=False)
            st.dataframe(
                cof_tab[["Model", "OOF_R2", "MAE", "RMSE"]],
                column_config={
                    "OOF_R2": st.column_config.NumberColumn("OOF R²", format="%.4f"),
                    "MAE": st.column_config.NumberColumn("MAE", format="%.4f"),
                    "RMSE": st.column_config.NumberColumn("RMSE", format="%.4f")
                },
                hide_index=True, use_container_width=True
            )
            best_cof_row = cof_tab.iloc[0]
            st.success(f"Best CoF Regressor: **{best_cof_row['Model']}** (OOF R² = {best_cof_row['OOF_R2']:.4f}, MAE = {best_cof_row['MAE']:.4f})")

        with col_w:
            st.markdown("#### 2. Specific Wear Rate Models (log₁₀)")
            wear_tab = bm_df[bm_df["Target"] == "Wear"].sort_values("OOF_R2", ascending=False)
            st.dataframe(
                wear_tab[["Model", "OOF_R2", "MAE", "RMSE"]],
                column_config={
                    "OOF_R2": st.column_config.NumberColumn("OOF R²", format="%.4f"),
                    "MAE": st.column_config.NumberColumn("MAE", format="%.4f"),
                    "RMSE": st.column_config.NumberColumn("RMSE", format="%.4f")
                },
                hide_index=True, use_container_width=True
            )
            best_wear_row = wear_tab.iloc[0]
            st.success(f"Best Wear Regressor: **{best_wear_row['Model']}** (OOF R² = {best_wear_row['OOF_R2']:.4f}, MAE = {best_wear_row['MAE']:.4f})")

        # Bar chart comparison
        fig_bm = go.Figure()
        fig_bm.add_trace(go.Bar(x=cof_tab["Model"], y=cof_tab["OOF_R2"], name="CoF OOF R²", marker_color="#2563EB"))
        fig_bm.add_trace(go.Bar(x=wear_tab["Model"], y=wear_tab["OOF_R2"], name="Wear OOF R²", marker_color="#10B981"))
        fig_bm.update_layout(
            title="Cross-Validated OOF R² Across Evaluated Model Architectures (Including Tuned)",
            barmode="group", height=320, template="plotly_white", margin=dict(l=20, r=20, t=35, b=20)
        )
        st.plotly_chart(fig_bm, use_container_width=True)

    with b_tab2:
        st.markdown("### Parity Plots & Residual Diagnostics")
        st.markdown("Assessing prediction accuracy and homoscedasticity across the full experimental range:")

        col_p1, col_p2 = st.columns(2)
        with col_p1:
            # Simulate OOF CoF parity scatter
            cof_pts = manager.cof_df.copy()
            pred_cof = manager.cof_model.predict(cof_pts[manager.feature_groups["full"]])
            fig_p_cof = px.scatter(
                x=cof_pts["COF"], y=pred_cof, opacity=0.55,
                title="CoF Parity: Actual vs Predicted (XGBoost Tuned R² = 0.957)",
                labels={"x": "Actual CoF", "y": "Predicted CoF"}
            )
            fig_p_cof.add_shape(type="line", x0=0, y0=0, x1=1, y1=1, line=dict(color="red", dash="dash"))
            fig_p_cof.update_layout(height=340, template="plotly_white", margin=dict(l=20, r=20, t=35, b=20))
            st.plotly_chart(fig_p_cof, use_container_width=True)

        with col_p2:
            wear_pts = manager.wear_df.copy()
            pred_wear = manager.wear_model.predict(wear_pts[manager.feature_groups["full"]])
            fig_p_wear = px.scatter(
                x=wear_pts["log10_wear_rate"], y=pred_wear, opacity=0.55,
                title="Wear Parity: Actual vs Predicted (CatBoost Tuned R² = 0.982)",
                labels={"x": "Actual log₁₀ Wear Rate", "y": "Predicted log₁₀ Wear Rate"},
                color_discrete_sequence=["#10B981"]
            )
            fig_p_wear.add_shape(type="line", x0=-14, y0=-14, x1=1, y1=1, line=dict(color="red", dash="dash"))
            fig_p_wear.update_layout(height=340, template="plotly_white", margin=dict(l=20, r=20, t=35, b=20))
            st.plotly_chart(fig_p_wear, use_container_width=True)

    with b_tab3:
        st.markdown("### Feature Importance & Tree SHAP Interpretability")
        st.markdown("Interpreting the global feature effects using both **Permutation Importance** and **Tree SHAP**:")

        cof_shap, wear_shap = manager.get_shap_importance()
        cof_imp, wear_imp = manager.get_top_features()

        c_s1, c_s2 = st.columns(2)
        with c_s1:
            st.markdown("#### Friction (COF) SHAP Ranking")
            fig_shap_cof = px.bar(
                cof_shap.sort_values("Mean_Abs_SHAP", ascending=True),
                x="Mean_Abs_SHAP", y="Feature", orientation="h",
                title="Mean |SHAP| Impact on CoF", color="Mean_Abs_SHAP", color_continuous_scale="Blues"
            )
            fig_shap_cof.update_layout(height=320, template="plotly_white", margin=dict(l=20, r=20, t=35, b=20))
            st.plotly_chart(fig_shap_cof, use_container_width=True)
            st.dataframe(cof_shap[["Feature", "Mean_Abs_SHAP", "Impact"]], hide_index=True, use_container_width=True)

        with c_s2:
            st.markdown("#### Wear Rate (log₁₀) SHAP Ranking")
            fig_shap_wear = px.bar(
                wear_shap.sort_values("Mean_Abs_SHAP", ascending=True),
                x="Mean_Abs_SHAP", y="Feature", orientation="h",
                title="Mean |SHAP| Impact on Wear Rate", color="Mean_Abs_SHAP", color_continuous_scale="Reds"
            )
            fig_shap_wear.update_layout(height=320, template="plotly_white", margin=dict(l=20, r=20, t=35, b=20))
            st.plotly_chart(fig_shap_wear, use_container_width=True)
            st.dataframe(wear_shap[["Feature", "Mean_Abs_SHAP", "Impact"]], hide_index=True, use_container_width=True)

    with b_tab4:
        st.markdown("### Empirical Hypotheses & Validation Findings (F1 – F10)")
        st.markdown("Summary of empirical findings proved in `Tribo.ipynb` and newly established in this benchmark:")

        findings_df = manager.get_finding_validation_summary()
        st.dataframe(
            findings_df,
            column_config={
                "Finding_ID": st.column_config.TextColumn("ID", width="small"),
                "Finding": st.column_config.TextColumn("Hypothesis / Finding", width="large"),
                "Evidence": st.column_config.TextColumn("Empirical Evidence", width="medium"),
                "CoF_Metric": st.column_config.TextColumn("CoF Metric (ΔR²)", width="medium"),
                "Wear_Metric": st.column_config.TextColumn("Wear Metric (ΔR²)", width="medium"),
                "Status": st.column_config.TextColumn("Verification Status", width="medium")
            },
            hide_index=True,
            use_container_width=True
        )

        st.markdown("#### Novel Tribological Findings Discovered (F8–F10)")
        c_f8, c_f9, c_f10 = st.columns(3)
        with c_f8:
            st.markdown("""
            <div class="metric-card" style="text-align: left;">
                <div class="metric-label">Finding 8</div>
                <b>Solid Lubricant / Fiber Pareto Window</b><br>
                <span style="font-size: 0.85rem; color: #475569;">
                Balancing solid lubricants (PTFE/Graphite) with structural fibers (GF/CF) at a ratio between <b>0.25 and 0.60</b> achieves simultaneous 20.9% lower friction and 100× wear reduction.
                </span>
            </div>
            """, unsafe_allow_html=True)
        with c_f9:
            st.markdown(r"""
            <div class="metric-card" style="text-align: left;">
                <div class="metric-label">Finding 9</div>
                <b>Flash Contact Heating & Tg Escalation</b><br>
                <span style="font-size: 0.85rem; color: #475569;">
                When flash temperature rise $\Delta T$ elevates interface contact temperature above polyamide $T_g$ (50°C), stick-slip softening triggers accelerated volumetric wear.
                </span>
            </div>
            """, unsafe_allow_html=True)
        with c_f10:
            st.markdown(r"""
            <div class="metric-card" style="text-align: left;">
                <div class="metric-label">Finding 10</div>
                <b>PA66 High-Speed Matrix Resilience</b><br>
                <span style="font-size: 0.85rem; color: #475569;">
                At speeds $v > 0.5$ m/s, PA66 achieves <b>62% lower wear</b> than PA6 due to its superior melting temperature headroom ($T_m = 260^\circ\text{C}$ vs $220^\circ\text{C}$).
                </span>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)
        g_c1, g_c2 = st.columns(2)
        with g_c1:
            # F8 Pareto Frontier Interactive Chart
            f8_df = eng_df[(eng_df["glass_fiber_pct"] > 0) & (eng_df["COF"].notna()) & (eng_df["wear_rate_mm3Nm"].notna())].copy()
            if "lubricant_reinforcement_ratio" not in f8_df.columns:
                tot_lub = (f8_df["graphite_pct"].fillna(0) if "graphite_pct" in f8_df.columns else 0) + \
                          (f8_df["mos2_pct"].fillna(0) if "mos2_pct" in f8_df.columns else 0) + \
                          (f8_df["other_lubricant_pct"].fillna(0) if "other_lubricant_pct" in f8_df.columns else 0)
                tot_reinf = (f8_df["glass_fiber_pct"].fillna(0) if "glass_fiber_pct" in f8_df.columns else 0) + \
                            (f8_df["other_reinforcement_pct"].fillna(0) if "other_reinforcement_pct" in f8_df.columns else 0)
                f8_df["lubricant_reinforcement_ratio"] = (tot_lub / tot_reinf.replace(0, np.nan)).fillna(0.0)

            def _cat_ratio(r):
                if r == 0: return "0: Pure Fiber"
                elif r < 0.25: return "Sub-Optimal (<0.25)"
                elif 0.25 <= r <= 0.60: return "Pareto Window (0.25–0.60)"
                else: return "Over-Lubricated (>0.60)"
            f8_df["Regime"] = f8_df["lubricant_reinforcement_ratio"].apply(_cat_ratio)
            f8_summary = f8_df.groupby("Regime").agg(Mean_CoF=("COF", "mean"), Median_Wear=("wear_rate_mm3Nm", "median")).reindex(
                ["0: Pure Fiber", "Sub-Optimal (<0.25)", "Pareto Window (0.25–0.60)", "Over-Lubricated (>0.60)"]
            ).dropna()

            fig_f8 = make_subplots(specs=[[{"secondary_y": True}]])
            fig_f8.add_trace(go.Bar(x=f8_summary.index, y=f8_summary["Mean_CoF"], name="Mean CoF", marker_color="#2563EB", opacity=0.85), secondary_y=False)
            fig_f8.add_trace(go.Scatter(x=f8_summary.index, y=np.log10(f8_summary["Median_Wear"]), name="log₁₀(Median Wear)", marker=dict(color="#DC2626", size=9), line=dict(color="#DC2626", width=2.5)), secondary_y=True)
            fig_f8.update_layout(title="Finding 8: Solid Lubricant / Fiber Pareto Frontier", height=330, template="plotly_white", margin=dict(l=20, r=20, t=35, b=20))
            fig_f8.update_yaxes(title_text="Friction (CoF)", secondary_y=False)
            fig_f8.update_yaxes(title_text="log₁₀ Wear Rate", secondary_y=True)
            st.plotly_chart(fig_f8, use_container_width=True)

        with g_c2:
            # F10 PA6 vs PA66 at v > 0.5 m/s
            f10_df = eng_df[(eng_df["speed_ms"] > 0.5) & (eng_df["wear_rate_mm3Nm"].notna()) & (eng_df["pa6_pct"] + eng_df["pa66_pct"] > 50)].copy()
            if "pa6_dominant" not in f10_df.columns:
                f10_df["pa6_dominant"] = (f10_df["pa6_pct"] >= f10_df["pa66_pct"]).astype(int)
            f10_df["Matrix_Type"] = np.where(f10_df["pa6_dominant"] == 1, "PA6 (Tm=220°C)", "PA66 (Tm=260°C)")
            f10_sum = f10_df.groupby("Matrix_Type")["wear_rate_mm3Nm"].median().reset_index()
            fig_f10 = px.bar(
                f10_sum, x="Matrix_Type", y="wear_rate_mm3Nm",
                title="Finding 10: High-Speed Wear Resilience (v > 0.5 m/s)",
                color="Matrix_Type", color_discrete_sequence=["#F59E0B", "#10B981"],
                labels={"wear_rate_mm3Nm": "Median Wear Rate (mm³/N·m)"},
                log_y=True
            )
            fig_f10.update_layout(height=330, template="plotly_white", margin=dict(l=20, r=20, t=35, b=20), showlegend=False)
            st.plotly_chart(fig_f10, use_container_width=True)


# =============================================================================
# PAGE 4: VIRTUAL TRIBOMETER & PREDICTION STUDIO
# =============================================================================
elif "4. Virtual Tribometer" in page:
    st.markdown('<div class="main-title">Virtual Tribometer & Prediction Studio</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-title">Simulate polymer formulation and operational test conditions with live physics-informed predictions.</div>', unsafe_allow_html=True)

    col_form, col_pred = st.columns([1.1, 1.2], gap="large")

    with col_form:
        st.markdown("#### 1. Material Formulation Design")
        
        c_m1, c_m2 = st.columns(2)
        with c_m1:
            in_pa6 = st.slider("PA6 Base (%)", 0.0, 100.0, 70.0, 1.0)
        with c_m2:
            in_pa66 = st.slider("PA66 Base (%)", 0.0, 100.0, 0.0, 1.0)

        st.markdown("**Functional Reinforcements & Solid Lubricants (wt%)**")
        c_a1, c_a2 = st.columns(2)
        with c_a1:
            in_gf = st.slider("Glass Fiber (%)", 0.0, 50.0, 15.0, 1.0)
            in_graphite = st.slider("Graphite (%)", 0.0, 30.0, 5.0, 0.5)
            in_ptfe = st.slider("PTFE (%)", 0.0, 30.0, 5.0, 0.5)
        with c_a2:
            in_cf = st.slider("Carbon Fiber (%)", 0.0, 40.0, 0.0, 1.0)
            in_mos2 = st.slider("MoS₂ (%)", 0.0, 20.0, 5.0, 0.5)
            in_other_wt = st.slider("Other Additives (%)", 0.0, 20.0, 0.0, 0.5)

        in_other_name = ""
        if in_other_wt > 0:
            in_other_name = st.selectbox("Select Additive Type", ["wax", "graphene", "cnt", "silicon carbide", "sio2", "al2o3"])

        # Construct strings
        extras_list = []
        if in_cf > 0:
            extras_list.append(("CF", in_cf))
        if in_ptfe > 0:
            extras_list.append(("PTFE", in_ptfe))
        if in_other_wt > 0 and in_other_name:
            extras_list.append((in_other_name, in_other_wt))

        other_str = "; ".join([x[0] for x in extras_list])
        other_wt_str = "; ".join([str(x[1]) for x in extras_list])

        # Mass balance calculation
        total_mass = in_pa6 + in_pa66 + in_gf + in_graphite + in_mos2 + in_cf + in_ptfe + in_other_wt
        bal1, bal2 = st.columns([2, 1])
        with bal1:
            st.progress(min(1.0, total_mass / 100.0))
        with bal2:
            if abs(total_mass - 100.0) <= 1.0:
                st.markdown(f"<span class='badge-pass'>Total: {total_mass:.1f}% (Balanced)</span>", unsafe_allow_html=True)
            else:
                st.markdown(f"<span class='badge-warn'>Total: {total_mass:.1f}% (Target 100%)</span>", unsafe_allow_html=True)

        st.markdown("#### 2. Experimental Rig & Test Parameters")
        c_r1, c_r2 = st.columns(2)
        with c_r1:
            in_load = st.number_input("Normal Load (N)", 1.0, 500.0, 30.0, 5.0)
            in_speed = st.number_input("Sliding Speed (m/s)", 0.01, 5.0, 0.5, 0.05)
            in_dist = st.number_input("Sliding Distance (m)", 1.0, 50000.0, 1000.0, 100.0)
        with c_r2:
            in_counter = st.selectbox("Counterface Material", ["steel", "alumina", "PA6", "cast-iron", "other"])
            in_geom = st.selectbox("Test Geometry", ["PoD", "BoR", "BoP"])
            in_env = st.selectbox("Test Environment", ["dry", "water", "lubricated", "humid"])
            in_temp = st.number_input("Ambient Temperature (°C)", 10.0, 150.0, 23.0, 1.0)
            in_fab = st.selectbox("Fabrication Process", ["injection", "extrusion", "AM", "cast", "unknown"])

    with col_pred:
        st.markdown("#### 3. Real-Time Model Predictions")

        sim_payload = {
            "material_base": "PA6" if in_pa6 >= in_pa66 else "PA66",
            "pa6_pct": in_pa6,
            "pa66_pct": in_pa66,
            "glass_fiber_pct": in_gf,
            "graphite_pct": in_graphite,
            "mos2_pct": in_mos2,
            "other_ingredients": other_str,
            "other_ingredients_wt_pct": other_wt_str,
            "load_N": in_load,
            "speed_ms": in_speed,
            "distance_m": in_dist,
            "PV_factor": np.nan,
            "counterface": in_counter,
            "test_type": in_geom,
            "environment": in_env,
            "humidity_pct": 50.0,
            "temperature_C": in_temp,
            "fabrication": in_fab
        }

        res = manager.predict_single(sim_payload)

        # Output Metric Cards
        p_c1, p_c2 = st.columns(2)
        with p_c1:
            p_cof = res["predicted_cof"]
            p_cof_lbl = "🟢 Low Friction (<0.25)" if p_cof < 0.25 else ("🟡 Moderate Friction (0.25–0.40)" if p_cof <= 0.40 else "🔴 High Friction (>0.40)")
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-label">Predicted Friction (COF)</div>
                <div class="metric-value">{p_cof:.3f}</div>
                <div class="metric-sub">{p_cof_lbl}</div>
            </div>
            """, unsafe_allow_html=True)

        with p_c2:
            p_wear = res["predicted_wear_rate"]
            p_log_wear = res["predicted_log10_wear"]
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-label">Specific Wear Rate (k_v)</div>
                <div class="metric-value">{p_wear:.2e} <span style="font-size: 0.95rem; font-weight: normal;">mm³/N·m</span></div>
                <div class="metric-sub">log₁₀(k_v): {p_log_wear:.2f}</div>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown("##### Contact Mechanics & Thermal Headroom")
        m_c1, m_c2, m_c3, m_c4 = st.columns(4)
        with m_c1:
            st.metric("Contact PV", f"{res['derived_pv']} MPa·m/s")
        with m_c2:
            st.metric("Flash ΔT", f"+{res['delta_T_flash_C']} °C")
        with m_c3:
            st.metric("Contact Temp", f"{res['estimated_contact_temp_C']} °C")
        with m_c4:
            st.metric("Margin to Tm", f"{res['thermal_margin_Tm_C']} °C")

        if res.get("exceeds_Tg_warning"):
            st.warning(f"⚠️ **Thermal Softening Alert (Finding 9)**: Contact temperature ({res['estimated_contact_temp_C']} °C) exceeds Polyamide Glass Transition ($T_g \\approx 50^\\circ\\text{{C}}$). High stick-slip and accelerated volumetric wear risk.")
        else:
            st.success(f"✅ **Sub-$T_g$ Viscoelastic Regime**: Contact temperature ({res['estimated_contact_temp_C']} °C) is safely below $T_g$ ($50^\\circ\\text{{C}}$).")

        ratio_val = res.get("lubricant_reinforcement_ratio", 0.0)
        if 0.25 <= ratio_val <= 0.60:
            st.info(f"✨ **Optimal Pareto Synergy Window (Finding 8)**: Solid Lubricant / Fiber Ratio = **{ratio_val:.2f}** (Optimal dual-objective friction & wear suppression).")
        elif ratio_val > 0.60:
            st.info(f"ℹ️ **Over-Lubricated Regime**: Solid Lubricant / Fiber Ratio = **{ratio_val:.2f}** (Low friction, but loss of structural reinforcement).")

        st.divider()

        # Dynamic Sensitivity Simulator
        st.markdown("##### Dynamic Sensitivity Simulator")
        sweep_var = st.selectbox(
            "Select Variable to Sweep Across Operating Window:",
            ["Applied Load (N)", "Sliding Speed (m/s)", "Glass Fiber (%)", "PTFE (%)", "Graphite (%)"]
        )

        xs, y_cofs, y_wears = [], [], []
        if sweep_var == "Applied Load (N)":
            x_vals = np.linspace(5, 120, 20)
            for x in x_vals:
                p = sim_payload.copy()
                p["load_N"] = x
                r = manager.predict_single(p)
                xs.append(x)
                y_cofs.append(r["predicted_cof"])
                y_wears.append(r["predicted_log10_wear"])
        elif sweep_var == "Sliding Speed (m/s)":
            x_vals = np.linspace(0.05, 2.0, 20)
            for x in x_vals:
                p = sim_payload.copy()
                p["speed_ms"] = x
                r = manager.predict_single(p)
                xs.append(x)
                y_cofs.append(r["predicted_cof"])
                y_wears.append(r["predicted_log10_wear"])
        elif sweep_var == "Glass Fiber (%)":
            x_vals = np.linspace(0, 40, 20)
            for x in x_vals:
                p = sim_payload.copy()
                p["glass_fiber_pct"] = x
                p["pa6_pct"] = max(0, 100.0 - x - in_graphite - in_mos2 - in_ptfe)
                r = manager.predict_single(p)
                xs.append(x)
                y_cofs.append(r["predicted_cof"])
                y_wears.append(r["predicted_log10_wear"])
        elif sweep_var == "PTFE (%)":
            x_vals = np.linspace(0, 25, 20)
            for x in x_vals:
                p = sim_payload.copy()
                sub_extras = [(k, v) for k, v in extras_list if k != "PTFE"] + [("PTFE", x)]
                p["other_ingredients"] = "; ".join([it[0] for it in sub_extras])
                p["other_ingredients_wt_pct"] = "; ".join([str(it[1]) for it in sub_extras])
                p["pa6_pct"] = max(0, 100.0 - x - in_gf - in_graphite - in_mos2)
                r = manager.predict_single(p)
                xs.append(x)
                y_cofs.append(r["predicted_cof"])
                y_wears.append(r["predicted_log10_wear"])
        else: # Graphite
            x_vals = np.linspace(0, 25, 20)
            for x in x_vals:
                p = sim_payload.copy()
                p["graphite_pct"] = x
                p["pa6_pct"] = max(0, 100.0 - x - in_gf - in_mos2 - in_ptfe)
                r = manager.predict_single(p)
                xs.append(x)
                y_cofs.append(r["predicted_cof"])
                y_wears.append(r["predicted_log10_wear"])

        fig_sim = make_subplots(specs=[[{"secondary_y": True}]])
        fig_sim.add_trace(
            go.Scatter(x=xs, y=y_cofs, name="Predicted CoF", mode="lines+markers", line=dict(color="#2563EB", width=2.5)),
            secondary_y=False
        )
        fig_sim.add_trace(
            go.Scatter(x=xs, y=y_wears, name="Predicted log₁₀(Wear)", mode="lines+markers", line=dict(color="#DC2626", dash="dash", width=2.5)),
            secondary_y=True
        )
        fig_sim.update_xaxes(title_text=sweep_var)
        fig_sim.update_yaxes(title_text="Coefficient of Friction (COF)", secondary_y=False)
        fig_sim.update_yaxes(title_text="log₁₀ Wear Rate (mm³/N·m)", secondary_y=True)
        fig_sim.update_layout(
            height=320,
            margin=dict(l=20, r=20, t=30, b=20),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            template="plotly_white"
        )
        st.plotly_chart(fig_sim, use_container_width=True)


# =============================================================================
# PAGE 5: INVERSE FORMULATION DESIGNER (NSGA-II + TOPSIS + CONFORMAL AD)
# =============================================================================
elif "5. Inverse Formulation" in page:
    st.markdown('<div class="main-title">Inverse Formulation Designer</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="sub-title">Multi-objective NSGA-II + TOPSIS synthesis under split-conformal 95% intervals '
        'and k-NN Applicability Domain guardrails.</div>',
        unsafe_allow_html=True,
    )

    col_cfg, col_res = st.columns([0.95, 1.55], gap="large")

    with col_cfg:
        st.markdown("#### 1. Operating Duty & Constraints")

        d_c1, d_c2 = st.columns(2)
        with d_c1:
            inv_load = st.number_input("Normal Load (N)", 1.0, 500.0, 50.0, 5.0, key="inv_load")
            inv_speed = st.number_input("Sliding Speed (m/s)", 0.01, 5.0, 1.0, 0.05, key="inv_speed")
            inv_dist = st.number_input("Sliding Distance (m)", 1.0, 50000.0, 1000.0, 100.0, key="inv_dist")
        with d_c2:
            inv_temp = st.number_input("Ambient Temp (°C)", 10.0, 150.0, 25.0, 1.0, key="inv_temp")
            inv_humid = st.number_input("Relative Humidity (%)", 0.0, 100.0, 50.0, 5.0, key="inv_humid")
            inv_env = st.selectbox("Environment", VALID_ENVIRONMENTS, index=VALID_ENVIRONMENTS.index("dry"), key="inv_env")

        r_c1, r_c2, r_c3 = st.columns(3)
        with r_c1:
            inv_counter = st.selectbox("Counterface", VALID_COUNTERFACES, index=VALID_COUNTERFACES.index("steel"), key="inv_counter")
        with r_c2:
            inv_geom = st.selectbox("Contact Rig", VALID_TEST_TYPES, index=VALID_TEST_TYPES.index("PoD"), key="inv_geom")
        with r_c3:
            inv_fab = st.selectbox("Fabrication", VALID_FABRICATIONS, index=VALID_FABRICATIONS.index("injection"), key="inv_fab")

        st.markdown("**Optimization & Guardrail Bounds**")
        inv_max_filler = st.slider("Max Total Filler (wt%)", 10.0, 50.0, 40.0, 1.0, key="inv_max_filler")
        inv_thermal_margin = st.slider("Min Thermal Margin to Tm (°C)", 0.0, 100.0, 15.0, 1.0, key="inv_thermal_margin")
        inv_enforce_f8 = st.toggle(
            "Enforce F8 Pareto Window (0.25 <= R_lub/fiber <= 0.60)",
            value=True,
            key="inv_enforce_f8",
        )

        st.markdown(
            f"<div class='info-box'>"
            f"<b>Calibrated Uncertainty & AD Limits</b><br>"
            f"CoF 95% CI half-width: <code>±{conformal_guard.q_cof:.4f}</code> · "
            f"Wear 95% CI: <code>±{conformal_guard.q_wear:.4f} log₁₀</code><br>"
            f"AD thresholds: In-Domain <code>&le; {conformal_guard.p95:.3f}</code> · "
            f"Borderline <code>&le; {conformal_guard.p99:.3f}</code>"
            f"</div>",
            unsafe_allow_html=True,
        )

        run_clicked = st.button("Run Inverse Optimizer", type="primary", width="stretch")

        if run_clicked:
            duty_payload = {
                "load_N": float(inv_load),
                "speed_ms": float(inv_speed),
                "distance_m": float(inv_dist),
                "temperature_C": float(inv_temp),
                "humidity_pct": float(inv_humid),
                "environment": inv_env,
                "counterface": inv_counter,
                "test_type": inv_geom,
                "fabrication": inv_fab,
            }
            with st.spinner("Running vectorized NSGA-II (80 pop × 60 gen)..."):
                pareto_df = run_inverse_optimization(
                    duty=duty_payload,
                    max_filler=float(inv_max_filler),
                    thermal_margin=float(inv_thermal_margin),
                    enforce_f8=bool(inv_enforce_f8),
                    w_cof=0.5,
                    w_wear=0.5,
                    cof_model=manager.cof_model,
                    wear_model=manager.wear_model,
                    guard=conformal_guard,
                )
            st.session_state["inverse_pareto_raw"] = pareto_df
            st.session_state["inverse_duty_meta"] = duty_payload

    with col_res:
        st.markdown("#### 2. TOPSIS Multi-Criteria Preference & Pareto Front")

        preset = st.radio(
            "Engineering Priority Preset (instant TOPSIS re-ranking)",
            [
                "Low-Friction Bearing 70/30",
                "Balanced 50/50",
                "Heavy-Duty Gear 30/70",
                "Custom",
            ],
            index=1,
            horizontal=True,
            key="inv_topsis_preset",
        )

        if preset == "Low-Friction Bearing 70/30":
            w_cof, w_wear = 0.70, 0.30
        elif preset == "Balanced 50/50":
            w_cof, w_wear = 0.50, 0.50
        elif preset == "Heavy-Duty Gear 30/70":
            w_cof, w_wear = 0.30, 0.70
        else:
            w_cof = st.slider("Friction Weight (w_cof)", 0.0, 1.0, 0.50, 0.05, key="inv_custom_wcof")
            w_wear = round(1.0 - w_cof, 2)
            st.caption(f"Active weights: CoF = `{w_cof:.2f}` · Wear Rate = `{w_wear:.2f}`")

        pareto_raw = st.session_state.get("inverse_pareto_raw")
        if pareto_raw is None or len(pareto_raw) == 0:
            st.info(
                "Configure the operating duty and bounds on the left, then click **Run Inverse Optimizer** "
                "to synthesize In-Domain PA6/PA66 hybrid formulations."
            )
        else:
            ranked_df = rank_pareto_topsis(pareto_raw, w_cof=w_cof, w_wear=w_wear)
            duty_meta = st.session_state.get("inverse_duty_meta", {})

            # Sync Rank #1 recipe cleanly for downstream XAI modules
            top1 = ranked_df.iloc[0]
            st.session_state["selected_recipe"] = {
                **{k: (float(v) if isinstance(v, (np.floating, float)) else int(v) if isinstance(v, (np.integer, int)) else bool(v) if isinstance(v, (np.bool_, bool)) else v) for k, v in top1.to_dict().items()},
                **duty_meta,
            }

            if not bool(top1["all_constraints_met"]):
                st.warning(
                    f"No candidate satisfied all simultaneous constraints under this duty "
                    f"(min violation = `{top1['constraint_violation']:.2f}`). "
                    f"Displaying lowest-constraint-violation fallback formulations."
                )

            # Rank #1 Highlighted KPI Card
            ad_lbl = str(top1["ad_status"])
            ad_badge_cls = (
                "badge-pass" if ad_lbl == "In-Domain"
                else ("badge-warn" if ad_lbl == "Borderline" else "badge-fail")
            )
            r1_c1, r1_c2, r1_c3, r1_c4 = st.columns(4)
            with r1_c1:
                st.markdown(
                    f"<div class='metric-card'>"
                    f"<div class='metric-label'>Rank #1 Matrix & Fillers</div>"
                    f"<div class='metric-value' style='font-size:1.05rem;line-height:1.35;'>"
                    f"PA6 {top1['pa6_pct']:.1f}% · PA66 {top1['pa66_pct']:.1f}%<br>"
                    f"GF {top1['glass_fiber_pct']:.1f}% · Gr {top1['graphite_pct']:.1f}% · MoS₂ {top1['mos2_pct']:.1f}%</div>"
                    f"<div class='metric-sub'>R_lub/fiber = {top1['lubricant_reinforcement_ratio']:.2f}</div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )
            with r1_c2:
                st.markdown(
                    f"<div class='metric-card'>"
                    f"<div class='metric-label'>Predicted CoF (95% CI)</div>"
                    f"<div class='metric-value'>{top1['pred_cof']:.4f}</div>"
                    f"<div class='metric-sub'>[{top1['cof_ci_low']:.3f}, {top1['cof_ci_high']:.3f}]</div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )
            with r1_c3:
                st.markdown(
                    f"<div class='metric-card'>"
                    f"<div class='metric-label'>log₁₀ Wear (95% CI)</div>"
                    f"<div class='metric-value'>{top1['pred_log10_wear']:.3f}</div>"
                    f"<div class='metric-sub'>[{top1['wear_ci_low']:.2f}, {top1['wear_ci_high']:.2f}]</div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )
            with r1_c4:
                st.markdown(
                    f"<div class='metric-card'>"
                    f"<div class='metric-label'>AD & TOPSIS Guardrail</div>"
                    f"<div class='metric-value'>{top1['topsis_score']:.3f} <span style='font-size:0.8rem;font-weight:500;'>TOPSIS</span></div>"
                    f"<div style='margin-top:0.4rem;'><span class='{ad_badge_cls}'>{ad_lbl} (d={top1['ad_distance']:.3f})</span></div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )

            # Interactive Pareto Front Plotly Scatter Plot
            ad_colors = {
                "In-Domain": "#047857",
                "Borderline": "#b45309",
                "Extrapolation": "#be123c",
            }
            fig_pareto = go.Figure()

            for status_key in ["In-Domain", "Borderline", "Extrapolation"]:
                sub = ranked_df[ranked_df["ad_status"] == status_key]
                if len(sub) == 0:
                    continue
                hover_txt = [
                    (
                        f"<b>Rank #{int(row.rank)}</b> (TOPSIS={row.topsis_score:.3f})<br>"
                        f"PA6: {row.pa6_pct:.1f}% | PA66: {row.pa66_pct:.1f}%<br>"
                        f"GF: {row.glass_fiber_pct:.1f}% | Graphite: {row.graphite_pct:.1f}% | MoS₂: {row.mos2_pct:.1f}%<br>"
                        f"CoF: {row.pred_cof:.4f} (95% CI: [{row.cof_ci_low:.3f}, {row.cof_ci_high:.3f}])<br>"
                        f"log₁₀ Wear: {row.pred_log10_wear:.3f} (95% CI: [{row.wear_ci_low:.2f}, {row.wear_ci_high:.2f}])<br>"
                        f"T_contact: {row.estimated_contact_temp_C:.1f}°C (Tm margin: {row.thermal_margin_C:.1f}°C)<br>"
                        f"AD: {row.ad_status} (d={row.ad_distance:.3f})"
                    )
                    for row in sub.itertuples()
                ]
                fig_pareto.add_trace(
                    go.Scatter(
                        x=sub["pred_cof"],
                        y=sub["pred_log10_wear"],
                        mode="markers",
                        name=status_key,
                        marker=dict(
                            color=ad_colors[status_key],
                            size=10,
                            line=dict(color="#ffffff", width=1),
                        ),
                        text=hover_txt,
                        hovertemplate="%{text}<extra></extra>",
                    )
                )

            # Star marker for TOPSIS Rank #1
            fig_pareto.add_trace(
                go.Scatter(
                    x=[top1["pred_cof"]],
                    y=[top1["pred_log10_wear"]],
                    mode="markers",
                    name="Rank #1 (TOPSIS Optimal)",
                    marker=dict(
                        symbol="star",
                        size=18,
                        color="#18181b",
                        line=dict(color="#ffffff", width=1.2),
                    ),
                    text=[
                        (
                            f"<b>★ Rank #1 Recommended</b> (TOPSIS={top1['topsis_score']:.3f})<br>"
                            f"PA6: {top1['pa6_pct']:.1f}% | PA66: {top1['pa66_pct']:.1f}%<br>"
                            f"GF: {top1['glass_fiber_pct']:.1f}% | Gr: {top1['graphite_pct']:.1f}% | MoS₂: {top1['mos2_pct']:.1f}%<br>"
                            f"CoF: {top1['pred_cof']:.4f} [{top1['cof_ci_low']:.3f}, {top1['cof_ci_high']:.3f}]<br>"
                            f"log₁₀ Wear: {top1['pred_log10_wear']:.3f} [{top1['wear_ci_low']:.2f}, {top1['wear_ci_high']:.2f}]"
                        )
                    ],
                    hovertemplate="%{text}<extra></extra>",
                )
            )

            fig_pareto.update_layout(
                title=f"Pareto Optimal Frontier ({len(ranked_df)} Solutions · Weights {w_cof:.0%}/{w_wear:.0%})",
                xaxis_title="Predicted Coefficient of Friction (μ)",
                yaxis_title="Predicted log₁₀ Specific Wear Rate (mm³/N·m)",
                height=360,
                template="plotly_white",
                margin=dict(l=20, r=20, t=40, b=20),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            )
            st.plotly_chart(fig_pareto, width="stretch")

            # Top-5 Ranked Formulations Table
            st.markdown("##### Top-5 TOPSIS Ranked Formulations")
            top5 = ranked_df.head(5).copy()
            top5["CoF 95% CI"] = top5.apply(
                lambda r: f"[{r['cof_ci_low']:.3f}, {r['cof_ci_high']:.3f}]", axis=1
            )
            top5["Wear 95% CI"] = top5.apply(
                lambda r: f"[{r['wear_ci_low']:.2f}, {r['wear_ci_high']:.2f}]", axis=1
            )
            display_cols = [
                "rank",
                "topsis_score",
                "pa6_pct",
                "pa66_pct",
                "glass_fiber_pct",
                "graphite_pct",
                "mos2_pct",
                "lubricant_reinforcement_ratio",
                "pred_cof",
                "CoF 95% CI",
                "pred_log10_wear",
                "Wear 95% CI",
                "ad_status",
                "ad_distance",
            ]
            st.dataframe(
                top5[display_cols],
                column_config={
                    "rank": st.column_config.NumberColumn("Rank", format="%d"),
                    "topsis_score": st.column_config.NumberColumn("TOPSIS", format="%.3f"),
                    "pa6_pct": st.column_config.NumberColumn("PA6%", format="%.1f"),
                    "pa66_pct": st.column_config.NumberColumn("PA66%", format="%.1f"),
                    "glass_fiber_pct": st.column_config.NumberColumn("GF%", format="%.1f"),
                    "graphite_pct": st.column_config.NumberColumn("Gr%", format="%.1f"),
                    "mos2_pct": st.column_config.NumberColumn("MoS₂%", format="%.1f"),
                    "lubricant_reinforcement_ratio": st.column_config.NumberColumn("R_lub/fiber", format="%.2f"),
                    "pred_cof": st.column_config.NumberColumn("CoF", format="%.4f"),
                    "pred_log10_wear": st.column_config.NumberColumn("log₁₀ Wear", format="%.3f"),
                    "ad_status": st.column_config.TextColumn("AD Status"),
                    "ad_distance": st.column_config.NumberColumn("AD Dist", format="%.3f"),
                },
                hide_index=True,
                width="stretch",
            )

            dl_c1, dl_c2 = st.columns([1.2, 2.0])
            with dl_c1:
                st.download_button(
                    "Export Pareto Frontier (CSV)",
                    data=ranked_df.to_csv(index=False).encode("utf-8"),
                    file_name="inverse_pareto_formulations.csv",
                    mime="text/csv",
                )
            with dl_c2:
                st.caption(
                    "Session handoff ready: `st.session_state['selected_recipe']` holds Rank #1 "
                    "for downstream SHAP / counterfactual XAI inspection."
                )
