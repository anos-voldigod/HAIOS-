# ⬡ HAIOS — Human AI Operating System v1.0

> *Your mind, modelled as a machine. Observe it. Optimise it.*

HAIOS converts your daily tasks and journal entries into **OS-style cognitive metrics**, visualised through a real-time Task Manager dashboard built with Streamlit and Plotly.

---

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. (Optional) Load demo data
python seed_demo_data.py

# 3. Launch the dashboard
streamlit run app.py
```

---

## Architecture

```
haios/
├── app.py            # Streamlit dashboard (UI layer)
├── analytics.py      # Core metrics engine (pure Python formulas)
├── charts.py         # Plotly chart builders
├── database.py       # SQLite CRUD layer
├── config.py         # All constants and thresholds
├── seed_demo_data.py # Demo data population script
└── requirements.txt
```

---

## Metric Definitions

| OS Metric         | Human Equivalent     | Formula |
|-------------------|----------------------|---------|
| **CPU Usage**     | Attention Load       | f(active tasks, priority weights, unfinished count) |
| **RAM Usage**     | Cognitive Load       | f(unresolved tasks, high-priority pending) |
| **Background Procs** | Lingering Concerns | Tasks active > 7 days |
| **Memory Leaks**  | Repeated Thoughts    | n-gram phrases repeated across journal entries |
| **Burnout Risk**  | Crash Probability    | Weighted blend of CPU + RAM + BG + Leaks |
| **System Health** | Mental Efficiency    | 100 − Burnout − Fragmentation |

---

## Configuration

All tuneable parameters live in `config.py`:

```python
BACKGROUND_DAYS_THRESHOLD = 7   # Days before task becomes "background"
CPU_MAX_SCALE = 20              # Expected max task count for 100% CPU
BURNOUT_CPU_WEIGHT = 0.35       # CPU contribution to burnout
BURNOUT_LEAK_WEIGHT = 4.0       # Each memory leak adds this to burnout
```

---

## Features

- **Task Manager** — create, prioritise, complete, delete tasks
- **Journal System** — write and review daily notes
- **Memory Leak Detector** — automatically surfaces repeated concerns from your journal
- **Background Process Monitor** — flags tasks stagnating beyond 7 days
- **Historical Charts** — trend lines for all 4 core metrics over time
- **Attention Breakdown** — percentage contribution of each task to cognitive load
- **Dark terminal UI** — readable at a glance, designed for daily use
