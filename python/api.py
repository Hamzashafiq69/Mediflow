"""
MediFlow — FastAPI REST API
Run with: uvicorn python.api:app --reload --port 8000
Docs at:  http://localhost:8000/docs
"""

import logging
import os
import sys
import time
from typing import List, Optional
from datetime import datetime

from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import config.config as cfg
from python.db.connection import get_db_session, test_connection
from python.analytics import (
    get_monthly_revenue_trend,
    get_top_doctors_by_appointments,
    get_department_revenue,
    get_patient_lifetime_value,
    get_overdue_billing,
    get_most_prescribed_medications,
    get_kpi_summary,
    get_billing_status_breakdown,
    get_appointment_status_breakdown,
    get_top_diagnoses,
)

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=getattr(logging, cfg.LOG_LEVEL, logging.INFO),
    format='%(asctime)s  %(levelname)-8s  %(name)s — %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
)
logger = logging.getLogger('mediflow.api')

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------
app = FastAPI(
    title="MediFlow API",
    description=(
        "Hospital Operations & Patient Analytics REST API. "
        "Provides structured access to clinical and financial analytics."
    ),
    version="1.0.0",
    contact={"name": "MediFlow Engineering", "email": "dev@mediflow.pk"},
    license_info={"name": "MIT"},
    docs_url="/docs",
    redoc_url="/redoc",
)

# ---------------------------------------------------------------------------
# CORS Middleware
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # Restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Request Logging Middleware
# ---------------------------------------------------------------------------
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000
    logger.info(
        "%s %s — %d  (%.1f ms)",
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
    )
    response.headers["X-Response-Time-Ms"] = f"{elapsed_ms:.1f}"
    return response


# ---------------------------------------------------------------------------
# Startup event
# ---------------------------------------------------------------------------
@app.on_event("startup")
async def on_startup():
    logger.info("MediFlow API starting up — ENV=%s", cfg.APP_ENV)
    try:
        cfg.validate()
    except EnvironmentError as exc:
        logger.critical("Configuration invalid: %s", exc)
        raise

    ok = test_connection()
    if not ok:
        logger.critical("Cannot reach PostgreSQL — aborting startup.")
        raise RuntimeError("Database connection failed on startup.")
    logger.info("MediFlow API ready.")


# ---------------------------------------------------------------------------
# Pydantic Response Models
# ---------------------------------------------------------------------------

class HealthResponse(BaseModel):
    status: str
    environment: str
    database: str
    timestamp: str
    version: str = "1.0.0"


class MonthlyRevenueItem(BaseModel):
    month_label: str
    total_bills: int
    total_revenue: float
    avg_bill_amount: float
    consultation_revenue: float
    medication_revenue: float
    lab_revenue: float


class TopDoctorItem(BaseModel):
    doctor_id: int
    doctor_name: str
    specialization: Optional[str]
    department: str
    completed_appointments: int
    performance_rank: int


class DepartmentRevenueItem(BaseModel):
    department: str
    total_appointments: int
    total_bills: int
    total_revenue: float
    avg_bill: float
    consultation_revenue: float
    medication_revenue: float
    lab_revenue: float
    revenue_share_pct: float


class PatientLTVItem(BaseModel):
    patient_id: int
    patient_name: str
    gender: Optional[str]
    age: Optional[int]
    blood_type: Optional[str]
    total_visits: int
    lifetime_value: float
    avg_bill_per_visit: float
    value_rank: int


class OverdueBillItem(BaseModel):
    patient_id: int
    patient_name: str
    phone: Optional[str]
    email: Optional[str]
    bill_id: int
    bill_date: str
    days_overdue: int
    amount_due: float
    department: str
    doctor_name: str
    overdue_priority: str


class MedicationItem(BaseModel):
    medication_name: str
    category: str
    unit_price: float
    prescription_count: int
    total_quantity_dispensed: int
    estimated_revenue: float
    avg_duration_days: float


class DiagnosisItem(BaseModel):
    diagnosis: str
    frequency: int
    avg_treatment_cost: float
    total_cost_burden: float
    unique_patients: int
    frequency_rank: int


class BillingStatusItem(BaseModel):
    payment_status: str
    bill_count: int
    total_amount: float
    share_pct: float


class AppointmentStatusItem(BaseModel):
    status: str
    count: int
    share_pct: float


class SummaryReportResponse(BaseModel):
    generated_at: str
    total_revenue: float
    total_appointments: int
    active_patients: int
    overdue_bills_count: int
    current_month_revenue: float
    prev_month_revenue: float
    revenue_growth_pct: Optional[float]
    billing_breakdown: List[BillingStatusItem]
    appointment_breakdown: List[AppointmentStatusItem]
    top_diagnoses: List[DiagnosisItem]


# ---------------------------------------------------------------------------
# Helper: DataFrame → list of dicts with safe type conversion
# ---------------------------------------------------------------------------
def df_to_records(df, model_cls) -> list:
    if df is None or df.empty:
        return []
    records = []
    for row in df.to_dict(orient='records'):
        # Convert numpy/pandas types to native Python
        clean = {}
        for k, v in row.items():
            if hasattr(v, 'item'):        # numpy scalar
                clean[k] = v.item()
            elif v is None or (isinstance(v, float) and v != v):  # NaN
                clean[k] = None
            else:
                clean[k] = v
        try:
            records.append(model_cls(**clean))
        except Exception as exc:
            logger.warning("Skipping row due to validation error: %s | row=%s", exc, clean)
    return records


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/health", response_model=HealthResponse, tags=["System"])
def health_check():
    """
    Liveness and database connectivity check.
    Returns 200 if the API and database are reachable.
    """
    db_status = "connected" if test_connection() else "unreachable"
    if db_status == "unreachable":
        raise HTTPException(
            status_code=503,
            detail="Database is currently unreachable. Check PostgreSQL service.",
        )
    return HealthResponse(
        status="healthy",
        environment=cfg.APP_ENV,
        database=db_status,
        timestamp=datetime.utcnow().isoformat() + "Z",
    )


@app.get(
    "/revenue/monthly",
    response_model=List[MonthlyRevenueItem],
    tags=["Finance"],
    summary="Monthly revenue trend for the last 12 months",
)
def revenue_monthly():
    """
    Returns month-by-month revenue broken down by consultation,
    medication, and lab components for the past 12 months.
    """
    df = get_monthly_revenue_trend()
    if df.empty:
        raise HTTPException(status_code=404, detail="No revenue data found.")
    return df_to_records(df, MonthlyRevenueItem)


@app.get(
    "/doctors/top",
    response_model=List[TopDoctorItem],
    tags=["Doctors"],
    summary="Top doctors ranked by completed appointments",
)
def doctors_top(limit: int = 10):
    """
    Returns doctors ordered by number of completed appointments.
    Optionally pass ?limit=N to control how many results are returned.
    """
    if limit < 1 or limit > 50:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 50.")
    df = get_top_doctors_by_appointments(limit=limit)
    if df.empty:
        raise HTTPException(status_code=404, detail="No doctor data found.")
    return df_to_records(df, TopDoctorItem)


@app.get(
    "/departments/revenue",
    response_model=List[DepartmentRevenueItem],
    tags=["Departments"],
    summary="Revenue breakdown per department",
)
def departments_revenue():
    """
    Returns total and average revenue figures per hospital department,
    including revenue share percentage.
    """
    df = get_department_revenue()
    if df.empty:
        raise HTTPException(status_code=404, detail="No department revenue data found.")
    return df_to_records(df, DepartmentRevenueItem)


@app.get(
    "/patients/lifetime-value",
    response_model=List[PatientLTVItem],
    tags=["Patients"],
    summary="Patient lifetime value — top patients by total billed",
)
def patients_lifetime_value(limit: int = 20):
    """
    Returns patients ranked by total amount billed across all visits.
    Useful for identifying high-value patients for retention programs.
    """
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 100.")
    df = get_patient_lifetime_value(limit=limit)
    if df.empty:
        raise HTTPException(status_code=404, detail="No patient billing data found.")
    records = []
    for row in df.to_dict(orient='records'):
        row['age'] = int(row['age']) if row.get('age') is not None else None
        records.append(PatientLTVItem(**{
            k: (v.item() if hasattr(v, 'item') else v)
            for k, v in row.items()
        }))
    return records


@app.get(
    "/billing/overdue",
    response_model=List[OverdueBillItem],
    tags=["Finance"],
    summary="Pending bills older than 30 days",
)
def billing_overdue():
    """
    Returns all pending billing records older than 30 days with
    patient contact information and priority classification.
    """
    df = get_overdue_billing()
    if df.empty:
        return []     # Empty is valid — no overdue bills is good news
    records = []
    for row in df.to_dict(orient='records'):
        clean = {}
        for k, v in row.items():
            if hasattr(v, 'item'):
                clean[k] = v.item()
            elif hasattr(v, 'isoformat'):   # date / datetime
                clean[k] = str(v)
            elif v is None or (isinstance(v, float) and v != v):
                clean[k] = None
            else:
                clean[k] = v
        clean['days_overdue'] = int(clean.get('days_overdue') or 0)
        records.append(OverdueBillItem(**clean))
    return records


@app.get(
    "/medications/top",
    response_model=List[MedicationItem],
    tags=["Medications"],
    summary="Top prescribed medications by dispensed quantity",
)
def medications_top(limit: int = 10):
    """
    Returns the most frequently prescribed medications with quantity
    dispensed and estimated revenue contribution.
    """
    if limit < 1 or limit > 50:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 50.")
    df = get_most_prescribed_medications(limit=limit)
    if df.empty:
        raise HTTPException(status_code=404, detail="No medication data found.")
    return df_to_records(df, MedicationItem)


@app.get(
    "/report/summary",
    response_model=SummaryReportResponse,
    tags=["Reports"],
    summary="Consolidated hospital summary report",
)
def report_summary():
    """
    Returns a consolidated snapshot of hospital KPIs including revenue,
    appointment volumes, billing status breakdown, and top diagnoses.
    Suitable for executive dashboards and automated reporting.
    """
    kpis = get_kpi_summary()
    df_billing = get_billing_status_breakdown()
    df_appts = get_appointment_status_breakdown()
    df_diag = get_top_diagnoses(limit=10)

    prev = kpis.get('prev_month_revenue', 0)
    curr = kpis.get('current_month_revenue', 0)
    growth = round(((curr - prev) / prev) * 100, 2) if prev > 0 else None

    billing_items = df_to_records(df_billing, BillingStatusItem)
    appt_items = df_to_records(df_appts, AppointmentStatusItem)
    diag_items = df_to_records(df_diag, DiagnosisItem)

    return SummaryReportResponse(
        generated_at=datetime.utcnow().isoformat() + "Z",
        total_revenue=round(kpis.get('total_revenue', 0), 2),
        total_appointments=kpis.get('total_appointments', 0),
        active_patients=kpis.get('active_patients', 0),
        overdue_bills_count=kpis.get('overdue_bills_count', 0),
        current_month_revenue=round(kpis.get('current_month_revenue', 0), 2),
        prev_month_revenue=round(kpis.get('prev_month_revenue', 0), 2),
        revenue_growth_pct=growth,
        billing_breakdown=billing_items,
        appointment_breakdown=appt_items,
        top_diagnoses=diag_items,
    )


# ---------------------------------------------------------------------------
# Global exception handler
# ---------------------------------------------------------------------------
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "An internal server error occurred.",
            "path": str(request.url.path),
            "timestamp": datetime.utcnow().isoformat() + "Z",
        },
    )
