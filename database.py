import configparser
import os
import sqlite3
import sys
from datetime import datetime, timedelta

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
        id_col = "id SERIAL PRIMARY KEY" if self.mode == "network" else "id INTEGER PRIMARY KEY AUTOINCREMENT"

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
                pm_template_id INTEGER,
                created_at TEXT,
                completed_at TEXT
            )
        """)
        try:
            self._execute("ALTER TABLE work_orders ADD COLUMN pm_template_id INTEGER")
        except Exception:
            pass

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

        self._execute(f"""
            CREATE TABLE IF NOT EXISTS pm_templates (
                {id_col},
                title TEXT NOT NULL,
                asset_name TEXT NOT NULL,
                frequency_days INTEGER NOT NULL,
                priority TEXT DEFAULT 'Medium',
                next_due_date TEXT NOT NULL,
                steps_text TEXT,
                created_at TEXT
            )
        """)

        self._execute(f"""
            CREATE TABLE IF NOT EXISTS work_order_steps (
                {id_col},
                work_order_id INTEGER NOT NULL,
                step_order INTEGER NOT NULL,
                step_text TEXT NOT NULL,
                is_completed INTEGER DEFAULT 0
            )
        """)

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

    def add_pm_template(self, title, asset_name, frequency_days, priority, next_due_date, steps_list):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        steps_text = "\n".join(steps_list)
        query = """
            INSERT INTO pm_templates (title, asset_name, frequency_days, priority, next_due_date, steps_text, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        self._execute(query, (title, asset_name, frequency_days, priority, next_due_date, steps_text, now))

    def get_all_pm_templates(self):
        return self._execute(
            "SELECT id, title, asset_name, frequency_days, priority, next_due_date, steps_text FROM pm_templates ORDER BY next_due_date ASC",
            fetch=True
        )

    def generate_wo_from_pm(self, pm_id):
        rows = self._execute(
            "SELECT id, title, asset_name, frequency_days, priority, next_due_date, steps_text FROM pm_templates WHERE id = %s",
            (pm_id,), fetch=True
        )
        if not rows:
            return
        _, title, asset_name, freq_days, priority, due_date, steps_text = rows[0]

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        desc = f"Scheduled Preventative Maintenance (Every {freq_days} days)"

        conn = self.get_connection()
        cur = conn.cursor()
        if self.mode == "network":
            cur.execute(
                """INSERT INTO work_orders (title, asset, priority, status, due_date, description, pm_template_id, created_at)
                   VALUES (%s, %s, %s, 'Open', %s, %s, %s, %s) RETURNING id""",
                (f"[PM] {title}", asset_name, priority, due_date, desc, pm_id, now)
            )
            new_wo_id = cur.fetchone()[0]
        else:
            cur.execute(
                """INSERT INTO work_orders (title, asset, priority, status, due_date, description, pm_template_id, created_at)
                   VALUES (?, ?, ?, 'Open', ?, ?, ?, ?)""",
                (f"[PM] {title}", asset_name, priority, due_date, desc, pm_id, now)
            )
            new_wo_id = cur.lastrowid

        steps = [s.strip() for s in (steps_text or "").splitlines() if s.strip()]
        for idx, step in enumerate(steps, start=1):
            q = "INSERT INTO work_order_steps (work_order_id, step_order, step_text, is_completed) VALUES (%s, %s, %s, 0)"
            if self.mode == "local":
                q = q.replace("%s", "?")
            cur.execute(q, (new_wo_id, idx, step))

        conn.commit()
        cur.close()
        conn.close()

        try:
            base_dt = self.parse_date(due_date) or datetime.now()
        except ValueError:
            base_dt = datetime.now()
        next_dt = (base_dt + timedelta(days=int(freq_days))).strftime("%m/%d/%Y")
        self._execute("UPDATE pm_templates SET next_due_date = %s WHERE id = %s", (next_dt, pm_id))

    def get_wo_steps(self, wo_id):
        return self._execute(
            "SELECT id, step_order, step_text, is_completed FROM work_order_steps WHERE work_order_id = %s ORDER BY step_order ASC",
            (wo_id,), fetch=True
        )

    def toggle_wo_step(self, step_id, is_completed):
        self._execute(
            "UPDATE work_order_steps SET is_completed = %s WHERE id = %s",
            (1 if is_completed else 0, step_id)
        )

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

    @staticmethod
    def parse_date(date_str):
        if not date_str:
            return None
        for fmt in ("%m/%d/%Y", "%Y-%m-%d"):
            try:
                return datetime.strptime(date_str.strip(), fmt)
            except ValueError:
                continue
        return None

    def get_dashboard_stats(self):
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        open_orders = self._execute("SELECT id, title, asset, priority, due_date FROM work_orders WHERE status = 'Open'", fetch=True)
        completed_count = self._execute("SELECT COUNT(*) FROM work_orders WHERE status = 'Completed'", fetch=True)[0][0]
        overdue_count = 0
        for row in open_orders:
            dt = self.parse_date(row[4])
            if dt and dt < today:
                overdue_count += 1
        return {
            "open": len(open_orders),
            "completed": completed_count,
            "overdue": overdue_count
        }

    # ---------------- STEP 8: UPDATE & DELETE METHODS ---------------- #

    def update_equipment(self, eq_id, asset_name, department, manufacturer, model, serial_number, notes, image_filename, manual_filename):
        query = """
            UPDATE equipment
            SET asset_name = %s, department = %s, manufacturer = %s, model = %s,
                serial_number = %s, notes = %s, image_filename = %s, manual_filename = %s
            WHERE id = %s
        """
        self._execute(query, (asset_name, department, manufacturer, model, serial_number, notes, image_filename, manual_filename, eq_id))

    def delete_equipment(self, eq_id):
        self._execute("DELETE FROM equipment WHERE id = %s", (eq_id,))

    def update_work_order(self, wo_id, title, asset, priority, status, due_date, description, image_filename, steps_list=None):
        query = """
            UPDATE work_orders
            SET title = %s, asset = %s, priority = %s, status = %s,
                due_date = %s, description = %s, image_filename = %s
            WHERE id = %s
        """
        self._execute(query, (title, asset, priority, status, due_date, description, image_filename, wo_id))

        if steps_list is not None:
            self._execute("DELETE FROM work_order_steps WHERE work_order_id = %s", (wo_id,))
            for idx, step in enumerate(steps_list, start=1):
                self._execute(
                    "INSERT INTO work_order_steps (work_order_id, step_order, step_text, is_completed) VALUES (%s, %s, %s, 0)",
                    (wo_id, idx, step)
                )

    def delete_work_order(self, wo_id):
        self._execute("DELETE FROM work_order_steps WHERE work_order_id = %s", (wo_id,))
        self._execute("DELETE FROM work_orders WHERE id = %s", (wo_id,))

    def update_pm_template(self, pm_id, title, asset_name, frequency_days, priority, next_due_date, steps_list):
        steps_text = "\n".join(steps_list)
        query = """
            UPDATE pm_templates
            SET title = %s, asset_name = %s, frequency_days = %s, priority = %s,
                next_due_date = %s, steps_text = %s
            WHERE id = %s
        """
        self._execute(query, (title, asset_name, frequency_days, priority, next_due_date, steps_text, pm_id))

    def delete_pm_template(self, pm_id):
        self._execute("DELETE FROM pm_templates WHERE id = %s", (pm_id,))

    # ---------------- DASHBOARD ACTION TABLE METHODS ---------------- #

    def get_dashboard_action_items(self):
        """Returns open work orders sorted by due date, plus PM schedules due soon."""
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

        open_wos = self._execute(
            "SELECT id, title, asset, priority, status, due_date, description, image_filename, created_at, completed_at FROM work_orders WHERE status = 'Open'",
            fetch=True
        )

        # Sort open work orders: Overdue/earliest due dates first, no-due-date last
        def wo_sort_key(row):
            dt = self.parse_date(row[5])
            return (0, dt) if dt else (1, datetime.max)

        sorted_wos = sorted(open_wos, key=wo_sort_key)

        # Upcoming PM templates due within 14 days (or already overdue)
        all_pms = self.get_all_pm_templates()
        upcoming_pms = []
        for pm in all_pms:
            pm_dt = self.parse_date(pm[5])
            if pm_dt and (pm_dt - today).days <= 14:
                upcoming_pms.append(pm)

        return sorted_wos, upcoming_pms
