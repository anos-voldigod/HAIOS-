# ⬡ HAIOS — Human AI Operating System

HAIOS converts your daily tasks and journal entries into **OS-style cognitive metrics**, visualised through a real-time Task Manager dashboard built with Streamlit and Plotly.

---

## Architecture

```
haios/
├── app.py              # Streamlit dashboard (UI layer)
├── analytics.py        # Core metrics engine (pure Python formulas)
├── charts.py           # Plotly chart builders
├── database.py         # SQLite CRUD layer
├── config.py           # All constants and thresholds
├── telemetry_daemon.py # Background thread — keyboard, idle, app, CPU/RAM telemetry
├── validation.py       # Model validation & comparison pipeline
├── seed_demo_data.py   # Demo data population script
└── requirements.txt
```

---

## Metric Definitions

| OS Metric              | Human Equivalent      | Formula |
|------------------------|-----------------------|---------|
| **CPU Usage**          | Attention Load        | Smoothed average of recent psutil CPU samples (refreshes every 5 min) |
| **RAM Usage**          | Cognitive Load        | Live psutil RAM % (refreshes every 1 hour) |
| **Background Procs**   | Lingering Concerns    | Tasks still Active after `BACKGROUND_DAYS_THRESHOLD` days |
| **Memory Leaks**       | Repeated Thoughts     | n-gram phrases (3–5 words) repeated across ≥2 journal entries |
| **Burnout Risk**       | Crash Probability     | Weighted blend: `CPU×0.35 + RAM×0.25 + BG_procs×5 + Leaks×4` |
| **System Health**      | Mental Efficiency     | `100 − Burnout − (bg_count × FRAGMENTATION_PER_BG_TASK)` |
| **Attention Score**    | Cognitive Priority    | `priority_weight × (1 + days_old / 7)` per active task |

---

## Configuration

```python
BACKGROUND_DAYS_THRESHOLD = 7      # Days before a task becomes a "background process"
CPU_MAX_SCALE              = 20     # Expected max task count for 100% CPU reading
BURNOUT_CPU_WEIGHT         = 0.35   # CPU contribution to burnout
BURNOUT_RAM_WEIGHT         = 0.25   # RAM contribution to burnout
BURNOUT_BG_WEIGHT          = 5.0    # Each background process adds this to burnout
BURNOUT_LEAK_WEIGHT        = 4.0    # Each memory leak adds this to burnout
FRAGMENTATION_PER_BG_TASK  = 2.0   # Health penalty per background process
ATTENTION_TOP_N            = 5      # Max tasks shown in Attention Consumers
MEMORY_LEAK_MIN_FREQUENCY  = 2      # Min entries a phrase must appear in to be a leak
```

---

## Features

### ⬡ System Overview Tab

- **Core Vitals Gauges** — Live Plotly dials for CPU, RAM, Burnout Risk, and System Health with scheduled refresh timers displayed below each gauge
- **Real-Time Laptop Telemetry** — 5-card hardware row updated every 30 seconds:
  - System CPU Load (% with core count)
  - System Memory (% with used/total GB)
  - Keyboard Activity (keys/min over last 60s window, total session keystrokes)
  - Idle Status (ACTIVE / IDLE with elapsed idle time)
  - Foreground Application (current active process + on-screen duration)
- **📊 Top 3 Apps by Screen-Time** — Collapsible dropdown below the telemetry row showing the three most-used applications ranked by total recorded screen-time, with minutes, share %, and a colour-coded progress bar per app (🟠 #1 · 🔵 #2 · 🟣 #3)
- **System Stats** — Quick-count cards: Active Processes, Background Procs, Memory Leaks, Total Tasks, Tasks Completed
- **Top Attention Consumers** — Per-task cards showing two synced bars:
  - **ATTENTION bar** — cognitive load share (priority × age formula)
  - **PROGRESS bar** — actual task completion % (synced live from the Processes tab); colour-coded 🟠 <40% · 🔵 40–79% · 🟢 ≥80%
  - Latest status note shown in green beneath each task title

### ⚙ Processes Tab

- **Running Processes** — All Active tasks listed with PID, creation date, age, background flag, and a mini progress bar
- **Track / Update expander** — Per-task collapsible panel with:
  - Progress slider (0–100%)
  - Latest Status Note text field
  - **Save Track Info** button — writes to DB and instantly syncs both the Processes view and the System Overview Attention Consumers section via `st.rerun()`
  - Auto-completes task when progress reaches 100%
- **Complete (✓) / Delete (✕)** — One-click action buttons per task
- **Completed Processes** — Collapsible list of finished tasks with completion date and final status note
- **Background Processes** (right column) — Tasks flagged as lingering, with pending duration
- **Memory Leaks** (right column) — Repeated journal phrases with occurrence count

### 📓 Journal Tab

- **New Journal Entry** form with `clear_on_submit` — saves entry and automatically schedules a recurring 60-minute reminder
- **Active 60-Minute Reminders** panel — shows all pending reminders with:
  - Entry content snippet
  - Log time and reminders-sent count
  - Countdown to next alert (⏱ Next reminder in ~Xm)
  - **✓ Done** — marks complete, stops future alerts
  - **🔔 Test** — fires an immediate Windows desktop notification for testing
  - **✕ Dismiss** — silently dismisses the reminder
- **Journal History Log** — full entry list in collapsible expanders, newest-first

### 📈 Analytics Tab

- **Metrics History** — time-series line chart of all 4 core metrics
- **Attention Breakdown** — horizontal bar chart of task attention scores
- **Memory Leak Chart** — frequency chart of repeated journal phrases
- **CPU vs RAM Scatter** — correlation scatter plot from historical snapshots
- **Raw Metrics Data** — expandable table of the last 30 recorded snapshots
- **🔬 Model Validation & Comparison Pipeline** — collapsible panel to collect ground-truth psutil data (5-min window) and run a full accuracy evaluation of HAIOS metrics

### 🗂 Sidebar

- **Input New Task** — form with title + priority selector; `clear_on_submit` after adding
- **Journal Entry** — quick-entry textarea with `clear_on_submit`; also triggers 60-min reminder
- **Notification Agent** — live feed of last 5 system notifications (app switches, idle returns, journal reminders); **Clear Feed** button
- **Force Refresh All Metrics** — clears the metrics cache and triggers an immediate re-sample of CPU, RAM, Burnout, and Health

---

## Telemetry Daemon

Runs as a persistent background thread from app startup. Collects and writes one record every **30 seconds**:

| Field          | Source |
|----------------|--------|
| `keystrokes`   | `pynput` keyboard listener (count since last flush) |
| `idle_time`    | Windows `GetLastInputInfo` via ctypes |
| `active_app`   | `psutil.Process` name of the foreground window |
| `system_cpu`   | `psutil.cpu_percent()` |
| `system_ram`   | `psutil.virtual_memory().percent` |

- **Self-healing** — listener is auto-restarted if it dies between cycles
- **Journal Reminder Dispatcher** — checks every cycle whether any 60-min reminder is due and fires a Windows desktop notification (`winotify` / `win10toast` fallback)
- Gracefully degrades on non-Windows or when `pynput` / `psutil` are unavailable

---

## Data Sync Architecture

All state lives in **SQLite** (`haios.db`). Every user action that mutates data calls `st.rerun()`, which re-fetches from the DB and re-renders every tab simultaneously:

```
User saves progress (Processes tab)
    → db.update_task_progress()
    → st.rerun()
    → analytics.compute_snapshot()   ← re-reads all tasks from DB
    → System Overview re-renders     ← PROGRESS bar now matches
```

No manual refresh needed — changes in Processes are always reflected in System Overview and vice versa.

---

## Running

```bash
pip install -r requirements.txt
streamlit run app.py
```

> **Windows only** for full telemetry (keyboard hooks, idle detection, foreground app). CPU/RAM metrics work cross-platform via `psutil`.
