"""
HAIOS – Human AI Operating System
Main Streamlit dashboard entry point.

Run with:  streamlit run app.py
"""

import logging
import pandas as pd
import streamlit as st
from datetime import datetime

import config
import database as db
import analytics
import charts
import telemetry_daemon
import validation

# Start background telemetry collector
telemetry_daemon.start_telemetry_daemon()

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

/* ── Tab headers ── */
.stTabs [data-baseweb="tab-list"] {
    background-color: #101520;
    border-radius: 8px;
    gap: 4px;
    padding: 4px;
}
.stTabs [data-baseweb="tab"] {
    background-color: transparent;
    color: #8b949e;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.75rem;
    border-radius: 6px;
}
.stTabs [aria-selected="true"] {
    background-color: #1d2331 !important;
    color: #58a6ff !important;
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


# ─── Sidebar ─────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown(
        '<div style="font-family:JetBrains Mono,monospace;font-size:1.1rem;'
        'font-weight:700;color:#00ff9f;letter-spacing:0.05em;padding:8px 0 16px">⬡ HAIOS v1.0</div>',
        unsafe_allow_html=True,
    )

    st.markdown('<div class="section-header">▸ Input New Task</div>', unsafe_allow_html=True)
    task_title = st.text_input("Task title", placeholder="e.g. Finish project proposal", label_visibility="collapsed")
    task_priority = st.selectbox("Priority", ["Critical", "High", "Medium", "Low"], index=2)

    if st.button("⊕ Add Task", use_container_width=True):
        if task_title.strip():
            db.add_task(task_title.strip(), task_priority)
            st.success(f"Task scheduled: {task_title[:30]}")
            st.rerun()
        else:
            st.warning("Task title cannot be empty.")

    st.markdown("---")

    st.markdown('<div class="section-header">▸ Journal Entry</div>', unsafe_allow_html=True)
    journal_text = st.text_area(
        "Write your thoughts",
        placeholder="What's on your mind today? Any concerns, goals, blockers…",
        height=120,
        label_visibility="collapsed",
    )

    if st.button("⊕ Save Journal Entry", use_container_width=True):
        if journal_text.strip():
            db.add_journal_entry(journal_text.strip())
            st.success("Entry logged.")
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
    if st.button("⟳ Refresh Metrics", use_container_width=True):
        st.rerun()

    st.markdown(
        f'<div style="font-size:0.65rem;color:#6e7681;margin-top:16px;font-family:JetBrains Mono,monospace;">'
        f'HAIOS/{config.APP_VERSION}<br>DB: {config.DB_PATH}</div>',
        unsafe_allow_html=True,
    )


# ─── Compute Snapshot ────────────────────────────────────────────────────────

snapshot      = analytics.compute_snapshot()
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


# ─── Tabs ─────────────────────────────────────────────────────────────────────

tab_overview, tab_processes, tab_journal, tab_analytics = st.tabs([
    "⬡  System Overview",
    "⚙  Processes",
    "📓  Journal",
    "📈  Analytics",
])


with tab_analytics:
    # Full‑width ribbon with padded spacing for the validation controls
    st.markdown("""
    <style>
    .validation-ribbon {
        background: #101520;   /* dark background matching app theme */
        padding: 20px 10px;    /* spacious vertical padding */
        border-radius: 8px;
        margin-bottom: 12px;
    }
    .validation-btn {
        margin-top: 8px;
        margin-bottom: 8px;
    }
    </style>
    """, unsafe_allow_html=True)
    with st.container():
        # Use a four‑column layout; the two empty columns keep spacing
        col1, col2, col3, col4 = st.columns([1, 1, 1, 1])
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
        # Empty placeholders to keep four equal columns and keep ribbon width
        with col3:
            st.empty()
        with col4:
            st.empty()
    st.markdown('---')
    st.caption('The validation routine records true CPU/RAM via `psutil` and compares against HAIOS heuristic metrics.')
# ════════════════════════════════════════════════════════════════════════════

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

    with col1:
        st.plotly_chart(
            charts.gauge_chart(cpu, "CPU USAGE — Attention Load", charts.ACCENT_BLUE, invert=True),
            use_container_width=True, config={"displayModeBar": False},
        )
    with col2:
        st.plotly_chart(
            charts.gauge_chart(ram, "RAM USAGE — Cognitive Load", charts.ACCENT_GREEN, invert=True),
            use_container_width=True, config={"displayModeBar": False},
        )
    with col3:
        st.plotly_chart(
            charts.gauge_chart(burnout, "BURNOUT RISK — Crash Probability", charts.ACCENT_RED, invert=True),
            use_container_width=True, config={"displayModeBar": False},
        )
    with col4:
        st.plotly_chart(
            charts.gauge_chart(health, "SYSTEM HEALTH — Mental Efficiency", charts.ACCENT_YELLOW, invert=False),
            use_container_width=True, config={"displayModeBar": False},
        )

    # ── Real-Time Telemetry ──
    st.markdown('<div class="section-header">REAL-TIME LAPTOP TELEMETRY</div>', unsafe_allow_html=True)
    tc1, tc2, tc3 = st.columns(3)

    recent_telemetry = snapshot.get("recent_telemetry", [])
    latest_telemetry = recent_telemetry[0] if recent_telemetry else {"keystrokes": 0, "idle_time": 0.0, "active_app": "Idle"}

    # Keyboard activity (KPM)
    kpm = sum(t["keystrokes"] for t in recent_telemetry[:12])  # sum keys of last 60 seconds (12 logs * 5s)
    stat_card(tc1, "Keyboard Activity", f"{kpm} keys/min", "#3fb950", f"Last 5s: {latest_telemetry['keystrokes']} keystrokes")

    # Idle Status
    idle_s = latest_telemetry["idle_time"]
    idle_status = "ACTIVE" if idle_s < 10.0 else f"IDLE ({round(idle_s/60, 1)}m)"
    stat_card(tc2, "Idle Status", idle_status, "#f85149" if idle_s >= 60.0 else "#58a6ff", f"System idle for {round(idle_s, 1)}s")

    # Active App / App Usage Duration
    active_app = latest_telemetry["active_app"]
    app_logs = sum(1 for t in recent_telemetry[:60] if t["active_app"] == active_app)
    app_duration_mins = round((app_logs * 5) / 60, 1)
    stat_card(tc3, "Foreground Application", active_app, "#bc8cff", f"Used for ~{app_duration_mins}m in last 5m")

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
            pct  = c["percentage"]
            pct_bar = min(100, pct * 2.5)  # visual scale
            pri_col = priority_color(c["priority"])
            st.markdown(
                f"""
                <div class="process-row">
                    <div>
                        <div class="process-title">{c['title']}</div>
                        <div class="process-meta">
                            {badge_html(c['priority'], pri_col)}&nbsp;
                            <span style="color:#6e7681">{c['days_old']}d old</span>
                        </div>
                    </div>
                    <div style="flex:1;margin:0 16px">
                        <div style="background:#21262d;border-radius:3px;height:4px;overflow:hidden">
                            <div style="background:{pri_col};width:{pct_bar}%;height:100%;border-radius:3px"></div>
                        </div>
                    </div>
                    <div class="process-pct">{pct}%</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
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
            'No journal entries yet.<br><span style="font-size:0.75rem">Use the sidebar to write your first entry.</span>'
            '</div>',
            unsafe_allow_html=True,
        )


# ════════════════════════════════════════════════════════════════════════════
# TAB 4 – ANALYTICS
# ════════════════════════════════════════════════════════════════════════════

with tab_analytics:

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
