"""
MediFlow — Analytics Module
All analytical queries return clean Pandas DataFrames.
Each function logs execution time and row count.
"""

import logging
import sys
import os
import time
from datetime import datetime

import pandas as pd
from sqlalchemy import text

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from python.db.connection import get_engine

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Internal helper
# ---------------------------------------------------------------------------

def _run_query(label: str, sql: str, params: dict = None) -> pd.DataFrame:
    """
    Execute a SQL query and return results as a DataFrame.
    Logs start time, row count, and elapsed time.
    Returns an empty DataFrame on any error.
    """
    logger.info("► %s — starting query ...", label)
    t0 = time.perf_counter()
    try:
        engine = get_engine()
        with engine.connect() as conn:
            df = pd.read_sql_query(text(sql), conn, params=params)
        elapsed = time.perf_counter() - t0
        logger.info("✔ %s — %d rows returned in %.3f s", label, len(df), elapsed)
        return df
    except Exception as exc:
        elapsed = time.perf_counter() - t0
        logger.error("✘ %s — failed after %.3f s: %s", label, elapsed, exc)
        return pd.DataFrame()


# ---------------------------------------------------------------------------
# 1. Monthly revenue trend (last 12 months)
# ---------------------------------------------------------------------------

def get_monthly_revenue_trend() -> pd.DataFrame:
    """
    Returns month-by-month revenue for the last 12 full months.
    Columns: billing_month, month_label, total_bills, total_revenue,
             avg_bill_amount, consultation_revenue, medication_revenue, lab_revenue
    """
    sql = """
        SELECT
            DATE_TRUNC('month', b.billed_at)                        AS billing_month,
            TO_CHAR(DATE_TRUNC('month', b.billed_at), 'Mon YYYY')   AS month_label,
            COUNT(b.bill_id)                                         AS total_bills,
            ROUND(SUM(b.total_amount)::NUMERIC, 2)                  AS total_revenue,
            ROUND(AVG(b.total_amount)::NUMERIC, 2)                  AS avg_bill_amount,
            ROUND(SUM(b.consultation_fee)::NUMERIC, 2)              AS consultation_revenue,
            ROUND(SUM(b.medication_cost)::NUMERIC, 2)               AS medication_revenue,
            ROUND(SUM(b.lab_cost)::NUMERIC, 2)                      AS lab_revenue
        FROM billing b
        WHERE b.billed_at >= DATE_TRUNC('month', NOW()) - INTERVAL '11 months'
          AND b.payment_status != 'waived'
        GROUP BY DATE_TRUNC('month', b.billed_at)
        ORDER BY billing_month ASC
    """
    df = _run_query('MonthlyRevenueTrend', sql)
    if not df.empty:
        df['billing_month'] = pd.to_datetime(df['billing_month'])
        for col in ['total_revenue', 'avg_bill_amount',
                    'consultation_revenue', 'medication_revenue', 'lab_revenue']:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    return df


# ---------------------------------------------------------------------------
# 2. Top doctors by completed appointments
# ---------------------------------------------------------------------------

def get_top_doctors_by_appointments(limit: int = 10) -> pd.DataFrame:
    """
    Returns doctors ranked by completed appointment count.
    Columns: doctor_id, doctor_name, specialization, department,
             completed_appointments, performance_rank
    """
    sql = """
        SELECT
            d.doctor_id,
            d.first_name || ' ' || d.last_name                      AS doctor_name,
            d.specialization,
            dep.name                                                  AS department,
            d.salary,
            COUNT(a.appointment_id)                                   AS completed_appointments,
            RANK() OVER (ORDER BY COUNT(a.appointment_id) DESC)       AS performance_rank
        FROM doctors d
        JOIN appointments a   ON a.doctor_id      = d.doctor_id
        JOIN departments dep  ON dep.department_id = d.department_id
        WHERE a.status = 'completed'
        GROUP BY d.doctor_id, d.first_name, d.last_name,
                 d.specialization, dep.name, d.salary
        ORDER BY completed_appointments DESC
        LIMIT :limit
    """
    return _run_query('TopDoctors', sql, {'limit': limit})


# ---------------------------------------------------------------------------
# 3. Department revenue comparison
# ---------------------------------------------------------------------------

def get_department_revenue() -> pd.DataFrame:
    """
    Returns revenue breakdown per department.
    Columns: department, total_appointments, total_bills, total_revenue,
             avg_bill, consultation_revenue, medication_revenue,
             lab_revenue, revenue_share_pct
    """
    sql = """
        SELECT
            dep.name                                                  AS department,
            COUNT(DISTINCT a.appointment_id)                          AS total_appointments,
            COUNT(DISTINCT b.bill_id)                                 AS total_bills,
            ROUND(SUM(b.total_amount)::NUMERIC, 2)                   AS total_revenue,
            ROUND(AVG(b.total_amount)::NUMERIC, 2)                   AS avg_bill,
            ROUND(SUM(b.consultation_fee)::NUMERIC, 2)               AS consultation_revenue,
            ROUND(SUM(b.medication_cost)::NUMERIC, 2)                AS medication_revenue,
            ROUND(SUM(b.lab_cost)::NUMERIC, 2)                       AS lab_revenue,
            ROUND(
                (100.0 * SUM(b.total_amount)
                / SUM(SUM(b.total_amount)) OVER ())::NUMERIC, 2
            )                                                         AS revenue_share_pct
        FROM departments dep
        JOIN appointments a  ON a.department_id  = dep.department_id
        JOIN billing b       ON b.appointment_id = a.appointment_id
        WHERE b.payment_status != 'waived'
        GROUP BY dep.department_id, dep.name
        ORDER BY total_revenue DESC
    """
    df = _run_query('DepartmentRevenue', sql)
    if not df.empty:
        for col in ['total_revenue', 'avg_bill', 'consultation_revenue',
                    'medication_revenue', 'lab_revenue', 'revenue_share_pct']:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    return df


# ---------------------------------------------------------------------------
# 4. Patient lifetime value
# ---------------------------------------------------------------------------

def get_patient_lifetime_value(limit: int = 20) -> pd.DataFrame:
    """
    Returns top patients by total billed amount (lifetime value).
    Columns: patient_id, patient_name, gender, age, blood_type,
             total_visits, lifetime_value, avg_bill_per_visit, value_rank
    """
    sql = """
        SELECT
            p.patient_id,
            p.first_name || ' ' || p.last_name                      AS patient_name,
            p.gender,
            DATE_PART('year', AGE(p.date_of_birth))::INT            AS age,
            p.blood_type,
            COUNT(b.bill_id)                                         AS total_visits,
            ROUND(SUM(b.total_amount)::NUMERIC, 2)                  AS lifetime_value,
            ROUND(AVG(b.total_amount)::NUMERIC, 2)                  AS avg_bill_per_visit,
            RANK() OVER (ORDER BY SUM(b.total_amount) DESC)          AS value_rank
        FROM patients p
        JOIN billing b ON b.patient_id = p.patient_id
        WHERE b.payment_status != 'waived'
        GROUP BY p.patient_id, p.first_name, p.last_name,
                 p.gender, p.date_of_birth, p.blood_type
        ORDER BY lifetime_value DESC
        LIMIT :limit
    """
    df = _run_query('PatientLifetimeValue', sql, {'limit': limit})
    if not df.empty:
        df['age'] = pd.to_numeric(df['age'], errors='coerce').astype('Int64')
        for col in ['lifetime_value', 'avg_bill_per_visit']:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    return df


# ---------------------------------------------------------------------------
# 5. Most prescribed medications
# ---------------------------------------------------------------------------

def get_most_prescribed_medications(limit: int = 10) -> pd.DataFrame:
    """
    Returns top medications by total dispensed quantity.
    Columns: medication_name, category, unit_price, prescription_count,
             total_quantity_dispensed, estimated_revenue, avg_duration_days
    """
    sql = """
        SELECT
            m.name                                                    AS medication_name,
            m.category,
            m.unit_price,
            m.stock_quantity,
            COUNT(pr.prescription_id)                                 AS prescription_count,
            SUM(pr.quantity_prescribed)                               AS total_quantity_dispensed,
            ROUND(SUM(pr.quantity_prescribed * m.unit_price)::NUMERIC, 2)
                                                                      AS estimated_revenue,
            ROUND(AVG(pr.duration_days)::NUMERIC, 1)                 AS avg_duration_days
        FROM medications m
        JOIN prescriptions pr ON pr.medication_id = m.medication_id
        GROUP BY m.medication_id, m.name, m.category, m.unit_price, m.stock_quantity
        ORDER BY total_quantity_dispensed DESC
        LIMIT :limit
    """
    df = _run_query('MostPrescribedMedications', sql, {'limit': limit})
    if not df.empty:
        df['estimated_revenue'] = pd.to_numeric(df['estimated_revenue'], errors='coerce')
        df['avg_duration_days'] = pd.to_numeric(df['avg_duration_days'], errors='coerce')
    return df


# ---------------------------------------------------------------------------
# 6. Overdue billing (pending bills older than 30 days)
# ---------------------------------------------------------------------------

def get_overdue_billing() -> pd.DataFrame:
    """
    Returns all pending bills older than 30 days with patient contact info.
    Columns: patient_id, patient_name, phone, bill_date, days_overdue,
             amount_due, department, doctor_name, overdue_priority
    """
    sql = """
        SELECT
            p.patient_id,
            p.first_name || ' ' || p.last_name                      AS patient_name,
            p.phone,
            p.email,
            b.bill_id,
            b.billed_at::DATE                                        AS bill_date,
            (CURRENT_DATE - b.billed_at::DATE)                      AS days_overdue,
            ROUND(b.total_amount::NUMERIC, 2)                       AS amount_due,
            dep.name                                                  AS department,
            doc.first_name || ' ' || doc.last_name                  AS doctor_name,
            CASE
                WHEN (CURRENT_DATE - b.billed_at::DATE) > 90 THEN 'Critical'
                WHEN (CURRENT_DATE - b.billed_at::DATE) > 60 THEN 'High'
                ELSE 'Medium'
            END                                                       AS overdue_priority
        FROM billing b
        JOIN patients    p   ON p.patient_id      = b.patient_id
        JOIN appointments a  ON a.appointment_id  = b.appointment_id
        JOIN doctors     doc ON doc.doctor_id     = a.doctor_id
        JOIN departments dep ON dep.department_id = a.department_id
        WHERE b.payment_status = 'pending'
          AND b.billed_at < NOW() - INTERVAL '30 days'
        ORDER BY days_overdue DESC
    """
    df = _run_query('OverdueBilling', sql)
    if not df.empty:
        df['bill_date'] = pd.to_datetime(df['bill_date'])
        df['days_overdue'] = pd.to_numeric(df['days_overdue'], errors='coerce').astype('Int64')
        df['amount_due'] = pd.to_numeric(df['amount_due'], errors='coerce')
    return df


# ---------------------------------------------------------------------------
# 7. Doctor no-show rate
# ---------------------------------------------------------------------------

def get_doctor_noshow_rate() -> pd.DataFrame:
    """
    Returns no-show and cancellation rates per doctor.
    Columns: doctor_id, doctor_name, department, total_appointments,
             completed, no_shows, cancellations, no_show_rate_pct,
             cancellation_rate_pct, combined_loss_rate_pct
    """
    sql = """
        SELECT
            d.doctor_id,
            d.first_name || ' ' || d.last_name                       AS doctor_name,
            dep.name                                                   AS department,
            d.salary,
            COUNT(a.appointment_id)                                    AS total_appointments,
            COUNT(a.appointment_id) FILTER (WHERE a.status = 'completed')   AS completed,
            COUNT(a.appointment_id) FILTER (WHERE a.status = 'no_show')     AS no_shows,
            COUNT(a.appointment_id) FILTER (WHERE a.status = 'cancelled')   AS cancellations,
            ROUND(
                (100.0 * COUNT(a.appointment_id) FILTER (WHERE a.status = 'no_show')
                / NULLIF(COUNT(a.appointment_id), 0))::NUMERIC, 2
            )                                                          AS no_show_rate_pct,
            ROUND(
                (100.0 * COUNT(a.appointment_id) FILTER (WHERE a.status = 'cancelled')
                / NULLIF(COUNT(a.appointment_id), 0))::NUMERIC, 2
            )                                                          AS cancellation_rate_pct,
            ROUND(
                (100.0 * COUNT(a.appointment_id) FILTER (
                    WHERE a.status IN ('no_show', 'cancelled')
                ) / NULLIF(COUNT(a.appointment_id), 0))::NUMERIC, 2
            )                                                          AS combined_loss_rate_pct
        FROM doctors d
        JOIN appointments a   ON a.doctor_id      = d.doctor_id
        JOIN departments dep  ON dep.department_id = d.department_id
        GROUP BY d.doctor_id, d.first_name, d.last_name, dep.name, d.salary
        ORDER BY no_show_rate_pct DESC NULLS LAST
    """
    df = _run_query('DoctorNoshowRate', sql)
    if not df.empty:
        for col in ['no_show_rate_pct', 'cancellation_rate_pct', 'combined_loss_rate_pct']:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0.0)
    return df


# ---------------------------------------------------------------------------
# 8. Billing status breakdown
# ---------------------------------------------------------------------------

def get_billing_status_breakdown() -> pd.DataFrame:
    """
    Returns count and revenue totals grouped by payment_status.
    Columns: payment_status, bill_count, total_amount, share_pct
    """
    sql = """
        SELECT
            payment_status,
            COUNT(*)                                                   AS bill_count,
            ROUND(SUM(total_amount)::NUMERIC, 2)                     AS total_amount,
            ROUND(
                (100.0 * COUNT(*) / SUM(COUNT(*)) OVER ())::NUMERIC, 2
            )                                                          AS share_pct
        FROM billing
        GROUP BY payment_status
        ORDER BY total_amount DESC
    """
    df = _run_query('BillingStatusBreakdown', sql)
    if not df.empty:
        df['total_amount'] = pd.to_numeric(df['total_amount'], errors='coerce')
        df['share_pct'] = pd.to_numeric(df['share_pct'], errors='coerce')
    return df


# ---------------------------------------------------------------------------
# 9. Appointment status breakdown
# ---------------------------------------------------------------------------

def get_appointment_status_breakdown() -> pd.DataFrame:
    """
    Returns appointment counts grouped by status.
    Columns: status, count, share_pct
    """
    sql = """
        SELECT
            status,
            COUNT(*)                                                   AS count,
            ROUND(
                (100.0 * COUNT(*) / SUM(COUNT(*)) OVER ())::NUMERIC, 2
            )                                                          AS share_pct
        FROM appointments
        GROUP BY status
        ORDER BY count DESC
    """
    return _run_query('AppointmentStatusBreakdown', sql)


# ---------------------------------------------------------------------------
# 10. Top diagnoses
# ---------------------------------------------------------------------------

def get_top_diagnoses(limit: int = 15) -> pd.DataFrame:
    """
    Returns most frequent diagnoses with average treatment cost.
    Columns: diagnosis, frequency, avg_treatment_cost, total_cost_burden,
             unique_patients, frequency_rank
    """
    sql = """
        SELECT
            mr.diagnosis,
            COUNT(mr.record_id)                                       AS frequency,
            ROUND(AVG(b.total_amount)::NUMERIC, 2)                  AS avg_treatment_cost,
            ROUND(MIN(b.total_amount)::NUMERIC, 2)                  AS min_cost,
            ROUND(MAX(b.total_amount)::NUMERIC, 2)                  AS max_cost,
            ROUND(SUM(b.total_amount)::NUMERIC, 2)                  AS total_cost_burden,
            COUNT(DISTINCT mr.patient_id)                            AS unique_patients,
            RANK() OVER (ORDER BY COUNT(mr.record_id) DESC)          AS frequency_rank
        FROM medical_records mr
        JOIN billing b ON b.appointment_id = mr.appointment_id
        WHERE b.payment_status != 'waived'
        GROUP BY mr.diagnosis
        ORDER BY frequency DESC
        LIMIT :limit
    """
    df = _run_query('TopDiagnoses', sql, {'limit': limit})
    if not df.empty:
        for col in ['avg_treatment_cost', 'min_cost', 'max_cost', 'total_cost_burden']:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    return df


# ---------------------------------------------------------------------------
# 11. Patient age distribution (for histogram)
# ---------------------------------------------------------------------------

def get_patient_age_distribution() -> pd.DataFrame:
    """
    Returns age for all active patients.
    Columns: patient_id, patient_name, age, gender
    """
    sql = """
        SELECT
            patient_id,
            first_name || ' ' || last_name   AS patient_name,
            DATE_PART('year', AGE(date_of_birth))::INT AS age,
            gender
        FROM patients
        WHERE is_active = TRUE AND date_of_birth IS NOT NULL
        ORDER BY age
    """
    df = _run_query('PatientAgeDistribution', sql)
    if not df.empty:
        df['age'] = pd.to_numeric(df['age'], errors='coerce').astype('Int64')
    return df


# ---------------------------------------------------------------------------
# 12. New patient registrations per month
# ---------------------------------------------------------------------------

def get_new_patient_registrations() -> pd.DataFrame:
    """
    Returns count of new patient registrations per month.
    Columns: reg_month, month_label, new_patients
    """
    sql = """
        SELECT
            DATE_TRUNC('month', registered_at)                       AS reg_month,
            TO_CHAR(DATE_TRUNC('month', registered_at), 'Mon YYYY')  AS month_label,
            COUNT(*)                                                   AS new_patients
        FROM patients
        GROUP BY DATE_TRUNC('month', registered_at)
        ORDER BY reg_month ASC
    """
    df = _run_query('NewPatientRegistrations', sql)
    if not df.empty:
        df['reg_month'] = pd.to_datetime(df['reg_month'])
    return df


# ---------------------------------------------------------------------------
# 13. Appointment volume heatmap (department × month)
# ---------------------------------------------------------------------------

def get_appointment_volume_heatmap() -> pd.DataFrame:
    """
    Returns appointment counts by department and month for heatmap.
    Columns: department, month_label, appointment_count
    """
    sql = """
        SELECT
            dep.name                                                   AS department,
            TO_CHAR(DATE_TRUNC('month', a.scheduled_at), 'Mon YYYY') AS month_label,
            DATE_TRUNC('month', a.scheduled_at)                       AS month_date,
            COUNT(a.appointment_id)                                    AS appointment_count
        FROM appointments a
        JOIN departments dep ON dep.department_id = a.department_id
        GROUP BY dep.name, DATE_TRUNC('month', a.scheduled_at)
        ORDER BY month_date ASC, dep.name
    """
    return _run_query('AppointmentVolumeHeatmap', sql)


# ---------------------------------------------------------------------------
# 14. Inventory status
# ---------------------------------------------------------------------------

def get_inventory_status() -> pd.DataFrame:
    """
    Returns full inventory with a low-stock flag.
    Columns: medication_name, category, stock_quantity, reorder_level,
             supplier_name, last_restocked_at, is_low_stock
    """
    sql = """
        SELECT
            m.medication_id,
            m.name                                                     AS medication_name,
            m.category,
            m.unit_price,
            m.stock_quantity,
            m.manufacturer,
            inv.reorder_level,
            inv.supplier_name,
            inv.last_restocked_at,
            CASE WHEN m.stock_quantity <= inv.reorder_level
                 THEN TRUE ELSE FALSE END                              AS is_low_stock
        FROM medications m
        JOIN inventory inv ON inv.medication_id = m.medication_id
        ORDER BY is_low_stock DESC, m.stock_quantity ASC
    """
    df = _run_query('InventoryStatus', sql)
    if not df.empty:
        df['last_restocked_at'] = pd.to_datetime(df['last_restocked_at'])
        df['is_low_stock'] = df['is_low_stock'].astype(bool)
    return df


# ---------------------------------------------------------------------------
# 15. KPI summary for Overview page
# ---------------------------------------------------------------------------

def get_kpi_summary() -> dict:
    """
    Returns a dict of high-level KPIs for the Overview dashboard page.
    Keys: total_revenue, total_revenue_prev_month, total_appointments,
          total_appointments_prev_month, active_patients, overdue_bills_count
    """
    sql = """
        SELECT
            -- Current month revenue
            COALESCE(SUM(b.total_amount) FILTER (
                WHERE DATE_TRUNC('month', b.billed_at) = DATE_TRUNC('month', NOW())
                  AND b.payment_status != 'waived'
            ), 0)                                                      AS current_month_revenue,

            -- Previous month revenue
            COALESCE(SUM(b.total_amount) FILTER (
                WHERE DATE_TRUNC('month', b.billed_at) =
                      DATE_TRUNC('month', NOW()) - INTERVAL '1 month'
                  AND b.payment_status != 'waived'
            ), 0)                                                      AS prev_month_revenue,

            -- Total all-time revenue
            COALESCE(SUM(b.total_amount) FILTER (
                WHERE b.payment_status != 'waived'
            ), 0)                                                      AS total_revenue,

            -- Pending bills
            COUNT(*) FILTER (WHERE b.payment_status = 'pending')      AS overdue_bills_count
        FROM billing b
    """
    appt_sql = """
        SELECT
            COUNT(*) FILTER (
                WHERE DATE_TRUNC('month', scheduled_at) = DATE_TRUNC('month', NOW())
            )                                                          AS current_month_appts,
            COUNT(*) FILTER (
                WHERE DATE_TRUNC('month', scheduled_at) =
                      DATE_TRUNC('month', NOW()) - INTERVAL '1 month'
            )                                                          AS prev_month_appts,
            COUNT(*)                                                   AS total_appointments
        FROM appointments
    """
    patient_sql = "SELECT COUNT(*) AS active_patients FROM patients WHERE is_active = TRUE"

    kpis = {}
    try:
        engine = get_engine()
        with engine.connect() as conn:
            row = conn.execute(text(sql)).fetchone()
            kpis['current_month_revenue'] = float(row[0])
            kpis['prev_month_revenue'] = float(row[1])
            kpis['total_revenue'] = float(row[2])
            kpis['overdue_bills_count'] = int(row[3])

            row2 = conn.execute(text(appt_sql)).fetchone()
            kpis['current_month_appts'] = int(row2[0])
            kpis['prev_month_appts'] = int(row2[1])
            kpis['total_appointments'] = int(row2[2])

            row3 = conn.execute(text(patient_sql)).fetchone()
            kpis['active_patients'] = int(row3[0])

        logger.info("KPI summary fetched: revenue=%.2f, appointments=%d, patients=%d",
                    kpis['total_revenue'], kpis['total_appointments'], kpis['active_patients'])
    except Exception as exc:
        logger.error("KPI summary failed: %s", exc)
        kpis = {
            'current_month_revenue': 0.0, 'prev_month_revenue': 0.0,
            'total_revenue': 0.0, 'overdue_bills_count': 0,
            'current_month_appts': 0, 'prev_month_appts': 0,
            'total_appointments': 0, 'active_patients': 0,
        }
    return kpis
