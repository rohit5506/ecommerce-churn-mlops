from contextlib import asynccontextmanager
import os
import threading
from typing import Optional

from fastapi import FastAPI
import mlflow
import mlflow.sklearn
import pandas as pd
from prometheus_client import Counter, Histogram
from prometheus_fastapi_instrumentator import Instrumentator
from pydantic import BaseModel, Field

MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "http://mlflow.mlops.svc.cluster.local:5000")
MODEL_URI = os.getenv("CHURN_MODEL_URI", "models:/customer-churn@champion")

churn_predictions_total = Counter(
    "churn_predictions_total",
    "Total number of churn predictions served",
    ["is_churn_risk"],
)
churn_probability_hist = Histogram(
    "churn_probability",
    "Distribution of predicted churn probabilities",
    buckets=(0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0),
)

_model_lock = threading.Lock()
_model: Optional[object] = None


def load_champion_model() -> bool:
    global _model
    mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
    try:
        loaded = mlflow.sklearn.load_model(MODEL_URI)
        with _model_lock:
            _model = loaded
        return True
    except Exception:
        with _model_lock:
            _model = None
        return False


class ChurnFeatures(BaseModel):
    recency_days: float = Field(..., ge=0)
    order_count: int = Field(..., ge=0)
    total_spent: float = Field(..., ge=0)


class ChurnPrediction(BaseModel):
    churn_probability: float
    is_churn_risk: bool
    model_loaded: bool


@asynccontextmanager
async def lifespan(_: FastAPI):
    load_champion_model()
    yield


app = FastAPI(
    title="Customer Churn Inference Service",
    version="1.0.0",
    lifespan=lifespan,
    telemetry={"tracing": False, "metrics": False, "logs": False},
)
Instrumentator().instrument(app).expose(app)


@app.get("/health")
def health():
    with _model_lock:
        loaded = _model is not None
    return {"status": "ok", "model_loaded": loaded, "model_uri": MODEL_URI}


@app.post("/reload")
def reload_model():
    loaded = load_champion_model()
    return {
        "status": "reloaded" if loaded else "fallback",
        "model_loaded": loaded,
        "model_uri": MODEL_URI,
    }


@app.post("/predict", response_model=ChurnPrediction)
def predict(features: ChurnFeatures):
    with _model_lock:
        model = _model

    if model is not None:
        df = pd.DataFrame(
            [
                {
                    "recency_days": features.recency_days,
                    "order_count": features.order_count,
                    "total_spent": features.total_spent,
                }
            ]
        )
        prob = float(model.predict_proba(df)[0][1])
        loaded = True
    else:
        # Safe heuristic fallback before the first @champion model is registered
        raw = 0.2 + (features.recency_days / 60.0) * 0.5 - min(features.order_count, 5) * 0.08
        prob = max(0.05, min(0.95, raw))
        loaded = False

    is_risk = prob >= 0.5
    churn_predictions_total.labels(is_churn_risk=str(is_risk).lower()).inc()
    churn_probability_hist.observe(prob)

    return ChurnPrediction(
        churn_probability=round(prob, 4),
        is_churn_risk=is_risk,
        model_loaded=loaded,
    )
