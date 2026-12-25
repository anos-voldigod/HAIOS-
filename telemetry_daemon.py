"""
Background thread that collects keyboard activity, idle time, and app usage on Windows.
"""

import time
import ctypes
import os
import logging
import threading
import sys

import database as db

logger = logging.getLogger(__name__)

# Detect OS
is_windows = sys.platform.startswith("win")

# Try to import pynput
try:
    from pynput import keyboard
    has_pynput = True
except (ImportError, ModuleNotFoundError, Exception) as e:
    keyboard = None
    has_pynput = False
    logger.warning("pynput is not installed or could not be loaded: %s. Keyboard telemetry will be disabled.", e)

# ─── Windows Ctypes Structures ──────────────────────────────────────────────

class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


# ─── State Management ────────────────────────────────────────────────────────

_keystroke_count = 0 
_total_keystrokes_session = 0
_keystroke_lock = threading.Lock()

_daemon_thread = None
_daemon_lock = threading.Lock()
_should_run = False


# ─── Event Callbacks ─────────────────────────────────────────────────────────

def _on_press(key):
    global _keystroke_count, _total_keystrokes_session
    with _keystroke_lock:
        _keystroke_count += 1
        _total_keystrokes_session += 1


def get_session_keystrokes() -> int:
    """Return total keystrokes detected during current session."""
    global _total_keystrokes_session
    with _keystroke_lock:
        return _total_keystrokes_session


# ─── Keyboard Hook Setup ─────────────────────────────────────────────────────

_listener = None


def _start_keyboard_listener() -> None:
    """Start the keyboard listener hook if supported and not already active."""
    global _listener
    if not (is_windows and has_pynput and keyboard is not None):
        return
    if _listener is not None and _listener.is_alive():
        return
    try:
        _listener = keyboard.Listener(on_press=_on_press)
        _listener.start()
        logger.info("Telemetry keyboard listener started.")
    except Exception as e:
        logger.warning("Failed to start keyboard listener: %s. Keyboard stats will read 0.", e)
        _listener = None


def _stop_keyboard_listener() -> None:
    """Stop the keyboard listener hook if it is currently running."""
    global _listener
    if _listener is not None:
        try:
            _listener.stop()
            logger.info("Telemetry keyboard listener stopped.")
        except Exception as e:
            logger.debug("Error stopping keyboard listener: %s", e)
        _listener = None


from datetime import datetime, timedelta

try:
    import psutil
except ImportError:
    psutil = None

# Notification libraries
try:
    from winotify import Notification, audio
    has_winotify = True
except ImportError:
    has_winotify = False


def send_desktop_notification(title: str, message: str) -> bool:
    """Send a native Windows desktop notification if supported."""
    if not is_windows:
        return False
    try:
        if has_winotify:
            toast = Notification(app_id="HAIOS Cognitive OS", title=title, msg=message)
            toast.set_audio(audio.Default, loop=False)
            toast.show()
            return True
    except Exception as e:
        logger.debug("winotify notification error: %s", e)
    try:
        from win10toast import ToastNotifier
        toaster = ToastNotifier()
        toaster.show_toast(title, message, duration=5, threaded=True)
        return True
    except Exception as e:
        logger.debug("win10toast notification error: %s", e)
    return False


# ─── Telemetry Functions ──────────────────────────────────────────────────────

def _get_idle_time() -> float:
    """Return idle time of the laptop in seconds using accurate Windows ticks."""
    if not is_windows:
        return 0.0
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.GetTickCount.restype = ctypes.c_uint32
        lii = LASTINPUTINFO()
        lii.cbSize = ctypes.sizeof(lii)
        if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
            ticks = kernel32.GetTickCount()
            diff = (ticks - lii.dwTime) & 0xFFFFFFFF
            return round(diff / 1000.0, 2)
    except Exception as e:
        logger.debug("Failed to get Windows idle time: %s", e)
    return 0.0


def _get_active_app() -> tuple:
    """Return the executable name and pid of the active foreground application."""
    if not is_windows:
        return "Non-Windows OS", 0
    try:
        # Attach thread to user input desktop so background thread can read active window
        hdesk = ctypes.windll.user32.OpenInputDesktop(0, False, 0x01FF)
        if hdesk:
            ctypes.windll.user32.SetThreadDesktop(hdesk)

        hwnd = ctypes.windll.user32.GetForegroundWindow()
        if not hwnd:
            return "Idle", 0

        pid = ctypes.c_ulong()
        ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return "Idle", 0

        # Try psutil first for high fidelity process name
        if psutil is not None:
            try:
                proc = psutil.Process(pid.value)
                return proc.name(), pid.value
            except Exception:
                pass

        # Fallback to Win32 QueryFullProcessImageNameW
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        h_process = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
        if not h_process:
            return "Unknown", pid.value

        buf_size = 260
        buf = ctypes.create_unicode_buffer(buf_size)
        size = ctypes.c_ulong(buf_size)
        if ctypes.windll.kernel32.QueryFullProcessImageNameW(h_process, 0, buf, ctypes.byref(size)):
            path = buf.value
            process_name = os.path.basename(path)
        else:
            process_name = "Unknown"

        ctypes.windll.kernel32.CloseHandle(h_process)
        return process_name, pid.value
    except Exception as e:
        logger.debug("Failed to get active Windows app: %s", e)
        return "Unknown", 0


def _get_system_metrics() -> tuple[float, float]:
    """Return real-time (cpu_percent, ram_percent) from system hardware."""
    if psutil is None:
        return 0.0, 0.0
    try:
        cpu = psutil.cpu_percent(interval=None)
        # If CPU reads 100% or 0% due to instantaneous delta glitch, re-sample over a solid 150ms window
        if cpu >= 99.0 or cpu <= 0.0:
            cpu = psutil.cpu_percent(interval=0.15)
        ram = psutil.virtual_memory().percent
        return round(float(cpu), 1), round(float(ram), 1)
    except Exception as e:
        logger.debug("Error getting system metrics: %s", e)
        return 0.0, 0.0


def _check_journal_reminders():
    """Check active journal reminders and notify if 60 minutes have elapsed."""
    try:
        active_reminders = db.get_active_journal_reminders()
        now = datetime.now()
        for rem in active_reminders:
            next_due_str = rem.get("next_remind_at", "")
            if not next_due_str:
                continue
            next_due = datetime.fromisoformat(next_due_str)
            if now >= next_due:
                # Due for reminder!
                interval = rem.get("interval_minutes", 60)
                snippet = rem["content"][:40] + ("…" if len(rem["content"]) > 40 else "")
                remind_num = rem.get("remind_count", 0) + 1
                msg = f"⏰ 60-Min Journal Follow-Up: Time to review & complete your goals for: '{snippet}' (Reminder #{remind_num})"
                
                # Add to DB notifications
                db.add_notification(msg, "warning")
                
                # Send Windows desktop notification
                send_desktop_notification("⏰ HAIOS Journal Reminder", f"Follow-up: Complete your tasks for '{snippet}'")
                
                # Advance next reminder schedule by interval_minutes
                next_remind_time = (now + timedelta(minutes=interval)).isoformat()
                db.update_journal_reminder_sent(rem["id"], next_remind_time)
                logger.info("Dispatched 60-min reminder for journal #%d", rem["id"])
    except Exception as e:
        logger.error("Error checking journal reminders: %s", e)


# ─── Main Thread Loop ────────────────────────────────────────────────────────

def _telemetry_loop(interval: float = 30.0):
    global _keystroke_count, _should_run, _listener
    logger.info("Telemetry collection loop initiated.")

    db.init_db()

    while _should_run:
        try:
            # Sleep in 100ms segments to remain responsive to daemon shutdown
            for _ in range(int(interval * 10)):
                if not _should_run:
                    break
                time.sleep(0.1)

            if not _should_run:
                break

            # Self-healing: ensure keyboard listener hook is active
            if is_windows and has_pynput and keyboard is not None:
                if _listener is None or not _listener.is_alive():
                    try:
                        _listener = keyboard.Listener(on_press=_on_press)
                        _listener.start()
                        logger.info("Keyboard hook auto-restarted.")
                    except Exception as e:
                        logger.debug("Listener hook restart failed: %s", e)

            # Fetch inputs - accurately retain every keystroke without discarding
            with _keystroke_lock:
                keys = _keystroke_count
                _keystroke_count = 0

            idle_time = _get_idle_time()
            active_app, pid = _get_active_app()
            system_cpu, system_ram = _get_system_metrics()

            # Log real-time telemetry to DB
            db.save_telemetry_log(keys, idle_time, active_app, pid, system_cpu, system_ram)

            # Check and fire recurring 60-min journal reminders
            _check_journal_reminders()

        except Exception as e:
            logger.error("Error in telemetry collection loop: %s", e)


# ─── Public API ─────────────────────────────────────────────────────────────

def is_running() -> bool:
    """Return True if the background telemetry daemon is actively running."""
    with _daemon_lock:
        return bool(_should_run and _daemon_thread is not None and _daemon_thread.is_alive())


def start_telemetry_daemon():
    """Start the background telemetry thread and keyboard listener if not already running."""
    global _daemon_thread, _should_run
    with _daemon_lock:
        _should_run = True
        _start_keyboard_listener()
        if _daemon_thread is None or not _daemon_thread.is_alive():
            _daemon_thread = threading.Thread(target=_telemetry_loop, daemon=True)
            _daemon_thread.start()
            logger.info("Telemetry background daemon started.")


def stop_telemetry_daemon():
    """Stop the background telemetry thread and keyboard listener."""
    global _should_run, _daemon_thread
    with _daemon_lock:
        _should_run = False
        thread = _daemon_thread
        _daemon_thread = None
    _stop_keyboard_listener()
    if thread:
        thread.join(timeout=2.0)
        logger.info("Telemetry background daemon stopped.")


def test_telemetry():
    """Quick diagnostic prints for testing."""
    print("Testing local telemetry capture...")
    print(f"Idle time: {round(_get_idle_time(), 2)}s")
    print(f"Active App: {_get_active_app()}")
    print("Collecting keystrokes for 3 seconds, start typing now:")
    time.sleep(3.0)
    print(f"Keystrokes detected: {_keystroke_count}")
