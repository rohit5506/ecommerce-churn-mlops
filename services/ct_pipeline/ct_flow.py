import os
from datetime import datetime, timezone

os.environ.setdefault("PREFECT_HOME", "/tmp/.prefect")
os.environ.setdefault("PREFECT_SERVER_EPHEMERAL_STARTUP_TIMEOUT_SECONDS", "60")

import boto3
from botocore.client import Config
import mlflow
from mlflow.tracking import MlflowClient
import mlflow.sklearn
import pandas as pd
from prefect import flow, task
import requests
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sqlalchemy import create_engine, text

POSTGRES_HOST = os.getenv("POSTGRES_HOST", "postgres.app.svc.cluster.local")
POSTGRES_PORT = os.getenv("POSTGRES_PORT", "5432")
POSTGRES_DB = os.getenv("POSTGRES_DB", "ecommerce")
POSTGRES_USER = os.getenv("POSTGRES_USER", "ecommerce")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "ecommerce-dev-password")

MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "http://mlflow.mlops.svc.cluster.local:5000")
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "http://minio.mlops.svc.cluster.local:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "admin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "minioadmin123")
MINIO_BUCKET = os.getenv("MINIO_BUCKET", "dvc-storage")
CHURN_SERVICE_URL = os.getenv("CHURN_SERVICE_URL", "http://churn-service.app.svc.cluster.local:8001")
MODEL_NAME = "customer-churn"
FEATURE_COLS = ["recency_days", "order_count", "total_spent"]


@task(retries=2, retry_delay_seconds=5)
def extract_rfm_features() -> pd.DataFrame:
    db_url = f"postgresql+psycopg2://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"
    engine = create_engine(db_url)
    query = text(
        """
        SELECT
            c.id AS customer_id,
            COALESCE(EXTRACT(EPOCH FROM (NOW() - MAX(o.created_at))) / 86400.0, 30.0) AS recency_days,
            COUNT(o.id)::int AS order_count,
            COALESCE(SUM(o.order_total), 0.0)::float AS total_spent,
            c.is_churn_risk::int AS is_churn_risk
        FROM customers c
        LEFT JOIN orders o ON c.id = o.customer_id
        GROUP BY c.id, c.is_churn_risk
        ORDER BY c.id
        """
    )
    with engine.connect() as conn:
        df = pd.read_sql(query, conn)

    # Ensure both classes exist and enough rows for demo training & drift split
    if len(df) < 12 or df["is_churn_risk"].nunique() < 2:
        synthetic = pd.DataFrame(
            [
                {"customer_id": 1001, "recency_days": 2.0, "order_count": 5, "total_spent": 450.0, "is_churn_risk": 0},
                {"customer_id": 1002, "recency_days": 45.0, "order_count": 1, "total_spent": 35.0, "is_churn_risk": 1},
                {"customer_id": 1003, "recency_days": 5.0, "order_count": 4, "total_spent": 310.0, "is_churn_risk": 0},
                {"customer_id": 1004, "recency_days": 55.0, "order_count": 1, "total_spent": 25.0, "is_churn_risk": 1},
                {"customer_id": 1005, "recency_days": 8.0, "order_count": 3, "total_spent": 220.0, "is_churn_risk": 0},
                {"customer_id": 1006, "recency_days": 38.0, "order_count": 2, "total_spent": 80.0, "is_churn_risk": 1},
            ]
        )
        df = pd.concat([df, synthetic], ignore_index=True)

    return df


@task(retries=2, retry_delay_seconds=5)
def check_drift(df: pd.DataFrame) -> str:
    features_df = df[FEATURE_COLS].copy()
    mid = max(1, len(features_df) // 2)
    reference_df = features_df.iloc[:mid].reset_index(drop=True)
    current_df = features_df.iloc[mid:].reset_index(drop=True)
    if len(current_df) == 0:
        current_df = reference_df.copy()

    report_path = "/tmp/latest_drift_report.html"
    try:
        from evidently.metric_preset import DataDriftPreset
        from evidently.report import Report

        report = Report(metrics=[DataDriftPreset()])
        report.run(reference_data=reference_df, current_data=current_df)
        report.save_html(report_path)
    except ImportError:
        from evidently import Report
        from evidently.presets import DataDriftPreset

        report = Report([DataDriftPreset()])
        snapshot = report.run(current_df, reference_df)
        snapshot.save_html(report_path)

    s3 = boto3.client(
        "s3",
        endpoint_url=MINIO_ENDPOINT,
        aws_access_key_id=MINIO_ACCESS_KEY,
        aws_secret_access_key=MINIO_SECRET_KEY,
        config=Config(signature_version="s3v4"),
        region_name="us-east-1",
    )
    s3_key = "drift-reports/latest_drift_report.html"
    s3.upload_file(report_path, MINIO_BUCKET, s3_key, ExtraArgs={"ContentType": "text/html"})
    return f"s3://{MINIO_BUCKET}/{s3_key}"


@task(retries=2, retry_delay_seconds=5)
def train_challenger(df: pd.DataFrame) -> tuple[str, float]:
    mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
    mlflow.set_experiment(MODEL_NAME)

    X = df[FEATURE_COLS]
    y = df["is_churn_risk"]

    pipeline = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=500, random_state=42)),
        ]
    )
    pipeline.fit(X, y)

    probs = pipeline.predict_proba(X)[:, 1]
    preds = pipeline.predict(X)
    roc_auc = float(roc_auc_score(y, probs))
    f1 = float(f1_score(y, preds, zero_division=0))

    with mlflow.start_run(run_name=f"ct-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"):
        mlflow.log_param("model_type", "LogisticRegression")
        mlflow.log_param("num_samples", len(df))
        mlflow.log_metric("roc_auc", roc_auc)
        mlflow.log_metric("f1", f1)
        model_info = mlflow.sklearn.log_model(
            pipeline,
            artifact_path="model",
            registered_model_name=MODEL_NAME,
        )

    version = str(model_info.registered_model_version)
    return version, f1


@task(retries=2, retry_delay_seconds=5)
def evaluate_and_promote(model_version: str, challenger_f1: float) -> bool:
    mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
    client = MlflowClient()

    promote = True
    try:
        champion = client.get_model_version_by_alias(MODEL_NAME, "champion")
        champion_run = client.get_run(champion.run_id)
        champion_f1 = float(champion_run.data.metrics.get("f1", 0.0))
        promote = challenger_f1 >= champion_f1
    except Exception:
        promote = True

    if promote:
        client.set_registered_model_alias(MODEL_NAME, "champion", model_version)
        resp = requests.post(f"{CHURN_SERVICE_URL.rstrip('/')}/reload", timeout=10)
        resp.raise_for_status()
        return True

    return False


@flow(name="churn-ct-pipeline")
def ct_pipeline():
    df = extract_rfm_features()
    drift_uri = check_drift(df)
    version, f1 = train_challenger(df)
    promoted = evaluate_and_promote(version, f1)
    print(f"CT complete: drift={drift_uri}, version={version}, f1={f1:.4f}, promoted={promoted}")


if __name__ == "__main__":
    ct_pipeline()
