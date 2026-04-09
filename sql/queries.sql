-- =============================================================================
-- MediFlow — Business Intelligence Queries
-- 12 complex analytical SQL queries for hospital operations
-- Requires PostgreSQL 14+
-- =============================================================================


-- -----------------------------------------------------------------------------
-- QUERY 1: Top 5 doctors by completed appointments (with department name)
-- Purpose: Identify highest-performing physicians for recognition and workload
--          balancing decisions.
-- -----------------------------------------------------------------------------
SELECT
    d.doctor_id,
    d.first_name || ' ' || d.last_name                          AS doctor_name,
    d.specialization,
    dep.name                                                     AS department,
    COUNT(a.appointment_id)                                      AS completed_appointments,
    RANK() OVER (ORDER BY COUNT(a.appointment_id) DESC)          AS performance_rank
FROM doctors d
JOIN appointments a   ON a.doctor_id    = d.doctor_id
JOIN departments dep  ON dep.department_id = d.department_id
WHERE a.status = 'completed'
GROUP BY d.doctor_id, d.first_name, d.last_name, d.specialization, dep.name
ORDER BY completed_appointments DESC
LIMIT 5;


-- -----------------------------------------------------------------------------
-- QUERY 2: Monthly revenue trend for the last 12 months
-- Purpose: Track hospital financial performance month-over-month to identify
--          growth trends, seasonal patterns, and revenue dips.
-- -----------------------------------------------------------------------------
SELECT
    DATE_TRUNC('month', b.billed_at)                            AS billing_month,
    TO_CHAR(DATE_TRUNC('month', b.billed_at), 'Mon YYYY')       AS month_label,
    COUNT(b.bill_id)                                             AS total_bills,
    ROUND(SUM(b.total_amount), 2)                               AS total_revenue,
    ROUND(AVG(b.total_amount), 2)                               AS avg_bill_amount,
    ROUND(SUM(b.consultation_fee), 2)                           AS consultation_revenue,
    ROUND(SUM(b.medication_cost), 2)                            AS medication_revenue,
    ROUND(SUM(b.lab_cost), 2)                                   AS lab_revenue
FROM billing b
WHERE b.billed_at >= DATE_TRUNC('month', NOW()) - INTERVAL '11 months'
  AND b.payment_status != 'waived'
GROUP BY DATE_TRUNC('month', b.billed_at)
ORDER BY billing_month ASC;


-- -----------------------------------------------------------------------------
-- QUERY 3: Patient lifetime value — total billed per patient, ranked
-- Purpose: Identify high-value patients for VIP care programs, insurance
--          negotiations, and retention strategy.
-- -----------------------------------------------------------------------------
SELECT
    p.patient_id,
    p.first_name || ' ' || p.last_name                         AS patient_name,
    p.gender,
    DATE_PART('year', AGE(p.date_of_birth))::INT               AS age,
    p.blood_type,
    COUNT(b.bill_id)                                            AS total_visits,
    ROUND(SUM(b.total_amount), 2)                              AS lifetime_value,
    ROUND(AVG(b.total_amount), 2)                              AS avg_bill_per_visit,
    MIN(b.billed_at)::DATE                                     AS first_visit,
    MAX(b.billed_at)::DATE                                     AS last_visit,
    RANK() OVER (ORDER BY SUM(b.total_amount) DESC)            AS value_rank
FROM patients p
JOIN billing b ON b.patient_id = p.patient_id
WHERE b.payment_status != 'waived'
GROUP BY p.patient_id, p.first_name, p.last_name, p.gender, p.date_of_birth, p.blood_type
ORDER BY lifetime_value DESC;


-- -----------------------------------------------------------------------------
-- QUERY 4: Department revenue comparison — total revenue per department
-- Purpose: Evaluate revenue contribution per department for budget allocation
--          and staffing decisions.
-- -----------------------------------------------------------------------------
SELECT
    dep.name                                                    AS department,
    dep.floor_number,
    COUNT(DISTINCT a.appointment_id)                            AS total_appointments,
    COUNT(DISTINCT b.bill_id)                                   AS total_bills,
    ROUND(SUM(b.total_amount), 2)                              AS total_revenue,
    ROUND(AVG(b.total_amount), 2)                              AS avg_bill,
    ROUND(SUM(b.consultation_fee), 2)                          AS consultation_revenue,
    ROUND(SUM(b.medication_cost), 2)                           AS medication_revenue,
    ROUND(SUM(b.lab_cost), 2)                                  AS lab_revenue,
    ROUND(
        100.0 * SUM(b.total_amount) / SUM(SUM(b.total_amount)) OVER (),
        2
    )                                                           AS revenue_share_pct
FROM departments dep
JOIN appointments a  ON a.department_id  = dep.department_id
JOIN billing b       ON b.appointment_id = a.appointment_id
WHERE b.payment_status != 'waived'
GROUP BY dep.department_id, dep.name, dep.floor_number
ORDER BY total_revenue DESC;


-- -----------------------------------------------------------------------------
-- QUERY 5: Doctor workload analysis — appointments per doctor per month
--          using window functions
-- Purpose: Identify overloaded and underutilised doctors for scheduling
--          optimisation and resource planning.
-- -----------------------------------------------------------------------------
WITH monthly_workload AS (
    SELECT
        d.doctor_id,
        d.first_name || ' ' || d.last_name                     AS doctor_name,
        dep.name                                                AS department,
        DATE_TRUNC('month', a.scheduled_at)                    AS work_month,
        COUNT(a.appointment_id)                                 AS monthly_appointments
    FROM doctors d
    JOIN appointments a  ON a.doctor_id      = d.doctor_id
    JOIN departments dep ON dep.department_id = d.department_id
    GROUP BY d.doctor_id, d.first_name, d.last_name, dep.name,
             DATE_TRUNC('month', a.scheduled_at)
)
SELECT
    doctor_id,
    doctor_name,
    department,
    TO_CHAR(work_month, 'Mon YYYY')                             AS month,
    monthly_appointments,
    ROUND(AVG(monthly_appointments) OVER (
        PARTITION BY doctor_id
        ORDER BY work_month
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ), 1)                                                       AS rolling_3mo_avg,
    ROUND(AVG(monthly_appointments) OVER (PARTITION BY doctor_id), 1)
                                                                AS overall_avg,
    RANK() OVER (
        PARTITION BY work_month
        ORDER BY monthly_appointments DESC
    )                                                           AS rank_in_month
FROM monthly_workload
ORDER BY work_month DESC, monthly_appointments DESC;


-- -----------------------------------------------------------------------------
-- QUERY 6: Patient retention — patients with more than one visit,
--          with total visit count and average gap between visits
-- Purpose: Measure loyalty and care continuity; identify patients who may
--          need proactive outreach.
-- -----------------------------------------------------------------------------
WITH visit_gaps AS (
    SELECT
        p.patient_id,
        p.first_name || ' ' || p.last_name                     AS patient_name,
        a.scheduled_at,
        LAG(a.scheduled_at) OVER (
            PARTITION BY p.patient_id
            ORDER BY a.scheduled_at
        )                                                       AS prev_visit
    FROM patients p
    JOIN appointments a ON a.patient_id = p.patient_id
    WHERE a.status = 'completed'
)
SELECT
    patient_id,
    patient_name,
    COUNT(*)                                                    AS total_visits,
    MIN(scheduled_at)::DATE                                     AS first_visit,
    MAX(scheduled_at)::DATE                                     AS last_visit,
    ROUND(
        AVG(EXTRACT(DAY FROM scheduled_at - prev_visit))
        FILTER (WHERE prev_visit IS NOT NULL),
        1
    )                                                           AS avg_days_between_visits,
    MAX(EXTRACT(DAY FROM scheduled_at - prev_visit))
        FILTER (WHERE prev_visit IS NOT NULL)                  AS max_gap_days
FROM visit_gaps
GROUP BY patient_id, patient_name
HAVING COUNT(*) > 1
ORDER BY total_visits DESC, avg_days_between_visits ASC;


-- -----------------------------------------------------------------------------
-- QUERY 7: Most prescribed medications — top 10 by quantity and revenue
-- Purpose: Optimise pharmacy procurement, identify high-revenue drugs, and
--          support formulary management decisions.
-- -----------------------------------------------------------------------------
SELECT
    m.medication_id,
    m.name                                                      AS medication_name,
    m.category,
    m.manufacturer,
    m.unit_price,
    COUNT(pr.prescription_id)                                   AS prescription_count,
    SUM(pr.quantity_prescribed)                                 AS total_quantity_dispensed,
    ROUND(SUM(pr.quantity_prescribed * m.unit_price), 2)        AS estimated_revenue,
    ROUND(AVG(pr.duration_days), 1)                             AS avg_duration_days,
    RANK() OVER (ORDER BY SUM(pr.quantity_prescribed) DESC)     AS quantity_rank
FROM medications m
JOIN prescriptions pr ON pr.medication_id = m.medication_id
GROUP BY m.medication_id, m.name, m.category, m.manufacturer, m.unit_price
ORDER BY total_quantity_dispensed DESC
LIMIT 10;


-- -----------------------------------------------------------------------------
-- QUERY 8: Appointment no-show and cancellation rate per doctor
-- Purpose: Identify doctors or departments with high no-show rates to guide
--          reminder system improvements and scheduling policy changes.
-- -----------------------------------------------------------------------------
SELECT
    d.doctor_id,
    d.first_name || ' ' || d.last_name                         AS doctor_name,
    dep.name                                                    AS department,
    COUNT(a.appointment_id)                                     AS total_appointments,
    COUNT(a.appointment_id) FILTER (WHERE a.status = 'completed')   AS completed,
    COUNT(a.appointment_id) FILTER (WHERE a.status = 'no_show')     AS no_shows,
    COUNT(a.appointment_id) FILTER (WHERE a.status = 'cancelled')   AS cancellations,
    ROUND(
        100.0 * COUNT(a.appointment_id) FILTER (WHERE a.status = 'no_show')
        / NULLIF(COUNT(a.appointment_id), 0), 2
    )                                                           AS no_show_rate_pct,
    ROUND(
        100.0 * COUNT(a.appointment_id) FILTER (WHERE a.status = 'cancelled')
        / NULLIF(COUNT(a.appointment_id), 0), 2
    )                                                           AS cancellation_rate_pct,
    ROUND(
        100.0 * (
            COUNT(a.appointment_id) FILTER (WHERE a.status IN ('no_show','cancelled'))
        ) / NULLIF(COUNT(a.appointment_id), 0), 2
    )                                                           AS combined_loss_rate_pct
FROM doctors d
JOIN appointments a   ON a.doctor_id      = d.doctor_id
JOIN departments dep  ON dep.department_id = d.department_id
GROUP BY d.doctor_id, d.first_name, d.last_name, dep.name
ORDER BY no_show_rate_pct DESC NULLS LAST;


-- -----------------------------------------------------------------------------
-- QUERY 9: Average consultation fee, medication cost, and lab cost per department
-- Purpose: Benchmark pricing across departments; support cost-control reviews
--          and insurance tariff negotiations.
-- -----------------------------------------------------------------------------
SELECT
    dep.name                                                    AS department,
    COUNT(b.bill_id)                                            AS total_bills,
    ROUND(AVG(b.consultation_fee), 2)                          AS avg_consultation_fee,
    ROUND(AVG(b.medication_cost), 2)                           AS avg_medication_cost,
    ROUND(AVG(b.lab_cost), 2)                                  AS avg_lab_cost,
    ROUND(AVG(b.total_amount), 2)                              AS avg_total_bill,
    ROUND(MAX(b.total_amount), 2)                              AS max_bill,
    ROUND(MIN(b.total_amount), 2)                              AS min_bill,
    ROUND(STDDEV(b.total_amount), 2)                           AS stddev_bill
FROM departments dep
JOIN appointments a ON a.department_id  = dep.department_id
JOIN billing b      ON b.appointment_id = a.appointment_id
WHERE b.payment_status != 'waived'
GROUP BY dep.department_id, dep.name
ORDER BY avg_total_bill DESC;


-- -----------------------------------------------------------------------------
-- QUERY 10: Patients with pending bills older than 30 days
-- Purpose: Support accounts receivable follow-up; flag overdue accounts for
--          the billing team or insurance coordinators.
-- -----------------------------------------------------------------------------
SELECT
    p.patient_id,
    p.first_name || ' ' || p.last_name                         AS patient_name,
    p.phone,
    p.email,
    b.bill_id,
    b.billed_at::DATE                                          AS bill_date,
    CURRENT_DATE - b.billed_at::DATE                           AS days_overdue,
    ROUND(b.total_amount, 2)                                   AS amount_due,
    dep.name                                                    AS department,
    d.first_name || ' ' || d.last_name                        AS doctor_name,
    CASE
        WHEN CURRENT_DATE - b.billed_at::DATE > 90 THEN 'Critical'
        WHEN CURRENT_DATE - b.billed_at::DATE > 60 THEN 'High'
        ELSE 'Medium'
    END                                                         AS overdue_priority
FROM billing b
JOIN patients p      ON p.patient_id     = b.patient_id
JOIN appointments a  ON a.appointment_id = b.appointment_id
JOIN doctors d       ON d.doctor_id      = a.doctor_id
JOIN departments dep ON dep.department_id = a.department_id
WHERE b.payment_status = 'pending'
  AND b.billed_at < NOW() - INTERVAL '30 days'
ORDER BY days_overdue DESC;


-- -----------------------------------------------------------------------------
-- QUERY 11: Rolling 3-month revenue per department using window functions
-- Purpose: Smooth out month-to-month volatility; reveal sustained growth or
--          decline trends in each department's revenue stream.
-- -----------------------------------------------------------------------------
WITH dept_monthly AS (
    SELECT
        dep.name                                                AS department,
        DATE_TRUNC('month', b.billed_at)                       AS billing_month,
        ROUND(SUM(b.total_amount), 2)                          AS monthly_revenue
    FROM departments dep
    JOIN appointments a ON a.department_id  = dep.department_id
    JOIN billing b      ON b.appointment_id = a.appointment_id
    WHERE b.payment_status != 'waived'
    GROUP BY dep.name, DATE_TRUNC('month', b.billed_at)
)
SELECT
    department,
    TO_CHAR(billing_month, 'Mon YYYY')                         AS month,
    monthly_revenue,
    ROUND(
        AVG(monthly_revenue) OVER (
            PARTITION BY department
            ORDER BY billing_month
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ), 2
    )                                                           AS rolling_3mo_avg_revenue,
    ROUND(
        SUM(monthly_revenue) OVER (
            PARTITION BY department
            ORDER BY billing_month
        ), 2
    )                                                           AS cumulative_revenue,
    ROUND(
        100.0 * (monthly_revenue - LAG(monthly_revenue) OVER (
            PARTITION BY department ORDER BY billing_month
        )) / NULLIF(LAG(monthly_revenue) OVER (
            PARTITION BY department ORDER BY billing_month
        ), 0), 2
    )                                                           AS mom_growth_pct
FROM dept_monthly
ORDER BY department, billing_month;


-- -----------------------------------------------------------------------------
-- QUERY 12: Top diagnoses by frequency and associated average treatment cost
-- Purpose: Understand the clinical burden and economic impact of common
--          diagnoses; guide resource allocation and clinical pathway design.
-- -----------------------------------------------------------------------------
SELECT
    mr.diagnosis,
    COUNT(mr.record_id)                                         AS frequency,
    ROUND(AVG(b.total_amount), 2)                              AS avg_treatment_cost,
    ROUND(MIN(b.total_amount), 2)                              AS min_cost,
    ROUND(MAX(b.total_amount), 2)                              AS max_cost,
    ROUND(SUM(b.total_amount), 2)                              AS total_cost_burden,
    COUNT(DISTINCT mr.patient_id)                              AS unique_patients,
    COUNT(DISTINCT mr.doctor_id)                               AS treating_doctors,
    RANK() OVER (ORDER BY COUNT(mr.record_id) DESC)            AS frequency_rank
FROM medical_records mr
JOIN billing b ON b.appointment_id = mr.appointment_id
WHERE b.payment_status != 'waived'
GROUP BY mr.diagnosis
ORDER BY frequency DESC
LIMIT 20;
