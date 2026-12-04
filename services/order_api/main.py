from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
import os
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, status
from prometheus_fastapi_instrumentator import Instrumentator
from pydantic import BaseModel, Field
import requests
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, create_engine, func, text
from sqlalchemy.orm import Session, declarative_base, relationship, sessionmaker


def get_database_url() -> str:
    if url := os.getenv("DATABASE_URL"):
        return url
    user = os.getenv("POSTGRES_USER", "ecommerce")
    password = os.getenv("POSTGRES_PASSWORD", "ecommerce123")
    host = os.getenv("POSTGRES_HOST", "postgres")
    port = os.getenv("POSTGRES_PORT", "5432")
    db = os.getenv("POSTGRES_DB", "ecommerce")
    return f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{db}"


engine = create_engine(get_database_url(), pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(255), unique=True, nullable=False, index=True)
    is_churn_risk = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    orders = relationship("Order", back_populates="customer", cascade="all, delete-orphan")


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False, index=True)
    order_total = Column(Float, nullable=False)
    status = Column(String(40), nullable=False, default="pending")
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    customer = relationship("Customer", back_populates="orders")


class OrderCreate(BaseModel):
    customer_name: str = Field(..., min_length=1, max_length=120)
    customer_email: str = Field(..., min_length=3, max_length=255)
    order_total: float = Field(..., gt=0)
    status: str = Field(default="pending", max_length=40)
    is_churn_risk: Optional[bool] = None


class OrderResponse(BaseModel):
    id: int
    customer_id: int
    customer_name: str
    customer_email: str
    order_total: float
    status: str
    is_churn_risk: bool
    created_at: datetime


class CustomerSummaryResponse(BaseModel):
    customer_id: int
    name: str
    email: str
    is_churn_risk: bool
    order_count: int
    total_spend: float
    last_order_at: Optional[datetime]


def seed_initial_data(db: Session) -> None:
    if db.query(Order).count() > 0:
        return

    now = datetime.now(timezone.utc)
    sample_customers = [
        ("Alice Johnson", "alice@example.com", False),
        ("Bob Smith", "bob@example.com", True),
        ("Carol Williams", "carol@example.com", False),
        ("David Brown", "david@example.com", True),
        ("Eva Martinez", "eva@example.com", False),
        ("Frank Lee", "frank@example.com", False),
        ("Grace Kim", "grace@example.com", True),
        ("Henry Patel", "henry@example.com", False),
    ]

    customers = []
    for idx, (name, email, risk) in enumerate(sample_customers):
        customer = Customer(
            name=name,
            email=email,
            is_churn_risk=risk,
            created_at=now - timedelta(days=60 - idx * 5),
        )
        db.add(customer)
        customers.append(customer)
    db.flush()

    statuses = ["completed", "shipped", "pending", "completed", "cancelled"]
    totals = [49.99, 129.50, 84.00, 210.25, 35.75, 159.00, 72.40, 315.80, 19.99, 95.00]

    for i in range(20):
        cust = customers[i % len(customers)]
        order = Order(
            customer_id=cust.id,
            order_total=totals[i % len(totals)],
            status=statuses[i % len(statuses)],
            created_at=now - timedelta(days=20 - i, hours=i % 12),
        )
        db.add(order)

    db.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="E-Commerce Order API",
    version="1.0.0",
    lifespan=lifespan,
    telemetry={"tracing": False, "metrics": False, "logs": False},
)
Instrumentator().instrument(app).expose(app)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=f"DB error: {exc}") from exc
    return {"status": "ok"}


@app.get("/orders", response_model=list[OrderResponse])
def list_orders(db: Session = Depends(get_db)):
    rows = (
        db.query(Order, Customer)
        .join(Customer, Order.customer_id == Customer.id)
        .order_by(Order.created_at.desc(), Order.id.desc())
        .all()
    )
    return [
        OrderResponse(
            id=order.id,
            customer_id=customer.id,
            customer_name=customer.name,
            customer_email=customer.email,
            order_total=order.order_total,
            status=order.status,
            is_churn_risk=customer.is_churn_risk,
            created_at=order.created_at,
        )
        for order, customer in rows
    ]


@app.post("/orders", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def create_order(payload: OrderCreate, db: Session = Depends(get_db)):
    customer = db.query(Customer).filter(Customer.email == payload.customer_email).first()
    if customer is None:
        customer = Customer(
            name=payload.customer_name,
            email=payload.customer_email,
            is_churn_risk=bool(payload.is_churn_risk) if payload.is_churn_risk is not None else False,
        )
        db.add(customer)
        db.flush()
    elif payload.is_churn_risk is not None:
        customer.is_churn_risk = payload.is_churn_risk

    order = Order(
        customer_id=customer.id,
        order_total=payload.order_total,
        status=payload.status,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    db.refresh(customer)

    return OrderResponse(
        id=order.id,
        customer_id=customer.id,
        customer_name=customer.name,
        customer_email=customer.email,
        order_total=order.order_total,
        status=order.status,
        is_churn_risk=customer.is_churn_risk,
        created_at=order.created_at,
    )


@app.get("/customers/summary", response_model=list[CustomerSummaryResponse])
def customers_summary(db: Session = Depends(get_db)):
    rows = (
        db.query(
            Customer.id,
            Customer.name,
            Customer.email,
            Customer.is_churn_risk,
            func.count(Order.id).label("order_count"),
            func.coalesce(func.sum(Order.order_total), 0.0).label("total_spend"),
            func.max(Order.created_at).label("last_order_at"),
        )
        .outerjoin(Order, Customer.id == Order.customer_id)
        .group_by(Customer.id, Customer.name, Customer.email, Customer.is_churn_risk)
        .order_by(func.coalesce(func.sum(Order.order_total), 0.0).desc())
        .all()
    )
    return [
        CustomerSummaryResponse(
            customer_id=row.id,
            name=row.name,
            email=row.email,
            is_churn_risk=row.is_churn_risk,
            order_count=row.order_count,
            total_spend=round(float(row.total_spend), 2),
            last_order_at=row.last_order_at,
        )
        for row in rows
    ]


CHURN_SERVICE_URL = os.getenv("CHURN_SERVICE_URL", "http://churn-service:8001").rstrip("/")


@app.post("/customers/{customer_id}/score")
def score_customer_churn(customer_id: int, db: Session = Depends(get_db)):
    row = (
        db.query(
            Customer.id,
            Customer.name,
            func.count(Order.id).label("order_count"),
            func.coalesce(func.sum(Order.order_total), 0.0).label("total_spend"),
            func.max(Order.created_at).label("last_order_at"),
        )
        .outerjoin(Order, Customer.id == Order.customer_id)
        .filter(Customer.id == customer_id)
        .group_by(Customer.id, Customer.name)
        .first()
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")

    if row.last_order_at is not None:
        last_dt = row.last_order_at
        if last_dt.tzinfo is None:
            last_dt = last_dt.replace(tzinfo=timezone.utc)
        recency_days = max(0.0, (datetime.now(timezone.utc) - last_dt).total_seconds() / 86400.0)
    else:
        recency_days = 30.0

    payload = {
        "recency_days": round(recency_days, 2),
        "order_count": int(row.order_count),
        "total_spent": round(float(row.total_spend), 2),
    }
    try:
        resp = requests.post(f"{CHURN_SERVICE_URL}/predict", json=payload, timeout=5)
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Churn service unavailable: {exc}",
        ) from exc

    return {"customer_id": row.id, "customer_name": row.name, **payload, **resp.json()}
