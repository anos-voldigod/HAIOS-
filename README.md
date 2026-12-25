# HAIOS — Human AI Operating System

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

## Features

###  System Overview Tab

- **Core Vitals Gauges** — Live Plotly dials for CPU, RAM, Burnout Risk, and System Health with scheduled refresh timers displayed below each gauge
- **Real-Time Laptop Telemetry** — 5-card hardware row updated every 30 seconds:
  - System CPU Load (% with core count)
  - System Memory (% with used/total GB)
  - Keyboard Activity (keys/min over last 60s window, total session keystrokes)
  - Idle Status (ACTIVE / IDLE with elapsed idle time)
  - Foreground Application (current active process + on-screen duration)
- ** Top 3 Apps by Screen-Time** — Collapsible dropdown below the telemetry row showing the three most-used applications ranked by total recorded screen-time, with minutes, share %, and a colour-coded progress bar per app 
- **System Stats** — Quick-count cards: Active Processes, Background Procs, Memory Leaks, Total Tasks, Tasks Completed
- **Top Attention Consumers** — Per-task cards showing two synced bars:
  - **ATTENTION bar** — cognitive load share (priority × age formula)
  - **PROGRESS bar** — actual task completion % (synced live from the Processes tab); colour-coded 🟠 <40% · 🔵 40–79% · 🟢 ≥80%
  - Latest status note shown in green beneath each task title

###  Processes Tab

- **Running Processes** — All Active tasks listed with PID, creation date, age, background flag, and a mini progress bar
- **Track / Update expander** — Per-task collapsible panel with:
  - Progress slider (0–100%)
  - Latest Status Note text field
  - **Save Track Info** button — writes to DB and instantly syncs both the Processes view and the System Overview Attention Consumers section via `st.rerun()`
  - Auto-completes task when progress reaches 100%

###  Journal Tab

- **New Journal Entry** form with `clear_on_submit` — saves entry and automatically schedules a recurring 60-minute reminder
- **Active 60-Minute Reminders** panel — shows all pending reminders with:
  - Entry content snippet
  - Log time and reminders-sent count
  - Countdown to next alert (⏱ Next reminder in ~Xm)


###  Analytics Tab

- **Metrics History** — time-series line chart of all 4 core metrics
- **Attention Breakdown** — horizontal bar chart of task attention scores


60% vibe-coded; rest manual coding
- **Memory Leak Chart** — frequency chart of repeated journal phrases
- **CPU vs RAM Scatter** — correlation scatter plot from historical snapshots
- **Raw Metrics Data** — expandable table of the last 30 recorded snapshots


 only** for full telemetry (keyboard hooks, idle detection, foreground app). CPU/RAM metrics work cross-platform via `psutil`.
