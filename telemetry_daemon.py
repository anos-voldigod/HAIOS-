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
_keystroke_lock = threading.Lock()

_daemon_thread = None
_daemon_lock = threading.Lock()
_should_run = True


# ─── Event Callbacks ─────────────────────────────────────────────────────────

def _on_press(key):
    global _keystroke_count
    with _keystroke_lock:
        _keystroke_count += 1


# ─── Keyboard Hook Setup ─────────────────────────────────────────────────────

_listener = None
if is_windows and has_pynput and keyboard is not None:
    try:
        _listener = keyboard.Listener(on_press=_on_press)
        _listener.start()
        logger.info("Telemetry keyboard listener started.")
    except Exception as e:
        logger.warning("Failed to start keyboard listener: %s. Keyboard stats will read 0.", e)
        _listener = None
else:
    logger.info("Keyboard telemetry disabled (unsupported platform or pynput not installed).")


# ─── Telemetry Functions ──────────────────────────────────────────────────────

def _get_idle_time() -> float:
    """Return idle time of the laptop in seconds."""
    if not is_windows:
        return 0.0
    try:
        lii = LASTINPUTINFO()
        lii.cbSize = ctypes.sizeof(lii)
        if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
            ticks = ctypes.windll.kernel32.GetTickCount()
            diff = ticks - lii.dwTime
            if diff < 0:
                diff = 0
            return diff / 1000.0
    except Exception as e:
        logger.debug("Failed to get Windows idle time: %s", e)
    return 0.0


def _get_active_app() -> tuple:
    """Return the executable name and pid of the active foreground application."""
    if not is_windows:
        return "Non-Windows OS", 0
    try:
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        if not hwnd:
            return "Idle", 0
            
        pid = ctypes.c_ulong()
        ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        h_process = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
        if not h_process:
            return "Idle", pid.value
            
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


# ─── Main Thread Loop ────────────────────────────────────────────────────────

def _telemetry_loop(interval: float = 5.0):
    global _keystroke_count, _should_run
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
                
            # Fetch inputs
            with _keystroke_lock:
                keys = _keystroke_count
                _keystroke_count = 0
                
            idle_time = _get_idle_time()
            active_app, pid = _get_active_app()
            
            # If the user has been physically idle, count key presses during the interval as 0
            if idle_time > interval:
                keys = 0
                
            # Log to DB
            db.save_telemetry_log(keys, idle_time, active_app, pid)
            
        except Exception as e:
            logger.error("Error in telemetry collection loop: %s", e)


# ─── Public API ─────────────────────────────────────────────────────────────

def start_telemetry_daemon():
    """Start the background telemetry thread if it is not already running."""
    global _daemon_thread, _should_run
    with _daemon_lock:
        _should_run = True
        if _daemon_thread is None or not _daemon_thread.is_alive():
            _daemon_thread = threading.Thread(target=_telemetry_loop, daemon=True)
            _daemon_thread.start()
            logger.info("Telemetry background daemon started.")


def stop_telemetry_daemon():
    """Request the background telemetry thread to stop."""
    global _should_run, _daemon_thread
    with _daemon_lock:
        _should_run = False
    if _daemon_thread:
        _daemon_thread.join(timeout=2.0)
        logger.info("Telemetry background daemon stopped.")


def test_telemetry():
    """Quick diagnostic prints for testing."""
    print("Testing local telemetry capture...")
    print(f"Idle time: {round(_get_idle_time(), 2)}s")
    print(f"Active App: {_get_active_app()}")
    print("Collecting keystrokes for 3 seconds, start typing now:")
    time.sleep(3.0)
    print(f"Keystrokes detected: {_keystroke_count}")
