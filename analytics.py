import re
import logging
from collections import Counter
from datetime import datetime, timezone, timedelta
from typing import Any

import config
import database as db

# Optional psutil for hardware telemetry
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


# ─── CPU Usage (Accurate Real-Time, Refreshes Every 5 Minutes) ───────────────

def compute_cpu_usage(recent_telemetry: list[dict], force_refresh: bool = False) -> tuple[float, str, str, int]:
    """
    Accurately computes system CPU usage and refreshes on a 5-minute schedule.
    Returns (cpu_value, last_updated_iso, next_update_iso, minutes_left).
    """
    now = datetime.now()
    if not force_refresh:
        cached = db.get_cached_metric("cpu_usage")
        if cached:
            try:
                next_due = datetime.fromisoformat(cached["next_update"])
                if now < next_due:
                    mins_left = max(1, int((next_due - now).total_seconds() / 60))
                    return round(float(cached["value"]), 1), cached["last_updated"], cached["next_update"], mins_left
            except Exception:
                pass

    # Sample fresh, accurate CPU measurement
    cpu_val = 0.0
    # 1. Use smoothed average of recent non-zero telemetry readings (recorded every 5s by daemon)
    valid_cpus = [
        float(r["system_cpu"]) for r in recent_telemetry[:12]
        if r.get("system_cpu") is not None and 0.0 < float(r["system_cpu"]) < 99.0
    ]
    if valid_cpus:
        cpu_val = sum(valid_cpus) / len(valid_cpus)
    elif psutil is not None:
        try:
            # Solid 200ms multi-core sample to avoid instantaneous 100% delta spikes
            cpu_val = psutil.cpu_percent(interval=0.2)
        except Exception as e:
            logger.debug("psutil cpu reading error: %s", e)
            cpu_val = config.CPU_BASELINE_LOAD
    else:
        cpu_val = config.CPU_BASELINE_LOAD

    # Avoid spurious 100% spikes; clamp to legitimate system bounds
    cpu_val = round(_clamp(float(cpu_val)), 1)
    if cpu_val >= 99.5:
        # Re-verify with a short sample to prevent bogus display
        try:
            cpu_val = round(_clamp(float(psutil.cpu_percent(interval=0.15))), 1) if psutil else 45.0
        except Exception:
            cpu_val = 45.0

    last_up = now.isoformat()
    next_up = (now + timedelta(minutes=5)).isoformat()
    db.set_cached_metric("cpu_usage", cpu_val, last_up, next_up)
    return cpu_val, last_up, next_up, 5


# ─── RAM Usage (Accurate Real-Time, Refreshes Every 1 Hour) ───────────────────

def compute_ram_usage(recent_telemetry: list[dict], force_refresh: bool = False) -> tuple[float, str, str, int]:
    """
    Accurately reads system RAM load and refreshes on a 1-hour schedule.
    Returns (ram_value, last_updated_iso, next_update_iso, minutes_left).
    """
    now = datetime.now()
    if not force_refresh:
        cached = db.get_cached_metric("ram_usage")
        if cached:
            try:
                next_due = datetime.fromisoformat(cached["next_update"])
                if now < next_due:
                    mins_left = max(1, int((next_due - now).total_seconds() / 60))
                    return round(float(cached["value"]), 1), cached["last_updated"], cached["next_update"], mins_left
            except Exception:
                pass

    ram_val = config.RAM_BASELINE_LOAD
    if psutil is not None:
        try:
            ram_val = psutil.virtual_memory().percent
        except Exception as e:
            logger.debug("psutil ram reading error: %s", e)
    elif recent_telemetry and recent_telemetry[0].get("system_ram", 0) > 0:
        ram_val = recent_telemetry[0]["system_ram"]

    ram_val = round(_clamp(float(ram_val)), 1)
    last_up = now.isoformat()
    next_up = (now + timedelta(hours=1)).isoformat()
    db.set_cached_metric("ram_usage", ram_val, last_up, next_up)
    return ram_val, last_up, next_up, 60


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
            "id":            t["id"],
            "title":         t["title"],
            "priority":      t["priority"],
            "score":         score,
            "days_old":      round(days, 1),
            "progress":      int(t.get("progress", 0) or 0),
            "latest_update": t.get("latest_update", "") or "",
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


# ─── Scheduled Burnout and Health (Refreshes Every 5 Minutes) ─────────────────

def get_scheduled_burnout_and_health(
    cpu: float,
    ram: float,
    background_processes: list[dict],
    memory_leaks: list[dict],
    force_refresh: bool = False,
) -> tuple[float, float, str, str, int]:
    """
    Refreshes Burnout Risk and System Health on a 5-minute schedule.
    Returns (burnout_risk, system_health, last_updated_iso, next_update_iso, minutes_left).
    """
    now = datetime.now()
    if not force_refresh:
        cached_b = db.get_cached_metric("burnout_risk")
        cached_h = db.get_cached_metric("system_health")
        if cached_b and cached_h:
            try:
                next_due = datetime.fromisoformat(cached_b["next_update"])
                if now < next_due:
                    mins_left = max(1, int((next_due - now).total_seconds() / 60))
                    return (
                        round(float(cached_b["value"]), 1),
                        round(float(cached_h["value"]), 1),
                        cached_b["last_updated"],
                        cached_b["next_update"],
                        mins_left,
                    )
            except Exception:
                pass

    burnout = compute_burnout_risk(cpu, ram, background_processes, memory_leaks)
    health = compute_system_health(burnout, background_processes)

    last_up = now.isoformat()
    next_up = (now + timedelta(minutes=5)).isoformat()
    db.set_cached_metric("burnout_risk", burnout, last_up, next_up)
    db.set_cached_metric("system_health", health, last_up, next_up)
    return burnout, health, last_up, next_up, 5


# ─── Full Snapshot ────────────────────────────────────────────────────────────

def compute_snapshot(force_refresh: bool = False, persist: bool = True) -> dict[str, Any]:
    """
    Compute and optionally persist a full system snapshot with scheduled metrics refresh.
    - CPU Usage: Refreshes every 5 minutes
    - RAM Usage: Refreshes every 1 hour (60 minutes)
    - Burnout Risk & System Health: Refreshes every 5 minutes
    """
    active_tasks     = db.get_active_tasks()
    journal_entries  = db.get_journal_entries()
    recent_telemetry = db.get_recent_telemetry(100)

    cpu, cpu_last_up, cpu_next_up, cpu_mins_left = compute_cpu_usage(recent_telemetry, force_refresh)
    ram, ram_last_up, ram_next_up, ram_mins_left = compute_ram_usage(recent_telemetry, force_refresh)
    bg_procs  = get_background_processes(active_tasks)
    mem_leaks = get_memory_leaks(journal_entries)

    burnout, health, b_last_up, b_next_up, b_mins_left = get_scheduled_burnout_and_health(
        cpu, ram, bg_procs, mem_leaks, force_refresh
    )
    consumers = get_attention_consumers(active_tasks)

    if persist:
        # Trigger notifications based on active apps/idle states
        trigger_notification_agent(cpu, ram, recent_telemetry)

        # Persist to history
        db.save_metrics(cpu, ram, burnout, health)

    # Hardware metrics
    cpu_cores = psutil.cpu_count(logical=True) if psutil else 1
    vm = psutil.virtual_memory() if psutil else None
    ram_used_gb = round(vm.used / (1024**3), 1) if vm else 0.0
    ram_total_gb = round(vm.total / (1024**3), 1) if vm else 0.0
    active_reminders = db.get_active_journal_reminders()

    try:
        import telemetry_daemon
        total_session_keys = telemetry_daemon.get_session_keystrokes()
    except Exception:
        total_session_keys = 0

    return {
        "cpu_usage":            cpu,
        "cpu_last_updated":     cpu_last_up,
        "cpu_next_update":      cpu_next_up,
        "cpu_mins_left":        cpu_mins_left,
        "ram_usage":            ram,
        "ram_last_updated":     ram_last_up,
        "ram_next_update":      ram_next_up,
        "ram_mins_left":        ram_mins_left,
        "burnout_risk":         burnout,
        "burnout_mins_left":    b_mins_left,
        "system_health":        health,
        "health_mins_left":     b_mins_left,
        "active_tasks":         active_tasks,
        "background_processes": bg_procs,
        "memory_leaks":         mem_leaks,
        "attention_consumers":  consumers,
        "recent_telemetry":     recent_telemetry,
        "cpu_cores":            cpu_cores,
        "ram_used_gb":          ram_used_gb,
        "ram_total_gb":         ram_total_gb,
        "active_reminders":     active_reminders,
        "total_session_keys":   total_session_keys,
    }

