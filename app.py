"""
HAIOS – Human AI Operating System
Main Streamlit dashboard entry point.

Run with:  streamlit run app.py
"""

import logging
import html as _html
from collections import Counter
import pandas as pd
import streamlit as st
from datetime import datetime

import config
import database as db
import analytics
import charts
import telemetry_daemon
import validation

# ─── Logging Setup ────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s – %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# ─── Page Config ─────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="HAIOS – Human AI Operating System",
    page_icon="🖥️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS ──────────────────────────────────────────────────────────────

st.markdown("""
<style>
/* ── Fonts & Base ── */
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@300;400;500;700&family=Inter:wght@300;400;500;600&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

/* ── Global Background ── */
.stApp {
    background-color: #090d16;
    color: #e6edf3;
}

/* ── Sidebar ── */
section[data-testid="stSidebar"] {
    background-color: #040711 !important;
    border-right: 1px solid #1d2331;
}
section[data-testid="stSidebar"] .stMarkdown p,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] .stSelectbox label {
    color: #8b949e !important;
    font-size: 0.78rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
}

/* ── Metric Cards ── */
.metric-card {
    background: #101520;
    border: 1px solid #1d2331;
    border-radius: 8px;
    padding: 16px 20px;
    margin-bottom: 10px;
    position: relative;
    overflow: hidden;
}
.metric-card::before {
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 2px;
    background: var(--accent, #58a6ff);
}
.metric-card .label {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.65rem;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: #8b949e;
    margin-bottom: 4px;
}
.metric-card .value {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.9rem;
    font-weight: 700;
    color: var(--accent, #58a6ff);
    line-height: 1.1;
}
.metric-card .sub {
    font-size: 0.7rem;
    color: #6e7681;
    margin-top: 4px;
}

/* ── Section Headers ── */
.section-header {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.65rem;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: #58a6ff;
    border-bottom: 1px solid #1d2331;
    padding-bottom: 6px;
    margin-bottom: 14px;
    margin-top: 24px;
}

/* ── OS Header Banner ── */
.os-header {
    background: linear-gradient(135deg, #040711 0%, #090d16 50%, #040711 100%);
    border: 1px solid #1d2331;
    border-radius: 8px;
    padding: 16px 24px;
    margin-bottom: 20px;
    display: flex;
    align-items: center;
    justify-content: space-between;
}
.os-title {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.4rem;
    font-weight: 700;
    color: #58a6ff;
    letter-spacing: 0.05em;
}
.os-subtitle {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.65rem;
    color: #6e7681;
    letter-spacing: 0.12em;
}
.os-uptime {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.75rem;
    color: #8b949e;
    text-align: right;
}

/* ── Status Badge ── */
.status-badge {
    display: inline-block;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.65rem;
    letter-spacing: 0.1em;
    padding: 2px 10px;
    border-radius: 12px;
    font-weight: 700;
}

/* ── Process List ── */
.process-row {
    background: #101520;
    border: 1px solid #1d2331;
    border-radius: 6px;
    padding: 10px 14px;
    margin-bottom: 6px;
    display: flex;
    align-items: center;
    justify-content: space-between;
}
.process-title {
    font-size: 0.85rem;
    color: #e6edf3;
    font-weight: 500;
}
.process-meta {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.7rem;
    color: #6e7681;
}
.process-pct {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.85rem;
    font-weight: 700;
    color: #58a6ff;
    min-width: 48px;
    text-align: right;
}

/* ── BG Process Row ── */
.bg-row {
    background: #101520;
    border: 1px solid #1d2331;
    border-left: 3px solid #f0883e;
    border-radius: 6px;
    padding: 10px 14px;
    margin-bottom: 6px;
}

/* ── Memory Leak Row ── */
.leak-row {
    background: #101520;
    border: 1px solid #1d2331;
    border-left: 3px solid #bc8cff;
    border-radius: 6px;
    padding: 10px 14px;
    margin-bottom: 6px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.8rem;
    color: #e6edf3;
}

/* ── Inputs ── */
.stTextInput > div > div > input,
.stTextArea > div > div > textarea,
.stSelectbox > div > div {
    background-color: #101520 !important;
    border: 1px solid #1d2331 !important;
    border-radius: 6px !important;
    color: #e6edf3 !important;
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.85rem !important;
}
.stTextInput > div > div > input:focus,
.stTextArea > div > div > textarea:focus {
    border-color: #58a6ff !important;
    box-shadow: 0 0 0 2px rgba(88,166,255,0.15) !important;
}

/* ── Buttons ── */
.stButton > button {
    background-color: #182235 !important;
    color: #e6edf3 !important;
    border: 1px solid #28354f !important;
    border-radius: 6px !important;
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.75rem !important;
    letter-spacing: 0.05em !important;
    padding: 6px 16px !important;
    transition: all 0.15s ease !important;
}
.stButton > button:hover {
    background-color: #28354f !important;
    border-color: #58a6ff !important;
    color: #58a6ff !important;
}

/* ── Dividers ── */
hr {
    border-color: #1d2331 !important;
    margin: 20px 0 !important;
}

/* ── Scrollbar ── */
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: #090d16; }
::-webkit-scrollbar-thumb { background: #1d2331; border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: #58a6ff; }

/* ── Tab headers with generous spacing ── */
.stTabs {
    margin-top: 20px !important;
    margin-bottom: 26px !important;
}
.stTabs [data-baseweb="tab-list"] {
    background-color: #0c101a !important;
    border: 1px solid #1e2638 !important;
    border-radius: 10px !important;
    gap: 16px !important;              /* Spacious gap between options */
    padding: 8px 12px !important;      /* Comfortable inner container padding */
    display: flex !important;
    align-items: center !important;
    box-shadow: 0 4px 18px rgba(0, 0, 0, 0.3) !important;
}
.stTabs [data-baseweb="tab"] {
    background-color: transparent !important;
    color: #8b949e !important;
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.82rem !important;
    font-weight: 500 !important;
    padding: 10px 22px !important;     /* Generous button padding */
    border-radius: 7px !important;
    border: 1px solid transparent !important;
    transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1) !important;
    white-space: nowrap !important;
    letter-spacing: 0.04em !important;
}
.stTabs [data-baseweb="tab"]:hover {
    background-color: #162033 !important;
    color: #58a6ff !important;
    border-color: #2b3952 !important;
}
.stTabs [aria-selected="true"] {
    background-color: #172338 !important;
    color: #58a6ff !important;
    font-weight: 700 !important;
    border: 1px solid #3b82f6 !important;
    box-shadow: 0 0 12px rgba(59, 130, 246, 0.22) !important;
}
.stTabs [data-baseweb="tab-highlight"] {
    background-color: #58a6ff !important;
    height: 2px !important;
}
.stTabs [data-baseweb="tab-border"] {
    display: none !important;
}

/* ── Forms ── */
[data-testid="stForm"] {
    border: none !important;
    padding: 0 !important;
    background: transparent !important;
}

/* ── Expander ── */
.streamlit-expanderHeader {
    background-color: #101520 !important;
    color: #e6edf3 !important;
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.8rem !important;
    border: 1px solid #1d2331 !important;
    border-radius: 6px !important;
}

/* ── Progress bar ── */
.stProgress > div > div {
    background-color: #1d2331 !important;
}
</style>
""", unsafe_allow_html=True)


# ─── Init DB ──────────────────────────────────────────────────────────────────

db.init_db()


# ─── Page Routing (Home <-> Dashboard) ───────────────────────────────────────

if "page" not in st.session_state:
    st.session_state["page"] = st.query_params.get("page", "home")


def navigate_to(target: str) -> None:
    st.session_state["page"] = target
    st.query_params["page"] = target
    st.rerun()


def start_all_services() -> None:
    """Start background telemetry, keyboard hook, and reminder dispatcher."""
    telemetry_daemon.start_telemetry_daemon()
    st.session_state["services_running"] = True
    st.rerun()


def stop_all_services() -> None:
    """Stop all background dashboard services and keyboard hook."""
    telemetry_daemon.stop_telemetry_daemon()
    st.session_state["services_running"] = False
    st.rerun()


services_active = telemetry_daemon.is_running()
st.session_state["services_running"] = services_active
current_page = st.session_state["page"]


# ─── Helpers ─────────────────────────────────────────────────────────────────

def health_status(value: float) -> tuple[str, str]:
    for threshold, (label, color) in sorted(config.HEALTH_STATUS_MAP.items(), reverse=True):
        if value >= threshold:
            return label, color
    return "FAILING", "#f85149"


def badge_html(text: str, color: str) -> str:
    return (
        f'<span class="status-badge" style="background:{color}22; color:{color}; '
        f'border:1px solid {color}44">{text}</span>'
    )


def priority_color(priority: str) -> str:
    return {
        "Critical": "#f85149",  # Muted Crimson
        "High":     "#f0883e",  # Muted Amber
        "Medium":   "#58a6ff",  # Muted Ice Blue
        "Low":      "#3fb950",  # Muted Emerald Green
    }.get(priority, "#58a6ff")


# ─── Home Page ───────────────────────────────────────────────────────────────

if current_page == "home":
    # Hide sidebar on landing page for a clean full-width website look
    st.markdown(
        """
        <style>
        section[data-testid="stSidebar"] { display: none !important; }
        [data-testid="collapsedControl"] { display: none !important; }
        .home-hero {
            background: linear-gradient(135deg, #040711 0%, #0d1424 55%, #040711 100%);
            border: 1px solid #1e2638;
            border-radius: 12px;
            padding: 44px 40px 36px 40px;
            margin-bottom: 24px;
            position: relative;
            overflow: hidden;
        }
        .home-hero::before {
            content: '';
            position: absolute;
            top: 0; left: 0; right: 0;
            height: 2px;
            background: linear-gradient(90deg, #00ff9f, #58a6ff, #bc8cff);
        }
        .home-badge {
            display: inline-block;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.7rem;
            letter-spacing: 0.14em;
            color: #00ff9f;
            background: rgba(0, 255, 159, 0.08);
            border: 1px solid rgba(0, 255, 159, 0.28);
            border-radius: 20px;
            padding: 4px 14px;
            margin-bottom: 16px;
        }
        .home-title {
            font-family: 'JetBrains Mono', monospace;
            font-size: 2.3rem;
            font-weight: 700;
            color: #e6edf3;
            line-height: 1.2;
            margin-bottom: 12px;
        }
        .home-title span { color: #00ff9f; }
        .home-desc {
            font-size: 1.02rem;
            color: #8b949e;
            line-height: 1.65;
            max-width: 780px;
            margin-bottom: 8px;
        }
        .feature-card {
            background: #101520;
            border: 1px solid #1d2331;
            border-top: 2px solid var(--card-accent, #58a6ff);
            border-radius: 10px;
            padding: 20px 22px;
            height: 100%;
            margin-bottom: 14px;
        }
        .feature-card .fc-title {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.9rem;
            font-weight: 700;
            color: var(--card-accent, #58a6ff);
            margin-bottom: 8px;
        }
        .feature-card .fc-body {
            font-size: 0.86rem;
            color: #9aa4b2;
            line-height: 1.6;
        }
        .map-row {
            background: #101520;
            border: 1px solid #1d2331;
            border-radius: 8px;
            padding: 12px 16px;
            margin-bottom: 8px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 16px;
        }
        .map-os {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.82rem;
            font-weight: 700;
            color: #58a6ff;
            min-width: 170px;
        }
        .map-human {
            font-size: 0.84rem;
            color: #e6edf3;
            flex: 1;
        }
        .map-formula {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.72rem;
            color: #6e7681;
            text-align: right;
        }
        div[data-testid="stButton"] button[kind="primary"] {
            background: linear-gradient(90deg, #00ff9f, #58a6ff) !important;
            color: #040711 !important;
            border: none !important;
            font-family: 'JetBrains Mono', monospace !important;
            font-weight: 700 !important;
            font-size: 0.88rem !important;
            letter-spacing: 0.06em !important;
            padding: 12px 24px !important;
            border-radius: 8px !important;
        }
        div[data-testid="stButton"] button[kind="primary"]:hover {
            opacity: 0.92 !important;
            box-shadow: 0 0 18px rgba(0, 255, 159, 0.35) !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        f"""
        <div class="home-hero">
            <div class="home-badge">⬡ HAIOS · HUMAN AI OPERATING SYSTEM · v{config.APP_VERSION}</div>
            <div class="home-title">Your Mind, Monitored Like an <span>Operating System</span></div>
            <div class="home-desc">
                HAIOS translates your daily tasks, journal reflections, and real-time laptop telemetry
                into OS-style cognitive vitals — helping you spot mental overload, lingering background
                tasks, repeated thought loops, and burnout risk before they crash your focus.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    cta_col1, cta_col2, _ = st.columns([2, 2, 4])
    with cta_col1:
        if st.button("▸ Open Dashboard", key="hero_dashboard_btn", type="primary", use_container_width=True):
            navigate_to("dashboard")

    st.markdown('<div class="section-header">WHAT HAIOS DOES</div>', unsafe_allow_html=True)

    f1, f2 = st.columns(2)
    with f1:
        st.markdown(
            """
            <div class="feature-card" style="--card-accent:#58a6ff">
                <div class="fc-title">⬡ System Overview & Live Telemetry</div>
                <div class="fc-body">
                    Real-time gauges for <b>CPU Usage</b>, <b>RAM Usage</b>, <b>Burnout Risk</b>, and
                    <b>System Health</b>, paired with 30-second hardware telemetry: keyboard activity (KPM),
                    idle detection, active foreground app, and a <b>Top 3 Apps by Screen-Time</b> breakdown.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown(
            """
            <div class="feature-card" style="--card-accent:#bc8cff">
                <div class="fc-title">📓 Journal & Memory Leak Detector</div>
                <div class="fc-body">
                    Capture daily thoughts and blockers with automatic <b>60-minute recurring Windows
                    desktop reminders</b>. An n-gram analyzer scans your entries to surface repeated phrases
                    ("memory leaks") that quietly drain mental bandwidth.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with f2:
        st.markdown(
            """
            <div class="feature-card" style="--card-accent:#00ff9f">
                <div class="fc-title">⚙ Processes & Live Progress Sync</div>
                <div class="fc-body">
                    Manage active tasks like OS processes with priority levels, progress sliders (0–100%),
                    and status notes. Updates in Processes sync automatically to the <b>Top Attention
                    Consumers</b> panel in System Overview, and tasks older than 7 days are flagged as
                    background processes.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown(
            """
            <div class="feature-card" style="--card-accent:#f0883e">
                <div class="fc-title">📈 Analytics & Validation Pipeline</div>
                <div class="fc-body">
                    Explore historical trend lines for all four core vitals, attention-share bar charts,
                    CPU vs. RAM correlation scatter plots, raw SQLite snapshots, and a built-in
                    <code>psutil</code> ground-truth validation pipeline.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown('<div class="section-header">OS-TO-HUMAN METRIC MAPPING</div>', unsafe_allow_html=True)

    mappings = [
        ("CPU USAGE", "Attention Load", "Smoothed psutil CPU telemetry (5m refresh)"),
        ("RAM USAGE", "Cognitive Load", "Live psutil memory load (1h refresh)"),
        ("BACKGROUND PROCS", "Lingering Concerns", f"Active tasks pending ≥ {config.BACKGROUND_DAYS_THRESHOLD} days"),
        ("MEMORY LEAKS", "Repeated Thoughts", "3–5 word phrases repeated across journal entries"),
        ("BURNOUT RISK", "Crash Probability", "Weighted blend of CPU + RAM + Background Procs + Leaks"),
        ("SYSTEM HEALTH", "Mental Efficiency", "100 − Burnout Risk − Fragmentation Penalty"),
    ]
    for os_name, human_eq, formula in mappings:
        st.markdown(
            f'<div class="map-row">'
            f'<div class="map-os">{os_name}</div>'
            f'<div class="map-human">{human_eq}</div>'
            f'<div class="map-formula">{formula}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)
    _, bottom_cta, _ = st.columns([3, 2, 3])
    with bottom_cta:
        if st.button("▸ Go to Dashboard", key="bottom_dashboard_btn", type="primary", use_container_width=True):
            navigate_to("dashboard")

    st.stop()


# ─── Sidebar ─────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown(
        '<div style="font-family:JetBrains Mono,monospace;font-size:1.1rem;'
        'font-weight:700;color:#00ff9f;letter-spacing:0.05em;padding:8px 0 8px">⬡ HAIOS v1.0</div>',
        unsafe_allow_html=True,
    )
    if st.button("⌂ Back to Home", key="sidebar_home_btn", use_container_width=True):
        navigate_to("home")

    st.markdown('<div class="section-header">▸ Service Control</div>', unsafe_allow_html=True)
    svc_color = "#3fb950" if services_active else "#f85149"
    svc_label = "● RUNNING" if services_active else "○ STOPPED"
    st.markdown(
        f'<div style="font-family:JetBrains Mono,monospace;font-size:0.72rem;color:{svc_color};'
        f'background:#101520;border:1px solid #1d2331;border-left:3px solid {svc_color};'
        f'border-radius:6px;padding:7px 10px;margin-bottom:8px">{svc_label}</div>',
        unsafe_allow_html=True,
    )
    sc_start, sc_stop = st.columns(2)
    with sc_start:
        if st.button("▶ Start", key="sidebar_start_btn", disabled=services_active, use_container_width=True):
            start_all_services()
    with sc_stop:
        if st.button("■ Stop", key="sidebar_stop_btn", disabled=not services_active, use_container_width=True):
            stop_all_services()

    st.markdown('<div class="section-header">▸ Input New Task</div>', unsafe_allow_html=True)
    with st.form("new_task_form", clear_on_submit=True):
        task_title = st.text_input("Task title", placeholder="enter", label_visibility="collapsed")
        task_priority = st.selectbox("Priority", ["Critical", "High", "Medium", "Low"], index=2)
        submit_task = st.form_submit_button("⊕ Add Task", use_container_width=True)

    if submit_task:
        if task_title.strip():
            db.add_task(task_title.strip(), task_priority)
            st.success(f"Task scheduled: {task_title[:30]}")
            st.rerun()
        else:
            st.warning("Task title cannot be empty.")

    st.markdown("---")

    st.markdown('<div class="section-header">▸ Journal Entry</div>', unsafe_allow_html=True)
    with st.form("new_journal_form", clear_on_submit=True):
        journal_text = st.text_area(
            "Write your thoughts",
            placeholder="What's on your mind today? Any concerns, goals, blockers…",
            height=120,
            label_visibility="collapsed",
        )
        submit_journal = st.form_submit_button("⊕ Save Journal Entry", use_container_width=True)

    if submit_journal:
        if journal_text.strip():
            db.add_journal_entry(journal_text.strip())
            st.success("Entry logged! ⏰ 60-min recurring check-in reminder activated.")
            st.rerun()
        else:
            st.warning("Journal entry is empty.")

    st.markdown("---")

    st.markdown('<div class="section-header">▸ Notification Agent</div>', unsafe_allow_html=True)
    notifs = db.get_all_notifications(limit=5)
    if notifs:
        for n in notifs:
            level_color = {
                "critical": "#ff0055",
                "warning":  "#ff6b35",
                "info":     "#58a6ff",
            }.get(n["level"], "#8b949e")
            # Format display time
            time_str = n["timestamp"][11:19] if len(n["timestamp"]) >= 19 else n["timestamp"]
            st.markdown(
                f'<div style="font-size:0.72rem;padding:6px 8px;border-radius:4px;'
                f'background:#161b22;border-left:3px solid {level_color};margin-bottom:6px;line-height:1.3">'
                f'<div style="color:#6e7681;font-family:JetBrains Mono,monospace;font-size:0.6rem;margin-bottom:2px">{time_str}</div>'
                f'<div style="color:#e6edf3">{n["message"]}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        if st.button("Clear Feed", use_container_width=True):
            db.mark_all_notifications_read()
            st.rerun()
    else:
        st.markdown(
            '<div style="font-size:0.7rem;color:#6e7681;font-family:JetBrains Mono,monospace;'
            'text-align:center;padding:12px">No notifications log</div>',
            unsafe_allow_html=True,
        )

    st.markdown("---")

    st.markdown('<div class="section-header">▸ System</div>', unsafe_allow_html=True)
    if st.button("⟳ Force Refresh All Metrics", use_container_width=True):
        db.clear_metrics_cache()
        st.rerun()

    st.markdown(
        f'<div style="font-size:0.65rem;color:#6e7681;margin-top:16px;font-family:JetBrains Mono,monospace;">'
        f'HAIOS/{config.APP_VERSION}<br>DB: {config.DB_PATH}</div>',
        unsafe_allow_html=True,
    )


# ─── Compute Snapshot ────────────────────────────────────────────────────────

snapshot      = analytics.compute_snapshot(persist=services_active)
cpu           = snapshot["cpu_usage"]
ram           = snapshot["ram_usage"]
burnout       = snapshot["burnout_risk"]
health        = snapshot["system_health"]
active_tasks  = snapshot["active_tasks"]
bg_procs      = snapshot["background_processes"]
mem_leaks     = snapshot["memory_leaks"]
consumers     = snapshot["attention_consumers"]
history       = db.get_metrics_history(config.CHART_HISTORY_LIMIT)
history_df    = pd.DataFrame(history) if history else pd.DataFrame()
if not history_df.empty:
    history_df["timestamp"] = pd.to_datetime(history_df["timestamp"])

h_label, h_color = health_status(health)
now_str = datetime.now().strftime("%Y-%m-%d  %H:%M:%S")


# ─── OS Header ───────────────────────────────────────────────────────────────

header_html = f"""
<!DOCTYPE html>
<html>
<head>
<style>
    @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;700&family=Inter:wght@400;500;600&display=swap');
    body {{
        margin: 0;
        padding: 0;
        background-color: transparent;
        overflow: hidden;
        font-family: 'Inter', sans-serif;
        color: #e6edf3;
    }}
    .os-header {{
        background: linear-gradient(135deg, #010409 0%, #0d1117 50%, #010409 100%);
        border: 1px solid #21262d;
        border-radius: 8px;
        padding: 16px 24px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        box-sizing: border-box;
        height: 80px;
    }}
    .os-title {{
        font-family: 'JetBrains Mono', monospace;
        font-size: 1.4rem;
        font-weight: 700;
        color: #00ff9f;
        letter-spacing: 0.05em;
        line-height: 1.1;
    }}
    .os-subtitle {{
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.65rem;
        color: #6e7681;
        letter-spacing: 0.12em;
        margin-top: 2px;
    }}
    .os-uptime {{
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.75rem;
        color: #8b949e;
        text-align: right;
    }}
    .status-badge {{
        display: inline-block;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.65rem;
        letter-spacing: 0.1em;
        padding: 2px 10px;
        border-radius: 12px;
        font-weight: 700;
    }}
</style>
</head>
<body>
<div class="os-header">
    <div>
        <div class="os-title">⬡ HAIOS</div>
        <div class="os-subtitle">HUMAN AI OPERATING SYSTEM  ·  v{config.APP_VERSION}</div>
    </div>
    <div style="display: flex; gap: 32px; align-items: center;">
        <div class="os-uptime">
            <div style="font-size:0.65rem;color:#6e7681;margin-bottom:4px">SYSTEM CLOCK</div>
            <div id="live-clock" style="color:#e6edf3; font-weight: 500;">--:--:--</div>
        </div>
        <div class="os-uptime">
            <div style="font-size:0.65rem;color:#6e7681;margin-bottom:4px">SYSTEM HEALTH</div>
            <div style="margin-top:4px">
                {badge_html(h_label, h_color)}
            </div>
        </div>
    </div>
</div>
<script>
    function updateClock() {{
        const now = new Date();
        const year = now.getFullYear();
        const month = String(now.getMonth() + 1).padStart(2, '0');
        const day = String(now.getDate()).padStart(2, '0');
        const hours = String(now.getHours()).padStart(2, '0');
        const minutes = String(now.getMinutes()).padStart(2, '0');
        const seconds = String(now.getSeconds()).padStart(2, '0');
        document.getElementById('live-clock').innerText = year + "-" + month + "-" + day + "  " + hours + ":" + minutes + ":" + seconds;
    }}
    setInterval(updateClock, 1000);
    updateClock();
</script>
</body>
</html>
"""

st.components.v1.html(header_html, height=85)


# ─── Service Control Bar ─────────────────────────────────────────────────────

ctrl_status, ctrl_start, ctrl_stop = st.columns([6, 1.5, 1.5], vertical_alignment="center")
with ctrl_status:
    if services_active:
        st.markdown(
            '<div style="background:#101520;border:1px solid #1d2331;border-left:3px solid #3fb950;'
            'border-radius:6px;padding:8px 14px;font-family:JetBrains Mono,monospace;font-size:0.75rem;color:#3fb950">'
            '● SERVICES ACTIVE — Telemetry daemon, keyboard hook & 60-min reminders running</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<div style="background:#101520;border:1px solid #1d2331;border-left:3px solid #f85149;'
            'border-radius:6px;padding:8px 14px;font-family:JetBrains Mono,monospace;font-size:0.75rem;color:#f85149">'
            '○ SERVICES STOPPED — Click Start to activate telemetry, keyboard tracking & reminders</div>',
            unsafe_allow_html=True,
        )
with ctrl_start:
    if st.button("▶ Start", key="top_start_btn", disabled=services_active, use_container_width=True):
        start_all_services()
with ctrl_stop:
    if st.button("■ Stop", key="top_stop_btn", disabled=not services_active, use_container_width=True):
        stop_all_services()


# ─── Tabs ─────────────────────────────────────────────────────────────────────

tab_overview, tab_processes, tab_journal, tab_analytics = st.tabs([
    "⬡  System Overview",
    "⚙  Processes",
    "📓  Journal",
    "📈  Analytics",
])


with tab_overview:

    def stat_card(col, label, value, accent, sub=""):
        col.markdown(
            f'<div class="metric-card" style="--accent:{accent}">'
            f'<div class="label">{label}</div>'
            f'<div class="value">{value}</div>'
            f'<div class="sub">{sub}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

    # ── Gauge Row ──
    st.markdown('<div class="section-header">CORE VITALS</div>', unsafe_allow_html=True)
    col1, col2, col3, col4 = st.columns(4)

    cpu_mins_left = snapshot.get("cpu_mins_left", 5)
    ram_mins_left = snapshot.get("ram_mins_left", 60)
    burnout_mins_left = snapshot.get("burnout_mins_left", 5)
    health_mins_left = snapshot.get("health_mins_left", 5)

    with col1:
        st.plotly_chart(
            charts.gauge_chart(cpu, f"CPU USAGE — {cpu}%", charts.ACCENT_BLUE, invert=True),
            use_container_width=True, config={"displayModeBar": False},
        )
        st.markdown(
            f'<div style="text-align:center;font-size:0.68rem;color:#8b949e;font-family:JetBrains Mono,monospace;margin-top:-14px">'
            f'⏱ Refreshes every 5m · Next in ~{cpu_mins_left}m</div>',
            unsafe_allow_html=True,
        )

    with col2:
        st.plotly_chart(
            charts.gauge_chart(ram, f"RAM USAGE — {ram}%", charts.ACCENT_GREEN, invert=True),
            use_container_width=True, config={"displayModeBar": False},
        )
        st.markdown(
            f'<div style="text-align:center;font-size:0.68rem;color:#8b949e;font-family:JetBrains Mono,monospace;margin-top:-14px">'
            f'⏱ Refreshes every 1h · Next in ~{ram_mins_left}m</div>',
            unsafe_allow_html=True,
        )

    with col3:
        st.plotly_chart(
            charts.gauge_chart(burnout, "BURNOUT RISK — Crash Probability", charts.ACCENT_RED, invert=True),
            use_container_width=True, config={"displayModeBar": False},
        )
        st.markdown(
            f'<div style="text-align:center;font-size:0.68rem;color:#8b949e;font-family:JetBrains Mono,monospace;margin-top:-14px">'
            f'⏱ Refreshes every 5m · Next in ~{burnout_mins_left}m</div>',
            unsafe_allow_html=True,
        )

    with col4:
        st.plotly_chart(
            charts.gauge_chart(health, "SYSTEM HEALTH — Mental Efficiency", charts.ACCENT_YELLOW, invert=False),
            use_container_width=True, config={"displayModeBar": False},
        )
        st.markdown(
            f'<div style="text-align:center;font-size:0.68rem;color:#8b949e;font-family:JetBrains Mono,monospace;margin-top:-14px">'
            f'⏱ Refreshes every 5m · Next in ~{health_mins_left}m</div>',
            unsafe_allow_html=True,
        )

    # ── Real-Time Telemetry ──
    st.markdown('<div class="section-header">REAL-TIME LAPTOP TELEMETRY & HARDWARE</div>', unsafe_allow_html=True)
    tc1, tc2, tc3, tc4, tc5 = st.columns(5)

    recent_telemetry = snapshot.get("recent_telemetry", [])
    latest_telemetry = recent_telemetry[0] if recent_telemetry else {"keystrokes": 0, "idle_time": 0.0, "active_app": "Idle"}
    cpu_cores = snapshot.get("cpu_cores", 1)
    ram_used = snapshot.get("ram_used_gb", 0.0)
    ram_total = snapshot.get("ram_total_gb", 0.0)
    total_session_keys = snapshot.get("total_session_keys", 0)

    # 1. System CPU Load
    stat_card(tc1, "System CPU Load", f"{cpu}%", "#58a6ff", f"{cpu_cores} Cores · Refreshes 5m")

    # 2. System Memory (RAM)
    stat_card(tc2, "System Memory", f"{ram}%", "#3fb950", f"{ram_used} / {ram_total} GB · Refreshes 1h")

    # 3. Keyboard activity (KPM)
    # 2 rows × 30s each = 60s window → keys per minute
    kpm = sum(t.get("keystrokes", 0) for t in recent_telemetry[:2])
    last_30s = latest_telemetry.get("keystrokes", 0)
    stat_card(tc3, "Keyboard Activity", f"{kpm} keys/min", "#bc8cff", f"Last 30s: {last_30s} · Total: {total_session_keys}")

    # 4. Idle Status
    idle_s = latest_telemetry.get("idle_time", 0.0)
    idle_status = "ACTIVE" if idle_s < 10.0 else f"IDLE ({round(idle_s/60, 1)}m)"
    stat_card(tc4, "Idle Status", idle_status, "#f85149" if idle_s >= 60.0 else "#58a6ff", f"User idle: {round(idle_s, 1)}s")

    # 5. Active App / App Usage Duration
    active_app = latest_telemetry.get("active_app", "Idle")
    app_logs = sum(1 for t in recent_telemetry[:120] if t.get("active_app") == active_app)
    app_duration_mins = round((app_logs * 30) / 60, 1)
    stat_card(tc5, "Foreground Application", active_app, "#f0883e", f"Active on screen (~{app_duration_mins}m)")

    # ── Top 3 Apps by Screen-Time dropdown (shown below the 5-col row) ──
    app_counts = Counter(
        t.get("active_app", "Unknown")
        for t in recent_telemetry
        if t.get("active_app") not in ("", None, "Idle", "Unknown")
    )
    top3_apps = app_counts.most_common(3)
    total_app_logs = sum(app_counts.values()) or 1   # avoid div-by-zero

    if top3_apps:
        with st.expander("📊 Top 3 Apps by Screen-Time", expanded=False):
            for rank, (app_name, count) in enumerate(top3_apps, start=1):
                mins     = round((count * 30) / 60, 1)
                share    = round((count / total_app_logs) * 100, 1)
                bar_pct  = share  # 0-100
                rank_colors = ["#f0883e", "#58a6ff", "#bc8cff"]
                col_accent  = rank_colors[rank - 1]
                app_safe    = _html.escape(app_name)
                st.markdown(
                    '<div style="background:#101520;border:1px solid #1d2331;border-left:3px solid '
                    + col_accent
                    + ';border-radius:6px;padding:10px 14px;margin-bottom:8px">'
                      '<div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px">'
                        '<div style="display:flex;align-items:center;gap:10px">'
                          '<span style="font-family:JetBrains Mono,monospace;font-size:0.65rem;color:'
                    + col_accent
                    + ';font-weight:700;min-width:18px">#' + str(rank) + '</span>'
                          '<span style="font-size:0.85rem;color:#e6edf3;font-weight:500">' + app_safe + '</span>'
                        '</div>'
                        '<div style="text-align:right">'
                          '<span style="font-family:JetBrains Mono,monospace;font-size:0.75rem;color:'
                    + col_accent
                    + ';font-weight:700">' + str(mins) + 'm</span>'
                          '<span style="font-family:JetBrains Mono,monospace;font-size:0.65rem;color:#6e7681;margin-left:8px">'
                    + str(share) + '%</span>'
                        '</div>'
                      '</div>'
                      '<div style="background:#21262d;border-radius:3px;height:4px;overflow:hidden">'
                        '<div style="background:' + col_accent + ';width:' + str(bar_pct) + '%;height:100%;border-radius:3px"></div>'
                      '</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )
    else:
        with st.expander("📊 Top 3 Apps by Screen-Time", expanded=False):
            st.markdown(
                '<div style="color:#6e7681;font-family:JetBrains Mono,monospace;font-size:0.78rem;'
                'text-align:center;padding:12px">No app usage data yet. Data collects every 30s.</div>',
                unsafe_allow_html=True,
            )

    # ── Quick Stats ──
    st.markdown('<div class="section-header">SYSTEM STATS</div>', unsafe_allow_html=True)
    sc1, sc2, sc3, sc4, sc5 = st.columns(5)

    stat_card(sc1, "Active Processes",   len(active_tasks),  "#58a6ff", "running tasks")
    stat_card(sc2, "Background Procs",   len(bg_procs),      "#f0883e", f">{config.BACKGROUND_DAYS_THRESHOLD}d old")
    stat_card(sc3, "Memory Leaks",        len(mem_leaks),     "#bc8cff", "repeated phrases")
    stat_card(sc4, "Total Tasks",          len(db.get_all_tasks()), "#3fb950", "all time")
    completed = len([t for t in db.get_all_tasks() if t["status"] == "Completed"])
    stat_card(sc5, "Tasks Completed",     completed,           "#f85149", "resolved")

    # ── Attention consumers inline ──
    st.markdown('<div class="section-header">TOP ATTENTION CONSUMERS</div>', unsafe_allow_html=True)

    if consumers:
        for c in consumers:
            attn_pct   = c["percentage"]
            attn_bar   = min(100, attn_pct * 2.5)
            task_prog  = c.get("progress", 0)
            # HTML-escape user text so special chars never break rendering
            title_safe = _html.escape(str(c["title"]))
            latest_raw = c.get("latest_update", "") or ""
            latest_safe = _html.escape(latest_raw)
            pri_col    = priority_color(c["priority"])
            prog_color = "#3fb950" if task_prog >= 80 else "#58a6ff" if task_prog >= 40 else "#f0883e"

            latest_up_html = ""
            if latest_safe:
                latest_up_html = (
                    '<div style="font-size:0.68rem;color:#00ff9f;'
                    'font-family:JetBrains Mono,monospace;margin-top:3px">'
                    + "\u21b3 " + latest_safe
                    + "</div>"
                )

            badge = badge_html(c["priority"], pri_col)

            card = (
                '<div class="process-row" style="flex-direction:column;align-items:stretch;gap:8px">'
                # ── top row: title + attention % ──
                '<div style="display:flex;align-items:flex-start;justify-content:space-between">'
                    '<div>'
                        '<div class="process-title">' + title_safe + '</div>'
                        '<div class="process-meta">' + badge + '&nbsp;'
                            '<span style="color:#6e7681">' + str(c["days_old"]) + 'd old</span>'
                        '</div>'
                        + latest_up_html +
                    '</div>'
                    '<div style="text-align:right;min-width:80px">'
                        '<div style="font-family:JetBrains Mono,monospace;font-size:0.6rem;color:#6e7681;margin-bottom:2px">ATTENTION</div>'
                        '<div class="process-pct">' + str(attn_pct) + '%</div>'
                    '</div>'
                '</div>'
                # ── attention bar ──
                '<div style="display:flex;align-items:center;gap:10px">'
                    '<div style="font-family:JetBrains Mono,monospace;font-size:0.58rem;color:#6e7681;min-width:58px">ATTENTION</div>'
                    '<div style="flex:1;background:#21262d;border-radius:3px;height:4px;overflow:hidden">'
                        '<div style="background:' + pri_col + ';width:' + str(attn_bar) + '%;height:100%;border-radius:3px"></div>'
                    '</div>'
                    '<div style="font-family:JetBrains Mono,monospace;font-size:0.63rem;color:' + pri_col + ';min-width:36px;text-align:right">' + str(attn_pct) + '%</div>'
                '</div>'
                # ── progress bar ──
                '<div style="display:flex;align-items:center;gap:10px">'
                    '<div style="font-family:JetBrains Mono,monospace;font-size:0.58rem;color:#6e7681;min-width:58px">PROGRESS</div>'
                    '<div style="flex:1;background:#21262d;border-radius:3px;height:4px;overflow:hidden">'
                        '<div style="background:' + prog_color + ';width:' + str(task_prog) + '%;height:100%;border-radius:3px"></div>'
                    '</div>'
                    '<div style="font-family:JetBrains Mono,monospace;font-size:0.63rem;color:' + prog_color + ';min-width:36px;text-align:right">' + str(task_prog) + '%</div>'
                '</div>'
                '</div>'
            )
            st.markdown(card, unsafe_allow_html=True)
    else:
        st.markdown(
            '<div style="color:#6e7681;font-family:JetBrains Mono,monospace;font-size:0.8rem;'
            'padding:16px;text-align:center;background:#161b22;border-radius:6px;border:1px dashed #30363d">'
            'No active processes. Add tasks to begin monitoring.</div>',
            unsafe_allow_html=True,
        )


# ════════════════════════════════════════════════════════════════════════════
# TAB 2 – PROCESSES
# ════════════════════════════════════════════════════════════════════════════

with tab_processes:
    left_col, right_col = st.columns([3, 2])

    with left_col:
        # ── Running Processes (Active Tasks) ──
        st.markdown('<div class="section-header">RUNNING PROCESSES</div>', unsafe_allow_html=True)

        all_tasks = db.get_all_tasks()
        act_tasks = [t for t in all_tasks if t["status"] == "Active"]

        if act_tasks:
            for task in act_tasks:
                pri_col = priority_color(task["priority"])
                created = task["created_at"][:10]
                days    = analytics._days_since(task["created_at"])
                is_bg   = days >= config.BACKGROUND_DAYS_THRESHOLD

                col_a, col_b, col_c = st.columns([5, 2, 2], vertical_alignment="center")
                with col_a:
                    prog_percent = task.get("progress", 0) or 0
                    latest_up = task.get("latest_update", "") or ""
                    
                    progress_bar_div = ""
                    if prog_percent > 0:
                        progress_bar_div = f"""
                        <div style="background:#21262d;border-radius:3px;height:4px;overflow:hidden;margin-top:4px;margin-bottom:2px;width:80%">
                            <div style="background:{pri_col};width:{prog_percent}%;height:100%;border-radius:3px"></div>
                        </div>
                        """
                    
                    latest_up_span = f'<div style="font-size:0.75rem;color:#00ff9f;font-family:JetBrains Mono,monospace;margin-top:2px">↳ Status: "{latest_up}"</div>' if latest_up else ""
                    
                    st.markdown(
                        f'<div style="padding:8px 0">'
                        f'<div style="font-size:0.88rem;color:#e6edf3;font-weight:500">{task["title"]}</div>'
                        f'<div style="font-size:0.7rem;color:#6e7681;font-family:JetBrains Mono,monospace">'
                        f'PID:{task["id"]}  ·  Created:{created}  ·  {round(days,1)}d  '
                        f'{"⚠ background" if is_bg else ""}  ·  Progress: {prog_percent}%'
                        f'</div>'
                        f'{progress_bar_div}'
                        f'{latest_up_span}'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
                with col_b:
                    st.markdown(
                        f'<div style="padding:10px 0">{badge_html(task["priority"], pri_col)}</div>',
                        unsafe_allow_html=True,
                    )
                with col_c:
                    btn_col1, btn_col2 = st.columns(2)
                    with btn_col1:
                        if st.button("✓", key=f"complete_{task['id']}", help="Complete task"):
                            db.complete_task(task["id"])
                            st.rerun()
                    with btn_col2:
                        if st.button("✕", key=f"delete_{task['id']}", help="Delete task"):
                            db.delete_task(task["id"])
                            st.rerun()

                # Render update expander below the task columns
                with st.expander(f"⚙ Track / Update — {task['title']}", expanded=False):
                    prog_slider = st.slider("Progress (%)", 0, 100, int(task.get("progress", 0) or 0), key=f"prog_{task['id']}")
                    status_note = st.text_input("Latest Status Note", value=task.get("latest_update", "") or "", key=f"note_{task['id']}", placeholder="e.g. Completed initial design")
                    if st.button("Save Track Info", key=f"save_{task['id']}", use_container_width=True):
                        db.update_task_progress(task["id"], prog_slider, status_note)
                        if prog_slider == 100:
                            db.complete_task(task["id"])
                            st.success(f"Task {task['id']} completed!")
                        else:
                            st.success("Process progress updated!")
                        st.rerun()

                st.markdown('<hr style="margin:4px 0">', unsafe_allow_html=True)
        else:
            st.markdown(
                '<div style="color:#6e7681;font-family:JetBrains Mono,monospace;font-size:0.8rem;'
                'padding:24px;text-align:center;background:#161b22;border-radius:6px;border:1px dashed #30363d">'
                'No running processes.</div>',
                unsafe_allow_html=True,
            )

        # ── Completed Tasks ──
        completed_tasks = [t for t in all_tasks if t["status"] == "Completed"]
        if completed_tasks:
            with st.expander(f"✓ Completed Processes ({len(completed_tasks)})", expanded=False):
                for task in completed_tasks[:20]:
                    done = task.get("completed_at", "")[:10] if task.get("completed_at") else "–"
                    latest_up = task.get("latest_update", "") or ""
                    latest_up_str = f' <span style="color:#8b949e;font-size:0.75rem;font-style:italic">(Final: "{latest_up}")</span>' if latest_up else ""
                    st.markdown(
                        f'<div style="padding:6px 0;font-size:0.82rem;color:#6e7681;'
                        f'font-family:JetBrains Mono,monospace;border-bottom:1px solid #21262d">'
                        f'<span style="color:#3fb950">✓</span>&nbsp;{task["title"]}{latest_up_str}'
                        f'<span style="float:right;font-size:0.7rem">{done}</span></div>',
                        unsafe_allow_html=True,
                    )

    with right_col:
        # ── Background Processes ──
        st.markdown('<div class="section-header">BACKGROUND PROCESSES</div>', unsafe_allow_html=True)

        if bg_procs:
            for bp in bg_procs:
                pri_col = priority_color(bp["priority"])
                st.markdown(
                    f'<div class="bg-row">'
                    f'<div style="font-size:0.85rem;color:#e6edf3;margin-bottom:4px">{bp["title"]}</div>'
                    f'<div style="font-size:0.72rem;font-family:JetBrains Mono,monospace;color:#8b949e">'
                    f'{badge_html(bp["priority"], pri_col)}&nbsp;'
                    f'<span style="color:#ffd700">⏱ {bp["days_pending"]}d pending</span>'
                    f'</div></div>',
                    unsafe_allow_html=True,
                )
        else:
            st.markdown(
                '<div style="color:#3fb950;font-family:JetBrains Mono,monospace;font-size:0.8rem;'
                'padding:16px;text-align:center;background:#161b22;border-radius:6px;border:1px solid #21262d">'
                '✓ No background processes</div>',
                unsafe_allow_html=True,
            )

        # ── Memory Leaks ──
        st.markdown('<div class="section-header">MEMORY LEAKS</div>', unsafe_allow_html=True)

        if mem_leaks:
            for leak in mem_leaks:
                st.markdown(
                    f'<div class="leak-row">'
                    f'<span style="color:#bd93f9">⟳</span>&nbsp;"{leak["phrase"]}"'
                    f'<span style="float:right;color:#6e7681;font-size:0.7rem">×{leak["frequency"]}</span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
        else:
            st.markdown(
                '<div style="color:#3fb950;font-family:JetBrains Mono,monospace;font-size:0.8rem;'
                'padding:16px;text-align:center;background:#161b22;border-radius:6px;border:1px solid #21262d">'
                '✓ No memory leaks detected</div>',
                unsafe_allow_html=True,
            )


# ════════════════════════════════════════════════════════════════════════════
# TAB 3 – JOURNAL
# ════════════════════════════════════════════════════════════════════════════

with tab_journal:
    # ── Quick Journal Entry ──
    st.markdown('<div class="section-header">▸ NEW JOURNAL ENTRY (RECURRING 60-MIN REMINDER)</div>', unsafe_allow_html=True)
    with st.form("tab_journal_form", clear_on_submit=True):
        tab_j_text = st.text_area(
            "Write thoughts / goals / blockers",
            placeholder="What are you working on? Write your focus, tasks, or blockers here… A reminder will alert you every 60 mins until completed.",
            height=95,
            label_visibility="collapsed",
        )
        submit_tab_j = st.form_submit_button("⊕ Save Entry & Start 60-Min Recurring Reminder", use_container_width=True)

    if submit_tab_j:
        if tab_j_text.strip():
            db.add_journal_entry(tab_j_text.strip())
            st.success("Journal saved! ⏰ 60-min recurring check-in reminder activated.")
            st.rerun()
        else:
            st.warning("Journal entry cannot be empty.")

    st.markdown("---")

    # ── Active 60-Minute Reminders ──
    st.markdown('<div class="section-header">⏰ ACTIVE 60-MINUTE JOURNAL REMINDERS</div>', unsafe_allow_html=True)
    active_rems = db.get_active_journal_reminders()
    if active_rems:
        for rem in active_rems:
            rem_id = rem["id"]
            content = rem["content"]
            created_str = rem["created_at"][:16].replace("T", " ") if rem.get("created_at") else "–"
            next_due_str = rem.get("next_remind_at", "")
            mins_left = 60
            if next_due_str:
                try:
                    due_dt = datetime.fromisoformat(next_due_str)
                    diff_sec = (due_dt - datetime.now()).total_seconds()
                    mins_left = max(0, int(diff_sec / 60))
                except Exception:
                    mins_left = 60
            remind_count = rem.get("remind_count", 0)

            c_left, c_right = st.columns([7, 3], vertical_alignment="center")
            with c_left:
                st.markdown(
                    f'<div style="background:#101520;border:1px solid #1f2738;border-left:3px solid #f0883e;'
                    f'padding:10px 14px;border-radius:6px;margin-bottom:6px">'
                    f'<div style="font-size:0.86rem;color:#e6edf3;font-weight:500">"{content}"</div>'
                    f'<div style="font-size:0.7rem;color:#8b949e;font-family:JetBrains Mono,monospace;margin-top:4px">'
                    f'Logged: {created_str}  ·  Reminders sent: {remind_count}  ·  '
                    f'<span style="color:#00ff9f">⏱ Next reminder in ~{mins_left}m (every 60m)</span>'
                    f'</div></div>',
                    unsafe_allow_html=True,
                )
            with c_right:
                b1, b2, b3 = st.columns(3)
                with b1:
                    if st.button("✓ Done", key=f"comp_rem_{rem_id}", help="Mark completed & stop 60-min alerts", use_container_width=True):
                        db.complete_journal_reminder(rem_id)
                        st.success("Reminder completed!")
                        st.rerun()
                with b2:
                    if st.button("🔔 Test", key=f"test_rem_{rem_id}", help="Test Windows desktop notification immediately", use_container_width=True):
                        telemetry_daemon.send_desktop_notification("⏰ HAIOS Journal Reminder", f"Follow-up: Complete your tasks for '{content[:40]}…'")
                        db.add_notification(f"⏰ Journal Check-in: Time to complete your tasks from: '{content[:40]}…'", "warning")
                        st.toast(f"Reminder Alert sent for '{content[:30]}…'!", icon="⏰")
                        st.rerun()
                with b3:
                    if st.button("✕ Dismiss", key=f"dism_rem_{rem_id}", help="Dismiss reminder", use_container_width=True):
                        db.dismiss_journal_reminder(rem_id)
                        st.rerun()
    else:
        st.markdown(
            '<div style="color:#3fb950;font-family:JetBrains Mono,monospace;font-size:0.8rem;'
            'padding:16px;text-align:center;background:#161b22;border-radius:6px;border:1px solid #21262d">'
            '✓ No pending reminders. Every journal entry triggers a 60-min recurring check-in.</div>',
            unsafe_allow_html=True,
        )

    st.markdown("---")

    # ── Journal History Log ──
    journal_entries = db.get_journal_entries()

    if journal_entries:
        st.markdown(
            f'<div class="section-header">JOURNAL LOG — {len(journal_entries)} ENTRIES</div>',
            unsafe_allow_html=True,
        )

        for entry in journal_entries:
            ts_raw = entry["timestamp"]
            ts_display = ts_raw[:16].replace("T", " ") if ts_raw else "–"
            content = entry["content"]
            preview = content[:200] + "…" if len(content) > 200 else content

            with st.expander(f"📓  {ts_display}  —  {content[:60]}…" if len(content) > 60 else f"📓  {ts_display}", expanded=False):
                st.markdown(
                    f'<div style="font-size:0.88rem;color:#e6edf3;line-height:1.7;'
                    f'white-space:pre-wrap;padding:8px 0">{content}</div>',
                    unsafe_allow_html=True,
                )
    else:
        st.markdown(
            '<div style="color:#6e7681;font-family:JetBrains Mono,monospace;font-size:0.85rem;'
            'padding:40px;text-align:center;background:#161b22;border-radius:8px;border:1px dashed #30363d">'
            'No journal entries yet.<br><span style="font-size:0.75rem">Write your first entry above to start receiving 60-min reminders.</span>'
            '</div>',
            unsafe_allow_html=True,
        )


# ════════════════════════════════════════════════════════════════════════════
# TAB 4 – ANALYTICS
# ════════════════════════════════════════════════════════════════════════════

with tab_analytics:

    with st.expander("🔬 Model Validation & Comparison Pipeline", expanded=False):
        col1, col2 = st.columns(2)
        with col1:
            if st.button('Collect Validation Data (5 min)', use_container_width=True, key='collect_btn'):
                validation.collect_training_data(duration=300)
                st.success('Data collection started (5 min).')
        with col2:
            if st.button('Run Full Validation', use_container_width=True, key='run_btn'):
                stats = validation.run_full_pipeline()
                st.subheader('🔎 Validation Stats')
                st.json(stats)
                st.plotly_chart(validation.plot_comparison())
        st.caption('The validation routine records true CPU/RAM via psutil and evaluates HAIOS metrics.')

    st.markdown('<div class="section-header">METRICS HISTORY</div>', unsafe_allow_html=True)
    st.plotly_chart(
        charts.history_chart(history_df),
        use_container_width=True,
        config={"displayModeBar": False},
    )

    col_a, col_b = st.columns(2)

    with col_a:
        st.plotly_chart(
            charts.attention_bar_chart(consumers),
            use_container_width=True,
            config={"displayModeBar": False},
        )

    with col_b:
        st.plotly_chart(
            charts.memory_leak_chart(mem_leaks),
            use_container_width=True,
            config={"displayModeBar": False},
        )

    st.plotly_chart(
        charts.cpu_ram_scatter(history_df),
        use_container_width=True,
        config={"displayModeBar": False},
    )

    # ── Raw metrics table ──
    if not history_df.empty:
        with st.expander("Raw Metrics Data", expanded=False):
            display_df = history_df.copy()
            display_df.columns = [c.replace("_", " ").title() for c in display_df.columns]
            st.dataframe(
                display_df.tail(30),
                use_container_width=True,
                hide_index=True,
            )
