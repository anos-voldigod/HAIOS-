"""
HAIOS – Database Reset Script
Deletes the SQLite database file to clear all dummy tasks, journal entries, metrics, and logs,
allowing you to start fresh with real-time data.
"""

import os
import config

def reset_database():
    db_path = config.DB_PATH
    if os.path.exists(db_path):
        try:
            os.remove(db_path)
            print(f"[SUCCESS] Database at {db_path} has been successfully deleted.")
            print("[INFO] Run 'streamlit run app.py' to initialize a clean, empty database.")
        except Exception as e:
            print(f"[ERROR] Failed to delete database file: {e}")
    else:
        print(f"[INFO] Database file at {db_path} does not exist. It will be initialized empty when you start the app.")

if __name__ == "__main__":
    reset_database()
