"""
Lightweight ASGI API server exposing the calibrated XGBoost/CatBoost pipelines,
Conformal 95% AD Guardrail, and vectorized NSGA-II + TOPSIS inverse optimizer.

Run:
    ./.venv/bin/uvicorn src.api_server:app --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

import os
import sys
import time
import joblib
import anyio
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from src.inverse_optimizer import (
    DEFAULT_COF_MODEL_PATH,
    DEFAULT_GUARD_PATH,
    DEFAULT_WEAR_MODEL_PATH,
    VALID_COUNTERFACES,
    VALID_ENVIRONMENTS,
    VALID_FABRICATIONS,
    VALID_TEST_TYPES,
    _normalize_duty,
    run_inverse_optimization,
)

# Pre-load serialized models and conformal/AD guard once at module import
COF_MODEL = joblib.load(DEFAULT_COF_MODEL_PATH)
WEAR_MODEL = joblib.load(DEFAULT_WEAR_MODEL_PATH)
CONFORMAL_GUARD = joblib.load(DEFAULT_GUARD_PATH)


def _guard_summary() -> dict:
    return {
        "k": int(CONFORMAL_GUARD.k),
        "alpha": float(CONFORMAL_GUARD.alpha),
        "n_train_ad": int(CONFORMAL_GUARD.n_train_ad_),
        "p95": round(float(CONFORMAL_GUARD.p95), 4),
        "p99": round(float(CONFORMAL_GUARD.p99), 4),
        "q_cof": round(float(CONFORMAL_GUARD.q_cof), 4),
        "q_wear": round(float(CONFORMAL_GUARD.q_wear), 4),
        "coverage_cof": round(float(CONFORMAL_GUARD.coverage_cof_), 4),
        "coverage_wear": round(float(CONFORMAL_GUARD.coverage_wear_), 4),
    }


async def health(request: Request) -> JSONResponse:
    return JSONResponse(
        {
            "status": "ok",
            "guard": _guard_summary(),
            "options": {
                "counterface": VALID_COUNTERFACES,
                "test_type": VALID_TEST_TYPES,
                "environment": VALID_ENVIRONMENTS,
                "fabrication": VALID_FABRICATIONS,
            },
        }
    )


def _run_optimize_sync(payload: dict) -> dict:
    duty_in = payload.get("duty") or {}
    norm_duty = _normalize_duty(duty_in)

    max_filler = float(payload.get("max_filler", 40.0))
    thermal_margin = float(payload.get("thermal_margin", 15.0))
    enforce_f8 = bool(payload.get("enforce_f8", True))
    w_cof = float(payload.get("w_cof", 0.5))
    w_wear = float(payload.get("w_wear", 0.5))
    pop_size = int(payload.get("pop_size", 80))
    n_gen = int(payload.get("n_gen", 60))

    t0 = time.perf_counter()
    df_pareto = run_inverse_optimization(
        duty=norm_duty,
        max_filler=max_filler,
        thermal_margin=thermal_margin,
        enforce_f8=enforce_f8,
        w_cof=w_cof,
        w_wear=w_wear,
        pop_size=pop_size,
        n_gen=n_gen,
        cof_model=COF_MODEL,
        wear_model=WEAR_MODEL,
        guard=CONFORMAL_GUARD,
    )
    elapsed = round(time.perf_counter() - t0, 3)

    records = df_pareto.to_dict(orient="records")
    all_met = bool(df_pareto["all_constraints_met"].all()) if len(df_pareto) > 0 else False

    return {
        "status": "ok",
        "runtime_sec": elapsed,
        "all_constraints_met": all_met,
        "duty": norm_duty,
        "guard": _guard_summary(),
        "pareto": records,
    }


async def optimize(request: Request) -> JSONResponse:
    try:
        payload = await request.json()
    except Exception:
        payload = {}

    try:
        result = await anyio.to_thread.run_sync(_run_optimize_sync, payload)
        return JSONResponse(result)
    except Exception as exc:
        return JSONResponse(
            {"status": "error", "error": str(exc)},
            status_code=400,
        )


routes = [
    Route("/api/health", health, methods=["GET"]),
    Route("/api/optimize", optimize, methods=["POST"]),
]

middleware = [
    Middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
]

app = Starlette(debug=False, routes=routes, middleware=middleware)
