import re
import logging
from collections import Counter
from datetime import datetime, timezone
from typing import Any

import config
import database as db

# Optional psutil for per‑process CPU usage. If unavailable, CPU will be estimated from keystrokes only.
try:
    import psutil  # type: ignore
except Exception:
    psutil = None

logger = logging.getLogger(__name__)


# ─── Helpers ─────────────────────────────────────────────────────────────────

def _clamp(value: float, lo: float = 0.0, hi: float = 100.0) -> float:
    """Clamp a float to [lo, hi]."""
    return max(lo, min(hi, value))


def _priority_weight(priority: str) -> int:
    return config.PRIORITY_WEIGHTS.get(priority, 1)


def _days_since(iso_timestamp: str) -> float:
    """Return fractional days since an ISO timestamp string."""
    try:
        then = datetime.fromisoformat(iso_timestamp)
        # make timezone-naive for simple comparison
        if then.tzinfo is not None:
            then = then.replace(tzinfo=None)
        return (datetime.now() - then).total_seconds() / 86400
    except Exception:
        return 0.0


# ─── CPU Usage (Attention Load) ───────────────────────────────────────────────

def compute_cpu_usage(recent_telemetry: list[dict]) -> float:
    """CPU Usage (Attention Load) calculated using keystrokes, PID CPU, and EMA smoothing."""
    if not recent_telemetry:
        return config.CPU_BASELINE_LOAD

    latest = recent_telemetry[0]
    if latest["idle_time"] >= config.CPU_IDLE_THRESHOLD:
        return 0.0

    # Keystrokes based estimation
    total_keys = sum(r.get("keystrokes", 0) for r in recent_telemetry[:12])
    keystroke_cpu = (total_keys / config.CPU_KEYSTROKE_THRESHOLD) * 100.0

    # Process CPU if PID available
    proc_cpu = None
    pid = latest.get("pid")
    if pid and psutil is not None:
        try:
            proc = psutil.Process(pid)
            proc_cpu = proc.cpu_percent(interval=0.1)
        except Exception:
            proc_cpu = None

    # Combine metrics (70% keystroke, 30% proc if present)
    if proc_cpu is not None:
        cpu_raw = (keystroke_cpu * 0.7) + (proc_cpu * 0.3)
    else:
        cpu_raw = keystroke_cpu

    # Ensure baseline
    if cpu_raw < config.CPU_BASELINE_LOAD:
        cpu_raw = config.CPU_BASELINE_LOAD

    # EMA smoothing with previous metric
    prev = db.get_last_metric("cpu_usage")
    if prev is not None:
        alpha = config.CPU_SMOOTHING_ALPHA
        cpu = alpha * cpu_raw + (1 - alpha) * prev
    else:
        cpu = cpu_raw

    return round(_clamp(cpu), 1)

# ─── RAM Usage (Cognitive Load) ───────────────────────────────────────────────

def compute_ram_usage(recent_telemetry: list[dict]) -> float:
    """
    RAM Usage (Cognitive Load) = f(continuous activity, context switching)
    Increases as continuous active time grows. Decays when idle.
    Boosted by context switching (number of distinct apps in the last 5 minutes).
    """
    if not recent_telemetry:
        return config.RAM_BASELINE_LOAD
        
    latest = recent_telemetry[0]
    # If idle for more than 5 minutes (300 seconds), decay cognitive load
    if latest["idle_time"] >= config.RAM_IDLE_THRESHOLD:
        return config.RAM_IDLE_VALUE
        
    # Look at last 60 logs (5 minutes)
    window = recent_telemetry[:60]
    active_logs = sum(1 for r in window if r.get("idle_time", 0) < config.RAM_ACTIVITY_THRESHOLD)
    active_ratio = active_logs / len(window) if window else 0.5
    
    base_ram = config.RAM_BASE_LOAD + (active_ratio * config.RAM_ACTIVITY_MULTIPLIER)
    
    # Context switching penalty: count distinct active apps in the window
    apps = set(r["active_app"] for r in window if r.get("active_app") not in config.RAM_IGNORED_APPS)
    context_switching_boost = len(apps) * config.RAM_CONTEXT_SWITCH_PENALTY
    
    ram = base_ram + context_switching_boost
    return round(_clamp(ram), 1)


# ─── Background Processes ─────────────────────────────────────────────────────

def get_background_processes(active_tasks: list[dict]) -> list[dict]:
    """
    Tasks that are still Active AND older than BACKGROUND_DAYS_THRESHOLD days.
    Returns list of {title, priority, days_pending}.
    """
    threshold = config.BACKGROUND_DAYS_THRESHOLD
    bg = []
    for t in active_tasks:
        days = _days_since(t["created_at"])
        if days >= threshold:
            bg.append({
                "id":           t["id"],
                "title":        t["title"],
                "priority":     t["priority"],
                "days_pending": round(days, 1),
            })
    bg.sort(key=lambda x: x["days_pending"], reverse=True)
    return bg


# ─── Memory Leaks (Repeated Thoughts) ────────────────────────────────────────

def get_memory_leaks(journal_entries: list[dict]) -> list[dict]:
    """
    Detect repeated n-gram phrases across all journal entries.

    Strategy:
        1. Tokenise all journal text into lowercase words.
        2. Build 3-grams (trigrams) as candidate phrases.
        3. Count occurrences across entries.
        4. Flag any phrase that appears in ≥ MEMORY_LEAK_MIN_FREQUENCY entries.
    """
    if not journal_entries:
        return []

    min_words = config.MEMORY_LEAK_MIN_WORDS
    min_freq  = config.MEMORY_LEAK_MIN_FREQUENCY

    # Stopwords to ignore in phrase extraction
    STOPWORDS = {
        "i", "me", "my", "we", "our", "you", "your", "he", "she", "it", "they",
        "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
        "of", "with", "is", "was", "are", "were", "be", "been", "have", "has",
        "had", "do", "did", "will", "would", "could", "should", "not", "no",
        "so", "if", "as", "by", "this", "that", "then", "just", "also", "very",
        "about", "from", "up", "out", "can", "get", "got", "going",
    }

    phrase_entry_map: dict[str, set] = {}

    for entry in journal_entries:
        entry_id = entry["id"]
        text     = entry["content"].lower()
        # Remove punctuation
        text = re.sub(r"[^a-z0-9\s]", " ", text)
        words = [w for w in text.split() if w not in STOPWORDS and len(w) > 2]

        # Generate n-grams (3 to 5 words)
        for n in range(min_words, min_words + 3):
            for i in range(len(words) - n + 1):
                phrase = " ".join(words[i : i + n])
                if phrase not in phrase_entry_map:
                    phrase_entry_map[phrase] = set()
                phrase_entry_map[phrase].add(entry_id)

    # Keep only phrases seen in multiple entries
    leaks = [
        {"phrase": phrase, "frequency": len(entry_ids)}
        for phrase, entry_ids in phrase_entry_map.items()
        if len(entry_ids) >= min_freq
    ]

    # Sort by frequency and take top N
    leaks.sort(key=lambda x: x["frequency"], reverse=True)
    return leaks[: config.MEMORY_LEAK_TOP_N]


# ─── Burnout Risk ─────────────────────────────────────────────────────────────

def compute_burnout_risk(
    cpu: float,
    ram: float,
    background_processes: list[dict],
    memory_leaks: list[dict],
) -> float:
    """
    Burnout Risk = weighted sum of CPU, RAM, background processes, memory leaks.

    Formula:
        risk = (cpu * CPU_W) + (ram * RAM_W)
               + (num_bg  * BG_W)
               + (num_leak * LEAK_W)
        risk = clamp(risk, 0, 100)
    """
    risk = (
        cpu * config.BURNOUT_CPU_WEIGHT
        + ram * config.BURNOUT_RAM_WEIGHT
        + len(background_processes) * config.BURNOUT_BG_WEIGHT
        + len(memory_leaks) * config.BURNOUT_LEAK_WEIGHT
    )
    result = _clamp(risk)
    logger.debug("Burnout risk: %.1f", result)
    return round(result, 1)


# ─── System Health ────────────────────────────────────────────────────────────

def compute_system_health(
    burnout_risk: float,
    background_processes: list[dict],
) -> float:
    """
    System Health = 100 - Burnout Risk - Fragmentation Penalty

    Fragmentation = number of background processes * FRAGMENTATION_PER_BG_TASK
    """
    fragmentation = len(background_processes) * config.FRAGMENTATION_PER_BG_TASK
    health = _clamp(100.0 - burnout_risk - fragmentation)
    logger.debug("System health: %.1f", health)
    return round(health, 1)


# ─── Attention Consumers ──────────────────────────────────────────────────────

def get_attention_consumers(active_tasks: list[dict]) -> list[dict]:
    """
    Rank tasks by attention score:
        score = priority_weight * age_boost
        age_boost = 1 + (days_since_creation / 7)   (older = more mental overhead)

    Returns a list of {title, priority, score, percentage} sorted descending.
    """
    if not active_tasks:
        return []

    scored = []
    for t in active_tasks:
        pw        = _priority_weight(t["priority"])
        days      = _days_since(t["created_at"])
        age_boost = 1.0 + (days / 7.0)
        score     = pw * age_boost
        scored.append({
            "id":       t["id"],
            "title":    t["title"],
            "priority": t["priority"],
            "score":    score,
            "days_old": round(days, 1),
        })

    scored.sort(key=lambda x: x["score"], reverse=True)
    top = scored[: config.ATTENTION_TOP_N]

    total = sum(s["score"] for s in top)
    for s in top:
        s["percentage"] = round((s["score"] / total) * 100, 1) if total else 0.0

    return top


# ─── Notification Agent ──────────────────────────────────────────────────────

def trigger_notification_agent(cpu: float, ram: float, recent_telemetry: list[dict]):
    """
    Analyzes telemetry data and writes passive status logs to notifications table.
    No alarms/critical warnings are sent for CPU/RAM as per user request.
    We only record transitions like returning from idle or app changes.
    """
    if not recent_telemetry:
        return
        
    latest = recent_telemetry[0]
    idle_time = latest["idle_time"]
    active_app = latest["active_app"]
    
    # Get recent notifications to avoid logging duplicates
    recent_notifs = db.get_all_notifications(limit=10)
    recent_messages = [n["message"] for n in recent_notifs]
    
    # Log when the active app changes
    if len(recent_telemetry) > 1:
        prev = recent_telemetry[1]
        if prev["active_app"] != active_app and active_app not in ("Idle", "Unknown", "System"):
            msg = f"Telemetry: Active app shifted to {active_app}"
            if msg not in recent_messages:
                db.add_notification(msg, "info")
                
    # Log when returning from a long idle period (>2 minutes)
    if len(recent_telemetry) > 1:
        prev = recent_telemetry[1]
        if prev["idle_time"] >= 120.0 and idle_time < 10.0:
            msg = "Telemetry: User activity resumed after idle period."
            if msg not in recent_messages:
                db.add_notification(msg, "info")


# ─── Full Snapshot ────────────────────────────────────────────────────────────

def compute_snapshot() -> dict[str, Any]:
    """
    Compute and persist a full system snapshot.
    Returns a dict with all derived metrics.
    """
    active_tasks     = db.get_active_tasks()
    journal_entries  = db.get_journal_entries()

    # Get recent telemetry (up to 100 logs)
    recent_telemetry = db.get_recent_telemetry(100)

    cpu          = compute_cpu_usage(recent_telemetry)
    ram          = compute_ram_usage(recent_telemetry)
    bg_procs     = get_background_processes(active_tasks)
    mem_leaks    = get_memory_leaks(journal_entries)
    burnout      = compute_burnout_risk(cpu, ram, bg_procs, mem_leaks)
    health       = compute_system_health(burnout, bg_procs)
    consumers    = get_attention_consumers(active_tasks)

    # Trigger notifications based on active apps/idle states
    trigger_notification_agent(cpu, ram, recent_telemetry)

    # Persist to history
    db.save_metrics(cpu, ram, burnout, health)

    return {
        "cpu_usage":            cpu,
        "ram_usage":            ram,
        "burnout_risk":         burnout,
        "system_health":        health,
        "active_tasks":         active_tasks,
        "background_processes": bg_procs,
        "memory_leaks":         mem_leaks,
        "attention_consumers":  consumers,
        "recent_telemetry":     recent_telemetry,
    }

