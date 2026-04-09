
# Mediflow
**MediFlow** is a production-grade hospital operations and business intelligence platform built to demonstrate real-world data engineering across PostgreSQL, Python, and BI tooling.  It models a fully operational multi-department hospital system — from patient registration and clinical encounters to prescriptions, lab tests, and billing.
=======
# 🏥 MediFlow — Hospital Operations & Patient Analytics System

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat&logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-14%2B-4169E1?style=flat&logo=postgresql&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.33%2B-FF4B4B?style=flat&logo=streamlit&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?style=flat&logo=fastapi&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green?style=flat)

---

## Overview

**MediFlow** is a production-grade hospital operations and business intelligence platform built to demonstrate real-world data engineering across PostgreSQL, Python, and BI tooling.

It models a fully operational multi-department hospital system — from patient registration and clinical encounters to prescriptions, lab tests, and billing — then surfaces actionable insights through an interactive Streamlit dashboard and a RESTful FastAPI backend.

**Problems it solves:**
- Centralises fragmented hospital data into a normalized relational model
- Provides executives with real-time KPIs: revenue, patient volumes, overdue billing
- Enables clinical managers to track doctor performance, no-show rates, and department workloads
- Identifies financial risk early through overdue billing prioritisation
- Supports pharmacy decisions through prescription frequency and inventory analytics

---

## Dashboard Screenshot

> **Dashboard Screenshot Here**
> *(Run `streamlit run python/dashboard.py` and open `http://localhost:8501`)*

---

## Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| Database | PostgreSQL 14+ | Primary data store — normalized relational schema |
| ORM / Query | SQLAlchemy 2.0 | Connection pooling, session management, typed queries |
| DB Driver | psycopg2-binary | Raw SQL file execution for schema and seed loading |
| Analytics | Pandas 2.0 | DataFrame transformations and analytics pipeline |
| Dashboard | Streamlit 1.33 | Browser-based BI dashboard with caching |
| Charts | Plotly 5.20 | Interactive charts (bar, line, scatter, heatmap, funnel, gauge) |
| REST API | FastAPI 0.110 | Structured JSON endpoints with Pydantic validation |
| API Server | Uvicorn | ASGI server for FastAPI |
| Config | python-dotenv | Environment-based configuration |
| Logging | Python stdlib | Structured logging to stdout and rotating file |

---

## Architecture

```
                         ┌─────────────────────────────────────────┐
                         │           PostgreSQL 14+                │
                         │  10 tables · indexes · stored procs     │
                         └──────────────────┬──────────────────────┘
                                            │ SQLAlchemy 2.0
                                            │ psycopg2 (raw SQL)
                                            ▼
                         ┌─────────────────────────────────────────┐
                         │          python/analytics.py            │
                         │  15 functions · Pandas DataFrames       │
                         └──────────┬──────────────────────────────┘
                                    │
               ┌────────────────────┴───────────────────┐
               ▼                                        ▼
  ┌────────────────────────┐            ┌──────────────────────────┐
  │  python/dashboard.py   │            │     python/api.py        │
  │  Streamlit + Plotly    │            │     FastAPI + Pydantic    │
  │  6 pages · 25+ charts  │            │     8 endpoints          │
  │  localhost:8501        │            │     localhost:8000        │
  └────────────────────────┘            └──────────────────────────┘
```

---

## Database Schema

```
departments ──< doctors ──< appointments >── patients
                                │
                                ├──< medical_records >── lab_tests
                                │         │
                                │         └──< prescriptions >── medications
                                │                                      │
                                │                                 inventory
                                └──< billing
```

### Tables

| Table | Rows (seed) | Description |
|---|---|---|
| `departments` | 6 | Hospital departments (Cardiology, Neurology, etc.) |
| `doctors` | 18 | Physician profiles linked to departments |
| `patients` | 80 | Patient registry with demographics and contact info |
| `appointments` | 150 | Scheduled encounters — status lifecycle tracking |
| `medical_records` | 110 | Clinical notes: diagnosis, treatment plan, follow-up |
| `medications` | 20 | Drug master catalog with pricing and stock |
| `prescriptions` | 130 | Drug orders linking records to medications |
| `billing` | 150 | Financial records with computed totals |
| `lab_tests` | 25 | Laboratory orders and results |
| `inventory` | 20 | Reorder levels and supplier information |

---

## Project Structure

```
mediflow/
├── sql/
│   ├── schema.sql        # DDL: 10 tables, FKs, indexes, comments
│   ├── seed.sql          # 80 patients, 18 doctors, 150 appointments, ...
│   ├── queries.sql       # 12 complex BI queries with explanations
│   └── advanced.sql      # Stored procedure, JSON function, EXPLAIN analysis
│
├── python/
│   ├── db/
│   │   ├── __init__.py   # Package exports
│   │   └── connection.py # SQLAlchemy engine + psycopg2 raw connection
│   ├── data_loader.py    # CLI: execute schema.sql + seed.sql
│   ├── analytics.py      # 15 analytics functions → Pandas DataFrames
│   ├── dashboard.py      # Streamlit + Plotly BI dashboard (6 pages)
│   └── api.py            # FastAPI REST API (8 endpoints)
│
├── config/
│   └── config.py         # Env-based config with validate()
│
├── logs/
│   └── .gitkeep          # Log files written here at runtime
│
├── assets/
│   └── .gitkeep          # Logo and static assets placeholder
│
├── .env.example          # Environment variable template
├── requirements.txt      # Python dependencies
└── README.md             # This file
```

---

## Setup Instructions

### a. Prerequisites

- Python 3.10 or higher
- PostgreSQL 14 or higher (running locally)
- `pip` and `venv`
- Git

### b. Clone and create virtual environment

```bash
git clone https://github.com/yourusername/mediflow.git
cd mediflow

python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### c. Install requirements

```bash
pip install -r requirements.txt
```

### d. Configure environment

```bash
cp .env.example .env
```

Edit `.env` with your PostgreSQL credentials:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=mediflow
DB_USER=postgres
DB_PASSWORD=your_actual_password
LOG_LEVEL=INFO
APP_ENV=development
```

### e. Create PostgreSQL database

```sql
-- In psql or pgAdmin:
CREATE DATABASE mediflow ENCODING = 'UTF8';
```

### f. Load schema and seed data

```bash
python python/data_loader.py
```

To reset and reload from scratch:

```bash
python python/data_loader.py --reset
```

Expected output:
```
2024-01-15 10:00:01  INFO     mediflow.data_loader — ============================================================
2024-01-15 10:00:01  INFO     mediflow.data_loader — MediFlow Data Loader — 2024-01-15 10:00:01
2024-01-15 10:00:01  INFO     mediflow.data_loader — Target:  postgres@localhost:5432/mediflow
2024-01-15 10:00:01  INFO     mediflow.data_loader — ============================================================
2024-01-15 10:00:01  INFO     mediflow.data_loader — Connecting to PostgreSQL ...
2024-01-15 10:00:01  INFO     mediflow.data_loader — ► Starting: Schema creation (schema.sql)
2024-01-15 10:00:02  INFO     mediflow.data_loader — ✔ Completed: Schema creation (schema.sql)  (0.84 s)
2024-01-15 10:00:02  INFO     mediflow.data_loader — ► Starting: Seed data insertion (seed.sql)
2024-01-15 10:00:03  INFO     mediflow.data_loader — ✔ Completed: Seed data insertion (seed.sql)  (1.21 s)
2024-01-15 10:00:03  INFO     mediflow.data_loader — ✔ MediFlow database is ready.
```

### g. Launch the dashboard

```bash
streamlit run python/dashboard.py
```

### h. Launch the REST API

```bash
uvicorn python.api:app --reload --port 8000
```

### i. Open in browser

| Service | URL |
|---|---|
| Dashboard | http://localhost:8501 |
| API | http://localhost:8000 |
| API Docs (Swagger) | http://localhost:8000/docs |
| API Docs (ReDoc) | http://localhost:8000/redoc |

---

## API Documentation

### `GET /health`
Database and application liveness check.

```json
{
  "status": "healthy",
  "environment": "development",
  "database": "connected",
  "timestamp": "2024-01-15T10:05:00Z",
  "version": "1.0.0"
}
```

---

### `GET /revenue/monthly`
Monthly revenue trend for the last 12 months.

```json
[
  {
    "month_label": "Jan 2024",
    "total_bills": 18,
    "total_revenue": 58400.00,
    "avg_bill_amount": 3244.44,
    "consultation_revenue": 32000.00,
    "medication_revenue": 14800.00,
    "lab_revenue": 11600.00
  }
]
```

---

### `GET /doctors/top?limit=5`
Top doctors by completed appointments.

```json
[
  {
    "doctor_id": 7,
    "doctor_name": "Tariq Hussain",
    "specialization": "Orthopedic Surgeon",
    "department": "Orthopedics",
    "completed_appointments": 18,
    "performance_rank": 1
  }
]
```

---

### `GET /departments/revenue`
Revenue comparison per department.

```json
[
  {
    "department": "Oncology",
    "total_appointments": 28,
    "total_bills": 27,
    "total_revenue": 182000.00,
    "avg_bill": 6740.74,
    "consultation_revenue": 98000.00,
    "medication_revenue": 62000.00,
    "lab_revenue": 22000.00,
    "revenue_share_pct": 28.4
  }
]
```

---

### `GET /patients/lifetime-value?limit=10`
Top patients by total billed amount.

```json
[
  {
    "patient_id": 5,
    "patient_name": "Faisal Usman",
    "gender": "male",
    "age": 35,
    "blood_type": "AB+",
    "total_visits": 5,
    "lifetime_value": 28800.00,
    "avg_bill_per_visit": 5760.00,
    "value_rank": 1
  }
]
```

---

### `GET /billing/overdue`
Pending bills older than 30 days.

```json
[
  {
    "patient_id": 45,
    "patient_name": "Khalid Mahmood",
    "phone": "+92-321-0000025",
    "email": "khalid@gmail.com",
    "bill_id": 50,
    "bill_date": "2022-10-15",
    "days_overdue": 457,
    "amount_due": 3000.00,
    "department": "Neurology",
    "doctor_name": "Sana Qureshi",
    "overdue_priority": "Critical"
  }
]
```

---

### `GET /medications/top?limit=10`
Most dispensed medications.

```json
[
  {
    "medication_name": "Aspirin 75mg",
    "category": "Antiplatelet",
    "unit_price": 5.00,
    "prescription_count": 24,
    "total_quantity_dispensed": 6570,
    "estimated_revenue": 32850.00,
    "avg_duration_days": 181.2
  }
]
```

---

### `GET /report/summary`
Consolidated executive summary.

```json
{
  "generated_at": "2024-01-15T10:05:00Z",
  "total_revenue": 642350.00,
  "total_appointments": 150,
  "active_patients": 80,
  "overdue_bills_count": 6,
  "current_month_revenue": 0.00,
  "prev_month_revenue": 41200.00,
  "revenue_growth_pct": null,
  "billing_breakdown": [...],
  "appointment_breakdown": [...],
  "top_diagnoses": [...]
}
```

---

## Business Insights

| Query | Key Insight |
|---|---|
| Top Doctors | Identifies high-performing physicians for recognition; flags low performers for coaching |
| Monthly Revenue | Reveals seasonality — enables proactive staffing and resource planning |
| Patient LTV | Supports VIP program design; high-LTV patients warrant priority scheduling |
| Department Revenue | Guides capital allocation — Oncology and Cardiology consistently top earners |
| Doctor Workload | Detects burnout risk — even modest overload signals need for scheduling intervention |
| Patient Retention | Patients with short revisit gaps indicate chronic care dependency; prioritise follow-up |
| Top Medications | Paracetamol and Aspirin dominate volume; Doxorubicin dominates revenue per unit |
| No-Show Rate | Reduces revenue leakage — SMS reminders can cut no-shows by 20-30% |
| Avg Costs by Dept | Lab costs in Oncology are 3× Pediatrics; drives pricing model review |
| Overdue Bills | Early triage (Critical/High/Medium) improves collection rates |
| Rolling Revenue | Smooths monthly spikes; shows Cardiology on a sustained growth trend |
| Top Diagnoses | Hypertension and diabetes dominate frequency; informs preventive care programs |

---

## Sample Analytics Output

```
>>> from python.analytics import get_top_doctors_by_appointments
>>> df = get_top_doctors_by_appointments(5)
>>> print(df.to_string(index=False))

 doctor_id       doctor_name         specialization   department  completed_appointments
         7    Tariq Hussain   Orthopedic Surgeon    Orthopedics                      18
         1      Ahmed Raza    Int. Cardiologist       Cardiology                      17
        13    Hassan Mirza    Medical Oncologist        Oncology                      16
         4    Sana Qureshi         Neurologist          Neurology                     15
        10  Ayesha Siddiqui  Pediatric Intensivist    Pediatrics                     14
```

---

## Future Improvements

1. **Real-time alerts** — Integrate WebSocket notifications for critical overdue bills and low-stock inventory via Streamlit's `st.experimental_rerun` polling or a dedicated alert service.

2. **Predictive analytics** — Add scikit-learn models to forecast monthly revenue, predict appointment no-shows, and flag patients at risk of churning.

3. **Role-based access** — Implement JWT authentication on the FastAPI layer with doctor/admin/finance roles; restrict dashboard pages by user role using Streamlit session state.

4. **Multi-hospital support** — Extend the schema with a `hospitals` table and tenant-scoped queries to support a SaaS multi-tenant deployment.

5. **Automated reporting** — Schedule monthly PDF reports using `weasyprint` + Jinja2 templates, emailed automatically to department heads via SendGrid.

6. **CI/CD pipeline** — Add GitHub Actions workflow for automated linting (ruff), unit tests (pytest), and Docker image builds on every push.

7. **Audit logging** — Implement PostgreSQL trigger-based audit trails on critical tables (billing, medical_records) for compliance with healthcare data regulations.

---

## Author

**Your Name**
Master's Applicant — Data Engineering & Business Intelligence
📧 your.email@example.com
🔗 [LinkedIn](https://linkedin.com/in/yourprofile) | [GitHub](https://github.com/yourusername)

---

*MediFlow was built as a portfolio project to demonstrate production-grade skills in relational database design, Python data engineering, and business intelligence tooling.*
