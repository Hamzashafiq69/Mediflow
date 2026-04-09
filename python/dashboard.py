"""
MediFlow — Hospital Operations & Patient Analytics Dashboard
Streamlit + Plotly | Run with: streamlit run python/dashboard.py
"""

import os
import sys
import logging

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ---------------------------------------------------------------------------
# Path setup
# ---------------------------------------------------------------------------
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import config.config as cfg

# Initialise config before importing analytics
try:
    cfg.validate()
except EnvironmentError as e:
    st.error(f"Configuration error: {e}")
    st.stop()

from python.analytics import (
    get_monthly_revenue_trend,
    get_top_doctors_by_appointments,
    get_department_revenue,
    get_patient_lifetime_value,
    get_most_prescribed_medications,
    get_overdue_billing,
    get_doctor_noshow_rate,
    get_billing_status_breakdown,
    get_appointment_status_breakdown,
    get_top_diagnoses,
    get_patient_age_distribution,
    get_new_patient_registrations,
    get_appointment_volume_heatmap,
    get_inventory_status,
    get_kpi_summary,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Page config — must be first Streamlit call
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="MediFlow Analytics",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Color palette
# ---------------------------------------------------------------------------
PRIMARY = "#1D9E75"
SECONDARY = "#5DCAA5"
ACCENT = "#EF9F27"
DANGER = "#D85A30"
LIGHT_BG = "#F8FAF9"
CARD_COLORS = [PRIMARY, SECONDARY, ACCENT, DANGER,
               "#2E86AB", "#A23B72", "#F18F01", "#C73E1D"]

# ---------------------------------------------------------------------------
# Custom CSS
# ---------------------------------------------------------------------------
st.markdown("""
<style>
    /* ---- Global ---- */
    .stApp { background-color: #F4F7F5; font-family: 'Inter', sans-serif; }

    /* ---- Sidebar ---- */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #085041 0%, #0a6654 60%, #0d7a63 100%) !important;
    }
    [data-testid="stSidebar"] * { color: #FFFFFF !important; }
    [data-testid="stSidebar"] .stRadio label { color: #E0F5F0 !important; }
    [data-testid="stSidebar"] .stButton > button {
        background-color: #1D9E75 !important;
        color: white !important;
        border: none !important;
        border-radius: 6px !important;
        width: 100% !important;
        font-weight: 600 !important;
    }
    [data-testid="stSidebar"] .stButton > button:hover {
        background-color: #5DCAA5 !important;
    }
    [data-testid="stSidebar"] hr { border-color: rgba(255,255,255,0.2) !important; }

    /* ---- Page header banner ---- */
    .page-header {
        background: linear-gradient(90deg, #085041, #1D9E75);
        color: white;
        padding: 18px 28px;
        border-radius: 10px;
        margin-bottom: 24px;
        box-shadow: 0 4px 12px rgba(8,80,65,0.25);
    }
    .page-header h1 { margin: 0; font-size: 1.75rem; font-weight: 700; }
    .page-header p  { margin: 4px 0 0; opacity: 0.85; font-size: 0.95rem; }

    /* ---- KPI metric cards ---- */
    [data-testid="metric-container"] {
        background: white;
        border-left: 5px solid #1D9E75;
        border-radius: 10px;
        padding: 16px 20px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.07);
    }
    [data-testid="stMetricValue"]  { font-size: 2rem !important; font-weight: 700; color: #085041; }
    [data-testid="stMetricLabel"]  { font-size: 0.8rem !important; color: #6B7280; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; }
    [data-testid="stMetricDelta"]  { font-size: 0.85rem !important; font-weight: 600; }

    /* ---- Chart cards ---- */
    .chart-card {
        background: white;
        border-radius: 10px;
        padding: 20px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.06);
        margin-bottom: 20px;
    }

    /* ---- Section titles ---- */
    .section-title {
        font-size: 1.05rem;
        font-weight: 700;
        color: #085041;
        margin-bottom: 12px;
        padding-bottom: 6px;
        border-bottom: 2px solid #E5EDE9;
    }

    /* ---- DataFrames ---- */
    [data-testid="stDataFrame"] { border-radius: 8px; overflow: hidden; }

    /* ---- Sidebar footer ---- */
    .sidebar-footer {
        position: fixed;
        bottom: 20px;
        font-size: 0.72rem;
        color: rgba(255,255,255,0.55) !important;
        text-align: center;
        width: 220px;
    }

    /* ---- Dividers ---- */
    hr { border: none; border-top: 1px solid #E5EDE9; margin: 16px 0; }
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Plotly layout defaults
# ---------------------------------------------------------------------------
CHART_LAYOUT = dict(
    paper_bgcolor='rgba(0,0,0,0)',
    plot_bgcolor='rgba(0,0,0,0)',
    font=dict(family='Inter, Arial, sans-serif', size=12, color='#374151'),
    margin=dict(t=40, b=40, l=40, r=20),
    legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1),
    colorway=CARD_COLORS,
)


def apply_chart_defaults(fig, title: str = '') -> go.Figure:
    fig.update_layout(**CHART_LAYOUT, title=dict(text=title, font=dict(size=14, color='#111827')))
    fig.update_xaxes(showgrid=True, gridcolor='#F3F4F6', zeroline=False)
    fig.update_yaxes(showgrid=True, gridcolor='#F3F4F6', zeroline=False)
    return fig


def page_header(title: str, subtitle: str = '') -> None:
    st.markdown(
        f'<div class="page-header"><h1>🏥 {title}</h1>'
        f'<p>{subtitle}</p></div>',
        unsafe_allow_html=True
    )


def warn_empty(df: pd.DataFrame, label: str) -> bool:
    """Return True if DataFrame is empty and show warning."""
    if df is None or df.empty:
        st.warning(f"No data available for: {label}")
        return True
    return False


# ---------------------------------------------------------------------------
# Cached analytics functions (Streamlit cache)
# ---------------------------------------------------------------------------
@st.cache_data(ttl=300, show_spinner=False)
def cached_monthly_revenue():
    return get_monthly_revenue_trend()

@st.cache_data(ttl=300, show_spinner=False)
def cached_top_doctors():
    return get_top_doctors_by_appointments(limit=10)

@st.cache_data(ttl=300, show_spinner=False)
def cached_dept_revenue():
    return get_department_revenue()

@st.cache_data(ttl=300, show_spinner=False)
def cached_patient_ltv():
    return get_patient_lifetime_value(limit=20)

@st.cache_data(ttl=300, show_spinner=False)
def cached_medications():
    return get_most_prescribed_medications(limit=10)

@st.cache_data(ttl=300, show_spinner=False)
def cached_overdue():
    return get_overdue_billing()

@st.cache_data(ttl=300, show_spinner=False)
def cached_noshow():
    return get_doctor_noshow_rate()

@st.cache_data(ttl=300, show_spinner=False)
def cached_billing_status():
    return get_billing_status_breakdown()

@st.cache_data(ttl=300, show_spinner=False)
def cached_appt_status():
    return get_appointment_status_breakdown()

@st.cache_data(ttl=300, show_spinner=False)
def cached_diagnoses():
    return get_top_diagnoses(limit=15)

@st.cache_data(ttl=300, show_spinner=False)
def cached_age_distribution():
    return get_patient_age_distribution()

@st.cache_data(ttl=300, show_spinner=False)
def cached_registrations():
    return get_new_patient_registrations()

@st.cache_data(ttl=300, show_spinner=False)
def cached_heatmap():
    return get_appointment_volume_heatmap()

@st.cache_data(ttl=300, show_spinner=False)
def cached_inventory():
    return get_inventory_status()

@st.cache_data(ttl=300, show_spinner=False)
def cached_kpis():
    return get_kpi_summary()


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🏥")
    st.markdown("### MediFlow Analytics")
    st.markdown("*Hospital Operations Platform*")
    st.markdown("---")

    page = st.radio(
        "Navigation",
        options=[
            "Overview",
            "Doctor Performance",
            "Patient Analytics",
            "Department Analysis",
            "Billing & Finance",
            "Medications & Inventory",
        ],
        label_visibility="collapsed",
    )

    st.markdown("---")

    if st.button("🔄  Refresh Data"):
        st.cache_data.clear()
        st.success("Cache cleared — data refreshed.")
        st.rerun()

    st.markdown(
        '<div class="sidebar-footer">MediFlow v1.0<br>'
        'Built with Python &amp; PostgreSQL</div>',
        unsafe_allow_html=True,
    )


# ===========================================================================
# PAGE: Overview
# ===========================================================================
if page == "Overview":
    page_header("Overview", "Hospital-wide KPIs and performance at a glance")

    with st.spinner("Loading KPIs ..."):
        kpis = cached_kpis()
        df_revenue = cached_monthly_revenue()
        df_doctors = cached_top_doctors()
        df_billing_status = cached_billing_status()

    # ---- KPI cards ----
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        rev_delta = kpis['current_month_revenue'] - kpis['prev_month_revenue']
        st.metric(
            "Total Revenue (All-time)",
            f"PKR {kpis['total_revenue']:,.0f}",
            delta=f"PKR {rev_delta:+,.0f} vs last month",
        )
    with col2:
        appt_delta = kpis['current_month_appts'] - kpis['prev_month_appts']
        st.metric(
            "Total Appointments",
            f"{kpis['total_appointments']:,}",
            delta=f"{appt_delta:+d} vs last month",
        )
    with col3:
        st.metric(
            "Active Patients",
            f"{kpis['active_patients']:,}",
            delta=None,
        )
    with col4:
        st.metric(
            "Pending Bills",
            f"{kpis['overdue_bills_count']:,}",
            delta=None,
            delta_color="inverse",
        )

    st.markdown("---")

    # ---- Monthly Revenue Trend ----
    st.markdown('<p class="section-title">Monthly Revenue Trend (Last 12 Months)</p>',
                unsafe_allow_html=True)

    if not warn_empty(df_revenue, "Monthly Revenue Trend"):
        fig_rev = go.Figure()
        fig_rev.add_trace(go.Scatter(
            x=df_revenue['billing_month'],
            y=df_revenue['total_revenue'],
            mode='lines+markers',
            name='Total Revenue',
            line=dict(color=PRIMARY, width=3, shape='spline'),
            fill='tozeroy',
            fillcolor='rgba(29,158,117,0.12)',
            marker=dict(size=7, color=PRIMARY),
        ))
        fig_rev.add_trace(go.Scatter(
            x=df_revenue['billing_month'],
            y=df_revenue['consultation_revenue'],
            mode='lines',
            name='Consultation',
            line=dict(color=SECONDARY, width=2, dash='dot'),
        ))
        apply_chart_defaults(fig_rev, 'Monthly Revenue (PKR)')
        fig_rev.update_yaxes(tickprefix='PKR ', tickformat=',.0f')
        st.plotly_chart(fig_rev, use_container_width=True)

    st.markdown("---")

    col_left, col_right = st.columns(2)

    # ---- Top 5 Doctors ----
    with col_left:
        st.markdown('<p class="section-title">Top 5 Doctors by Completed Appointments</p>',
                    unsafe_allow_html=True)
        top5 = df_doctors.head(5) if not df_doctors.empty else pd.DataFrame()
        if not warn_empty(top5, "Top Doctors"):
            fig_doc = px.bar(
                top5.sort_values('completed_appointments'),
                x='completed_appointments',
                y='doctor_name',
                orientation='h',
                color='completed_appointments',
                color_continuous_scale=[[0, SECONDARY], [1, PRIMARY]],
                text='completed_appointments',
                labels={'completed_appointments': 'Appointments', 'doctor_name': ''},
            )
            fig_doc.update_traces(textposition='outside')
            fig_doc.update_coloraxes(showscale=False)
            apply_chart_defaults(fig_doc)
            fig_doc.update_layout(margin=dict(l=160, t=20, b=30, r=40))
            st.plotly_chart(fig_doc, use_container_width=True)

    # ---- Billing Status Donut ----
    with col_right:
        st.markdown('<p class="section-title">Billing Status Breakdown</p>',
                    unsafe_allow_html=True)
        if not warn_empty(df_billing_status, "Billing Status"):
            fig_donut = px.pie(
                df_billing_status,
                names='payment_status',
                values='total_amount',
                hole=0.55,
                color='payment_status',
                color_discrete_map={
                    'paid': PRIMARY,
                    'pending': ACCENT,
                    'insurance': SECONDARY,
                    'waived': '#9CA3AF',
                },
            )
            fig_donut.update_traces(
                textinfo='label+percent',
                hovertemplate='%{label}<br>PKR %{value:,.0f}<extra></extra>',
            )
            apply_chart_defaults(fig_donut)
            st.plotly_chart(fig_donut, use_container_width=True)


# ===========================================================================
# PAGE: Doctor Performance
# ===========================================================================
elif page == "Doctor Performance":
    page_header("Doctor Performance", "Workload, efficiency, and appointment analytics per physician")

    with st.spinner("Loading doctor analytics ..."):
        df_docs = cached_top_doctors()
        df_noshow = cached_noshow()

    # ---- Appointments per doctor grouped by department ----
    st.markdown('<p class="section-title">Appointments per Doctor (by Department)</p>',
                unsafe_allow_html=True)

    if not warn_empty(df_docs, "Doctor Appointments"):
        fig_bar = px.bar(
            df_docs,
            x='doctor_name',
            y='completed_appointments',
            color='department',
            barmode='group',
            color_discrete_sequence=CARD_COLORS,
            text='completed_appointments',
            labels={'completed_appointments': 'Completed Appointments', 'doctor_name': 'Doctor'},
        )
        fig_bar.update_traces(textposition='outside')
        apply_chart_defaults(fig_bar, 'Completed Appointments by Doctor')
        fig_bar.update_layout(xaxis_tickangle=-35)
        st.plotly_chart(fig_bar, use_container_width=True)

    st.markdown("---")

    col1, col2 = st.columns(2)

    # ---- No-show rate bubble scatter ----
    with col1:
        st.markdown('<p class="section-title">No-Show Rate vs Total Appointments</p>',
                    unsafe_allow_html=True)
        if not warn_empty(df_noshow, "No-Show Rate"):
            fig_scatter = px.scatter(
                df_noshow,
                x='total_appointments',
                y='no_show_rate_pct',
                size='salary',
                color='department',
                hover_name='doctor_name',
                hover_data={'total_appointments': True, 'no_shows': True, 'salary': ':,.0f'},
                size_max=40,
                color_discrete_sequence=CARD_COLORS,
                labels={
                    'total_appointments': 'Total Appointments',
                    'no_show_rate_pct': 'No-Show Rate (%)',
                },
            )
            fig_scatter.add_hline(
                y=df_noshow['no_show_rate_pct'].mean(),
                line_dash='dash',
                line_color=DANGER,
                annotation_text='Avg no-show rate',
                annotation_position='top right',
            )
            apply_chart_defaults(fig_scatter)
            st.plotly_chart(fig_scatter, use_container_width=True)

    # ---- Cancellation breakdown per doctor ----
    with col2:
        st.markdown('<p class="section-title">Cancellation & No-Show Breakdown</p>',
                    unsafe_allow_html=True)
        if not warn_empty(df_noshow, "Cancellations"):
            top10 = df_noshow.nlargest(10, 'total_appointments')
            fig_loss = go.Figure()
            fig_loss.add_bar(
                name='No-Shows',
                x=top10['doctor_name'],
                y=top10['no_shows'],
                marker_color=DANGER,
            )
            fig_loss.add_bar(
                name='Cancellations',
                x=top10['doctor_name'],
                y=top10['cancellations'],
                marker_color=ACCENT,
            )
            fig_loss.update_layout(barmode='stack')
            apply_chart_defaults(fig_loss, 'No-Shows & Cancellations (Top 10 Doctors by Volume)')
            fig_loss.update_layout(xaxis_tickangle=-35)
            st.plotly_chart(fig_loss, use_container_width=True)

    st.markdown("---")

    # ---- Doctor details dataframe ----
    st.markdown('<p class="section-title">Doctor Details — Performance Table</p>',
                unsafe_allow_html=True)
    if not warn_empty(df_docs, "Doctor Table"):
        display_df = df_docs[['doctor_name', 'department', 'specialization',
                               'completed_appointments', 'salary', 'performance_rank']].copy()
        display_df.columns = ['Doctor', 'Department', 'Specialization',
                               'Completed Appts', 'Salary (PKR)', 'Rank']
        display_df['Salary (PKR)'] = display_df['Salary (PKR)'].apply(lambda x: f"{x:,.0f}")

        max_appts = display_df['Completed Appts'].max()

        def highlight_top(row):
            if row['Rank'] == 1:
                return ['background-color: #D1FAE5; font-weight: bold;'] * len(row)
            elif row['Rank'] <= 3:
                return ['background-color: #ECFDF5;'] * len(row)
            return [''] * len(row)

        st.dataframe(
            display_df.style.apply(highlight_top, axis=1),
            use_container_width=True,
            hide_index=True,
        )


# ===========================================================================
# PAGE: Patient Analytics
# ===========================================================================
elif page == "Patient Analytics":
    page_header("Patient Analytics", "Patient demographics, lifetime value, and retention insights")

    with st.spinner("Loading patient analytics ..."):
        df_ltv = cached_patient_ltv()
        df_ages = cached_age_distribution()
        df_reg = cached_registrations()
        df_overdue = cached_overdue()

    col1, col2 = st.columns(2)

    # ---- Patient Lifetime Value bar ----
    with col1:
        st.markdown('<p class="section-title">Top 15 Patients by Lifetime Value</p>',
                    unsafe_allow_html=True)
        if not warn_empty(df_ltv, "Patient LTV"):
            top15 = df_ltv.head(15)
            fig_ltv = px.bar(
                top15,
                x='lifetime_value',
                y='patient_name',
                orientation='h',
                color='lifetime_value',
                color_continuous_scale=[[0, SECONDARY], [1, PRIMARY]],
                text=top15['lifetime_value'].apply(lambda x: f"PKR {x:,.0f}"),
                labels={'lifetime_value': 'Total Billed (PKR)', 'patient_name': ''},
            )
            fig_ltv.update_traces(textposition='outside')
            fig_ltv.update_coloraxes(showscale=False)
            apply_chart_defaults(fig_ltv)
            fig_ltv.update_layout(margin=dict(l=160, t=20, b=30, r=100))
            st.plotly_chart(fig_ltv, use_container_width=True)

    # ---- Age distribution histogram ----
    with col2:
        st.markdown('<p class="section-title">Patient Age Distribution</p>',
                    unsafe_allow_html=True)
        if not warn_empty(df_ages, "Age Distribution"):
            fig_age = px.histogram(
                df_ages,
                x='age',
                nbins=20,
                color_discrete_sequence=[PRIMARY],
                labels={'age': 'Patient Age', 'count': 'Frequency'},
            )
            fig_age.update_traces(
                marker_line_color='white',
                marker_line_width=1,
                hovertemplate='Age: %{x}<br>Count: %{y}<extra></extra>',
            )
            apply_chart_defaults(fig_age, 'Distribution of Patient Ages')
            st.plotly_chart(fig_age, use_container_width=True)

    st.markdown("---")

    # ---- New patient registrations ----
    st.markdown('<p class="section-title">New Patient Registrations per Month</p>',
                unsafe_allow_html=True)
    if not warn_empty(df_reg, "Patient Registrations"):
        fig_reg = px.line(
            df_reg,
            x='reg_month',
            y='new_patients',
            markers=True,
            color_discrete_sequence=[ACCENT],
            labels={'reg_month': 'Month', 'new_patients': 'New Registrations'},
        )
        fig_reg.update_traces(line_width=2.5, marker_size=7)
        apply_chart_defaults(fig_reg, 'Monthly New Patient Registrations')
        st.plotly_chart(fig_reg, use_container_width=True)

    st.markdown("---")

    # ---- Overdue billing table ----
    st.markdown('<p class="section-title">Patients with Overdue Pending Bills (>30 days)</p>',
                unsafe_allow_html=True)
    if df_overdue is not None and not df_overdue.empty:
        display_overdue = df_overdue[[
            'patient_name', 'phone', 'bill_date',
            'days_overdue', 'amount_due', 'department',
            'doctor_name', 'overdue_priority'
        ]].copy()
        display_overdue.columns = [
            'Patient', 'Phone', 'Bill Date', 'Days Overdue',
            'Amount (PKR)', 'Department', 'Doctor', 'Priority'
        ]
        display_overdue['Amount (PKR)'] = display_overdue['Amount (PKR)'].apply(
            lambda x: f"{x:,.2f}"
        )
        display_overdue['Bill Date'] = display_overdue['Bill Date'].astype(str)

        def highlight_overdue(row):
            if row['Priority'] == 'Critical':
                return ['background-color: #FEE2E2;'] * len(row)
            elif row['Priority'] == 'High':
                return ['background-color: #FEF3C7;'] * len(row)
            return [''] * len(row)

        st.dataframe(
            display_overdue.style.apply(highlight_overdue, axis=1),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.success("No overdue bills found — all pending bills are under 30 days old.")


# ===========================================================================
# PAGE: Department Analysis
# ===========================================================================
elif page == "Department Analysis":
    page_header("Department Analysis", "Revenue, costs, and appointment volumes by department")

    with st.spinner("Loading department data ..."):
        df_dept = cached_dept_revenue()
        df_heat = cached_heatmap()

    col1, col2 = st.columns(2)

    # ---- Revenue share pie ----
    with col1:
        st.markdown('<p class="section-title">Revenue Share by Department</p>',
                    unsafe_allow_html=True)
        if not warn_empty(df_dept, "Department Revenue"):
            fig_pie = px.pie(
                df_dept,
                names='department',
                values='total_revenue',
                color_discrete_sequence=CARD_COLORS,
                hole=0.4,
            )
            fig_pie.update_traces(
                textinfo='label+percent',
                hovertemplate='%{label}<br>PKR %{value:,.0f}<br>%{percent}<extra></extra>',
            )
            apply_chart_defaults(fig_pie)
            st.plotly_chart(fig_pie, use_container_width=True)

    # ---- Avg cost breakdown grouped bar ----
    with col2:
        st.markdown('<p class="section-title">Avg Costs per Department</p>',
                    unsafe_allow_html=True)
        if not warn_empty(df_dept, "Avg Dept Costs"):
            fig_cost = go.Figure()
            fig_cost.add_bar(
                name='Consultation',
                x=df_dept['department'],
                y=df_dept['consultation_revenue'] / df_dept['total_bills'],
                marker_color=PRIMARY,
            )
            fig_cost.add_bar(
                name='Medication',
                x=df_dept['department'],
                y=df_dept['medication_revenue'] / df_dept['total_bills'],
                marker_color=ACCENT,
            )
            fig_cost.add_bar(
                name='Lab',
                x=df_dept['department'],
                y=df_dept['lab_revenue'] / df_dept['total_bills'],
                marker_color=SECONDARY,
            )
            fig_cost.update_layout(barmode='group')
            apply_chart_defaults(fig_cost, 'Average Cost Components per Bill (PKR)')
            fig_cost.update_yaxes(tickprefix='PKR ')
            st.plotly_chart(fig_cost, use_container_width=True)

    st.markdown("---")

    # ---- Appointment heatmap ----
    st.markdown('<p class="section-title">Appointment Volume Heatmap (Department × Month)</p>',
                unsafe_allow_html=True)
    if not warn_empty(df_heat, "Appointment Heatmap"):
        pivot = df_heat.pivot_table(
            index='department',
            columns='month_label',
            values='appointment_count',
            fill_value=0,
        )
        # Sort columns chronologically
        try:
            pivot = pivot[df_heat.sort_values('month_date')['month_label'].unique()]
        except Exception:
            pass

        fig_heat = px.imshow(
            pivot,
            color_continuous_scale=[[0, '#F0FDF4'], [0.5, SECONDARY], [1, PRIMARY]],
            aspect='auto',
            text_auto=True,
            labels={'color': 'Appointments'},
        )
        fig_heat.update_coloraxes(colorbar_title='Appointments')
        apply_chart_defaults(fig_heat, 'Monthly Appointment Volume by Department')
        fig_heat.update_layout(
            xaxis_tickangle=-45,
            margin=dict(l=150, t=50, b=80, r=40),
        )
        st.plotly_chart(fig_heat, use_container_width=True)

    st.markdown("---")

    # ---- Department revenue table ----
    st.markdown('<p class="section-title">Department Revenue Summary</p>',
                unsafe_allow_html=True)
    if not warn_empty(df_dept, "Dept Revenue Table"):
        disp = df_dept[['department', 'total_appointments', 'total_bills',
                         'total_revenue', 'avg_bill', 'revenue_share_pct']].copy()
        disp.columns = ['Department', 'Appointments', 'Bills',
                         'Total Revenue (PKR)', 'Avg Bill (PKR)', 'Share (%)']
        for c in ['Total Revenue (PKR)', 'Avg Bill (PKR)']:
            disp[c] = disp[c].apply(lambda x: f"{x:,.2f}")
        st.dataframe(disp, use_container_width=True, hide_index=True)


# ===========================================================================
# PAGE: Billing & Finance
# ===========================================================================
elif page == "Billing & Finance":
    page_header("Billing & Finance", "Revenue performance, payment methods, and financial health")

    with st.spinner("Loading billing data ..."):
        df_rev = cached_monthly_revenue()
        df_status = cached_billing_status()
        df_appt_status = cached_appt_status()
        kpis = cached_kpis()

    # ---- 3 Finance KPI cards ----
    paid_row = df_status[df_status['payment_status'] == 'paid'] if not df_status.empty else pd.DataFrame()
    pending_row = df_status[df_status['payment_status'] == 'pending'] if not df_status.empty else pd.DataFrame()

    total_billed = df_status['total_amount'].sum() if not df_status.empty else 0
    total_collected = paid_row['total_amount'].values[0] if not paid_row.empty else 0
    total_pending = pending_row['total_amount'].values[0] if not pending_row.empty else 0

    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("Total Billed (All-time)", f"PKR {total_billed:,.0f}")
    with c2:
        st.metric("Total Collected (Paid)", f"PKR {total_collected:,.0f}",
                  delta=f"{100*total_collected/total_billed:.1f}% collection rate" if total_billed > 0 else None)
    with c3:
        st.metric("Total Pending", f"PKR {total_pending:,.0f}",
                  delta=f"-{100*total_pending/total_billed:.1f}% uncollected" if total_billed > 0 else None,
                  delta_color="inverse")

    st.markdown("---")

    col1, col2 = st.columns(2)

    # ---- Monthly revenue stacked by status ----
    with col1:
        st.markdown('<p class="section-title">Monthly Revenue by Component</p>',
                    unsafe_allow_html=True)
        if not warn_empty(df_rev, "Monthly Revenue"):
            fig_stacked = go.Figure()
            fig_stacked.add_bar(
                name='Consultation',
                x=df_rev['month_label'],
                y=df_rev['consultation_revenue'],
                marker_color=PRIMARY,
            )
            fig_stacked.add_bar(
                name='Medication',
                x=df_rev['month_label'],
                y=df_rev['medication_revenue'],
                marker_color=ACCENT,
            )
            fig_stacked.add_bar(
                name='Lab',
                x=df_rev['month_label'],
                y=df_rev['lab_revenue'],
                marker_color=SECONDARY,
            )
            fig_stacked.update_layout(barmode='stack')
            apply_chart_defaults(fig_stacked, 'Revenue by Component (PKR)')
            fig_stacked.update_layout(xaxis_tickangle=-35)
            fig_stacked.update_yaxes(tickprefix='PKR ', tickformat=',.0f')
            st.plotly_chart(fig_stacked, use_container_width=True)

    # ---- Funnel chart ----
    with col2:
        st.markdown('<p class="section-title">Patient Journey Conversion Funnel</p>',
                    unsafe_allow_html=True)
        if not warn_empty(df_appt_status, "Appointment Funnel") and not df_status.empty:
            total_appts = df_appt_status['count'].sum()
            completed_appts = df_appt_status.loc[
                df_appt_status['status'] == 'completed', 'count'
            ].sum() if not df_appt_status.empty else 0
            total_bills_count = df_status['bill_count'].sum()
            paid_count = paid_row['bill_count'].values[0] if not paid_row.empty else 0

            fig_funnel = go.Figure(go.Funnel(
                y=['Total Appointments', 'Completed', 'Billed', 'Paid'],
                x=[total_appts, completed_appts, total_bills_count, paid_count],
                textinfo='value+percent initial',
                marker_color=[PRIMARY, SECONDARY, ACCENT, '#2E86AB'],
                connector={'line': {'color': '#E5E7EB', 'width': 2}},
            ))
            apply_chart_defaults(fig_funnel, 'Appointments → Paid Conversion')
            fig_funnel.update_layout(margin=dict(l=160, t=50, b=40, r=40))
            st.plotly_chart(fig_funnel, use_container_width=True)

    st.markdown("---")

    # ---- Bill amount distribution over time scatter ----
    st.markdown('<p class="section-title">Bill Amount Distribution Over Time</p>',
                unsafe_allow_html=True)
    try:
        from python.db.connection import get_engine
        import pandas as pd
        from sqlalchemy import text as sqltext
        engine = get_engine()
        with engine.connect() as conn:
            df_scatter_bills = pd.read_sql_query(sqltext("""
                SELECT b.billed_at, b.total_amount, b.payment_status,
                       dep.name AS department
                FROM billing b
                JOIN appointments a  ON a.appointment_id  = b.appointment_id
                JOIN departments dep ON dep.department_id = a.department_id
                WHERE b.payment_status != 'waived'
            """), conn)

        if not df_scatter_bills.empty:
            df_scatter_bills['billed_at'] = pd.to_datetime(df_scatter_bills['billed_at'])
            fig_scatter_bills = px.scatter(
                df_scatter_bills,
                x='billed_at',
                y='total_amount',
                color='department',
                symbol='payment_status',
                opacity=0.65,
                color_discrete_sequence=CARD_COLORS,
                labels={'billed_at': 'Bill Date', 'total_amount': 'Amount (PKR)',
                        'department': 'Department'},
            )
            apply_chart_defaults(fig_scatter_bills, 'Bill Amounts Over Time')
            fig_scatter_bills.update_yaxes(tickprefix='PKR ', tickformat=',.0f')
            st.plotly_chart(fig_scatter_bills, use_container_width=True)
    except Exception as e:
        st.warning(f"Could not load bill distribution: {e}")


# ===========================================================================
# PAGE: Medications & Inventory
# ===========================================================================
elif page == "Medications & Inventory":
    page_header("Medications & Inventory", "Prescription trends, drug revenue, and stock levels")

    with st.spinner("Loading medication data ..."):
        df_meds = cached_medications()
        df_inv = cached_inventory()

    col1, col2 = st.columns(2)

    # ---- Top 10 prescribed medications horizontal bar ----
    with col1:
        st.markdown('<p class="section-title">Top 10 Most Prescribed Medications</p>',
                    unsafe_allow_html=True)
        if not warn_empty(df_meds, "Top Medications"):
            fig_meds = px.bar(
                df_meds.sort_values('total_quantity_dispensed'),
                x='total_quantity_dispensed',
                y='medication_name',
                orientation='h',
                color='total_quantity_dispensed',
                color_continuous_scale=[[0, SECONDARY], [1, PRIMARY]],
                text='total_quantity_dispensed',
                labels={'total_quantity_dispensed': 'Units Dispensed',
                        'medication_name': ''},
            )
            fig_meds.update_traces(textposition='outside')
            fig_meds.update_coloraxes(showscale=False)
            apply_chart_defaults(fig_meds)
            fig_meds.update_layout(margin=dict(l=180, t=20, b=30, r=80))
            st.plotly_chart(fig_meds, use_container_width=True)

    # ---- Revenue by medication category ----
    with col2:
        st.markdown('<p class="section-title">Revenue by Medication Category</p>',
                    unsafe_allow_html=True)
        if not warn_empty(df_meds, "Medication Revenue"):
            cat_rev = (
                df_meds.groupby('category')['estimated_revenue']
                .sum()
                .reset_index()
                .sort_values('estimated_revenue', ascending=False)
            )
            fig_cat = px.bar(
                cat_rev,
                x='category',
                y='estimated_revenue',
                color='category',
                color_discrete_sequence=CARD_COLORS,
                text=cat_rev['estimated_revenue'].apply(lambda x: f"PKR {x:,.0f}"),
                labels={'category': 'Category', 'estimated_revenue': 'Revenue (PKR)'},
            )
            fig_cat.update_traces(textposition='outside', showlegend=False)
            apply_chart_defaults(fig_cat, 'Estimated Revenue by Drug Category (PKR)')
            fig_cat.update_yaxes(tickprefix='PKR ', tickformat=',.0f')
            st.plotly_chart(fig_cat, use_container_width=True)

    st.markdown("---")

    # ---- Low stock gauge ----
    if not df_inv.empty:
        low_stock_count = int(df_inv['is_low_stock'].sum())
        total_meds = len(df_inv)

        col_gauge, col_info = st.columns([1, 2])

        with col_gauge:
            st.markdown('<p class="section-title">Low Stock Alert</p>',
                        unsafe_allow_html=True)
            fig_gauge = go.Figure(go.Indicator(
                mode="gauge+number+delta",
                value=low_stock_count,
                delta={'reference': 3, 'increasing': {'color': DANGER}},
                title={'text': "Medications Below Reorder Level",
                       'font': {'size': 13, 'color': '#374151'}},
                gauge={
                    'axis': {'range': [0, total_meds], 'tickwidth': 1},
                    'bar': {'color': DANGER if low_stock_count > 5 else ACCENT},
                    'bgcolor': 'white',
                    'steps': [
                        {'range': [0, 3],  'color': '#D1FAE5'},
                        {'range': [3, 7],  'color': '#FEF3C7'},
                        {'range': [7, total_meds], 'color': '#FEE2E2'},
                    ],
                    'threshold': {
                        'line': {'color': DANGER, 'width': 3},
                        'thickness': 0.8,
                        'value': 7,
                    },
                },
                number={'font': {'color': DANGER if low_stock_count > 5 else ACCENT,
                                 'size': 48}},
            ))
            apply_chart_defaults(fig_gauge)
            fig_gauge.update_layout(height=300, margin=dict(t=60, b=20, l=20, r=20))
            st.plotly_chart(fig_gauge, use_container_width=True)

        with col_info:
            st.markdown('<p class="section-title">Inventory Status Table</p>',
                        unsafe_allow_html=True)
            disp_inv = df_inv[[
                'medication_name', 'category', 'stock_quantity',
                'reorder_level', 'supplier_name', 'is_low_stock'
            ]].copy()
            disp_inv.columns = [
                'Medication', 'Category', 'Stock Qty',
                'Reorder Level', 'Supplier', 'Low Stock'
            ]

            def highlight_inv(row):
                if row['Low Stock']:
                    return ['background-color: #FEE2E2; color: #991B1B;'] * len(row)
                return [''] * len(row)

            st.dataframe(
                disp_inv.style.apply(highlight_inv, axis=1),
                use_container_width=True,
                hide_index=True,
                height=280,
            )
    else:
        st.warning("No inventory data available.")
