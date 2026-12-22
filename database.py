import configparser
import os
import sqlite3
import sys
from datetime import datetime

def get_app_dir():
    """Finds the exact folder where the script or compiled .exe lives."""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

APP_DIR = get_app_dir()
CONFIG_PATH = os.path.join(APP_DIR, "config.ini")
IMAGE_DIR = os.path.join(APP_DIR, "images")
MANUAL_DIR = os.path.join(APP_DIR, "manuals")

os.makedirs(IMAGE_DIR, exist_ok=True)
os.makedirs(MANUAL_DIR, exist_ok=True)

class Database:
    def __init__(self):
        self.config = configparser.ConfigParser()
        self.config.read(CONFIG_PATH)
        self.mode = self.config.get("app", "mode", fallback="local")
        self.init_db()

    def get_connection(self):
        if self.mode == "network":
            import psycopg2
            db = self.config["database"]
            return psycopg2.connect(
                host=db["host"],
                port=db["port"],
                dbname=db["dbname"],
                user=db["user"],
                password=db["password"],
                connect_timeout=5
            )
        else:
            db_name = self.config.get("local", "db_name", fallback="local_test.db")
            db_path = os.path.join(APP_DIR, db_name)
            return sqlite3.connect(db_path)

    def _execute(self, query, params=(), fetch=False):
        """Internal helper to run queries across either SQLite or PostgreSQL."""
        if self.mode == "local":
            query = query.replace("%s", "?")

        conn = self.get_connection()
        cur = conn.cursor()
        cur.execute(query, params)

        result = cur.fetchall() if fetch else None
        conn.commit()
        cur.close()
        conn.close()
        return result

    def init_db(self):
        """Creates all required tables if they do not exist yet."""
        if self.mode == "network":
            id_col = "id SERIAL PRIMARY KEY"
        else:
            id_col = "id INTEGER PRIMARY KEY AUTOINCREMENT"

        self._execute(f"""
            CREATE TABLE IF NOT EXISTS work_orders (
                {id_col},
                title TEXT NOT NULL,
                asset TEXT NOT NULL,
                priority TEXT DEFAULT 'Medium',
                status TEXT DEFAULT 'Open',
                due_date TEXT,
                description TEXT,
                image_filename TEXT,
                created_at TEXT,
                completed_at TEXT
            )
        """)

        self._execute(f"""
            CREATE TABLE IF NOT EXISTS equipment (
                {id_col},
                asset_name TEXT NOT NULL UNIQUE,
                department TEXT,
                manufacturer TEXT,
                model TEXT,
                serial_number TEXT,
                notes TEXT,
                image_filename TEXT,
                manual_filename TEXT,
                created_at TEXT
            )
        """)

        try:
            self._execute("ALTER TABLE equipment ADD COLUMN manual_filename TEXT")
        except Exception:
            pass

    def add_equipment(self, asset_name, department, manufacturer, model, serial_number, notes, image_filename="", manual_filename=""):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        query = """
            INSERT INTO equipment 
            (asset_name, department, manufacturer, model, serial_number, notes, image_filename, manual_filename, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        self._execute(query, (asset_name, department, manufacturer, model, serial_number, notes, image_filename, manual_filename, now))

    def get_all_equipment(self, search_query=""):
        query = """
            SELECT id, asset_name, department, manufacturer, model, serial_number, notes, image_filename, manual_filename, created_at
            FROM equipment WHERE 1=1
        """
        params = []
        if search_query:
            query += " AND (asset_name LIKE %s OR department LIKE %s OR manufacturer LIKE %s OR serial_number LIKE %s)"
            wildcard = f"%{search_query}%"
            params.extend([wildcard, wildcard, wildcard, wildcard])

        query += " ORDER BY asset_name ASC"
        return self._execute(query, tuple(params), fetch=True)

    def create_work_order(self, title, asset, priority, due_date, description, image_filename=""):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        query = """
            INSERT INTO work_orders 
            (title, asset, priority, status, due_date, description, image_filename, created_at)
            VALUES (%s, %s, %s, 'Open', %s, %s, %s, %s)
        """
        self._execute(query, (title, asset, priority, due_date, description, image_filename, now))

    def get_work_orders(self, status_filter=None, search_query=""):
        query = "SELECT id, title, asset, priority, status, due_date, description, image_filename, created_at, completed_at FROM work_orders WHERE 1=1"
        params = []

        if status_filter and status_filter != "All":
            query += " AND status = %s"
            params.append(status_filter)

        if search_query:
            query += " AND (title LIKE %s OR asset LIKE %s)"
            wildcard = f"%{search_query}%"
            params.extend([wildcard, wildcard])

        query += " ORDER BY id DESC"
        return self._execute(query, tuple(params), fetch=True)

    def complete_work_order(self, wo_id):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        query = "UPDATE work_orders SET status = 'Completed', completed_at = %s WHERE id = %s"
        self._execute(query, (now, wo_id))

    def get_dashboard_stats(self):
        today = datetime.now().strftime("%Y-%m-%d")
        open_count = self._execute("SELECT COUNT(*) FROM work_orders WHERE status = 'Open'", fetch=True)[0][0]
        completed_count = self._execute("SELECT COUNT(*) FROM work_orders WHERE status = 'Completed'", fetch=True)[0][0]
        overdue_count = self._execute(
            "SELECT COUNT(*) FROM work_orders WHERE status = 'Open' AND due_date != '' AND due_date < %s",
            (today,), fetch=True
        )[0][0]
        return {
            "open": open_count,
            "completed": completed_count,
            "overdue": overdue_count
        }
