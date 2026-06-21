"""
HAIOS - Human AI Operating System
Configuration file for all constants, thresholds, and settings.
"""

import os

# ─── Database ────────────────────────────────────────────────────────────────
DB_PATH = os.environ.get("HAIOS_DB_PATH", "haios.db")

# ─── Priority Weights ────────────────────────────────────────────────────────
PRIORITY_WEIGHTS = {
    "Critical": 4,
    "High":     3,
    "Medium":   2,
    "Low":      1,
}

# ─── CPU Usage Constants ────────────────────────────────────────────────────────
CPU_BASELINE_LOAD = 15.0          # Minimum active CPU load (percent)
CPU_IDLE_THRESHOLD = 15.0        # Idle time seconds threshold for CPU zero
CPU_KEYSTROKE_THRESHOLD = 300.0  # Keystrokes per minute for 100% load
CPU_SMOOTHING_ALPHA = 0.3        # EMA smoothing factor

# ─── RAM Usage Constants ────────────────────────────────────────────────────────
RAM_BASELINE_LOAD = 20.0          # Baseline RAM usage percent
RAM_IDLE_THRESHOLD = 300.0       # Idle time seconds threshold for RAM decay
RAM_IDLE_VALUE = 10.0            # RAM load when idle beyond threshold
RAM_ACTIVITY_THRESHOLD = 30.0    # Idle time less than this considered active
RAM_BASE_LOAD = 20.0             # Base RAM load percent
RAM_ACTIVITY_MULTIPLIER = 60.0    # Multiplier for active ratio
RAM_IGNORED_APPS = ("Idle", "Unknown", "System")  # Apps ignored for context switch
RAM_CONTEXT_SWITCH_PENALTY = 2.0 # % RAM boost per unique active app
# ─── Burnout Risk Weights ────────────────────────────────────────────────────
BURNOUT_CPU_WEIGHT        = 0.35
BURNOUT_RAM_WEIGHT        = 0.35
BURNOUT_BG_WEIGHT         = 3.0   # per background process
BURNOUT_LEAK_WEIGHT       = 4.0   # per memory leak phrase

# ─── Background Process Threshold ────────────────────────────────────────────
BACKGROUND_DAYS_THRESHOLD = 7  # Tasks older than this (days) are considered background

# ─── System Health ───────────────────────────────────────────────────────────
FRAGMENTATION_PER_BG_TASK = 2.0   # Fragmentation penalty per background task

# ─── Memory Leak Detection ───────────────────────────────────────────────────
MEMORY_LEAK_MIN_WORDS      = 3    # Minimum words in a phrase to track
MEMORY_LEAK_MIN_FREQUENCY  = 2    # Minimum repeats to flag as a leak
MEMORY_LEAK_TOP_N          = 10   # How many leaks to display

# ─── Attention Consumer Display ──────────────────────────────────────────────
ATTENTION_TOP_N = 8   # Show top N tasks

# ─── Chart Settings ──────────────────────────────────────────────────────────
CHART_HISTORY_LIMIT = 50  # Number of historical data points to plot

# ─── UI Labels / Thresholds ──────────────────────────────────────────────────
STATUS_THRESHOLDS = {
    "critical": 80,
    "warning":  60,
    "nominal":  0,
}

HEALTH_STATUS_MAP = {
    80:  ("OPTIMAL",   "#3fb950"),  # Muted Emerald Green
    60:  ("STABLE",    "#3fb950"),
    40:  ("DEGRADED",  "#f0883e"),  # Muted Amber
    20:  ("CRITICAL",  "#f85149"),  # Muted Crimson
    0:   ("FAILING",   "#f85149"),
}

# ─── App Meta ────────────────────────────────────────────────────────────────
APP_NAME    = "HAIOS"
APP_VERSION = "1.0.0"
APP_TAGLINE = "Human AI Operating System"
