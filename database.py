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
        self.ensure_meter_columns()
        rows = self._execute(
            """SELECT id, title, asset_name, frequency_days, priority, next_due_date, steps_text,
                      COALESCE(interval_type, 'Days'), COALESCE(frequency_hours, 0), COALESCE(next_due_hours, 0)
               FROM pm_templates WHERE id = %s""",
            (pm_id,), fetch=True
        )
        if not rows:
            return
        _, title, asset_name, freq_days, priority, due_date, steps_text, int_type, freq_hrs, due_hrs = rows[0]

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if int_type == "Hours":
            wo_due = datetime.now().strftime("%m/%d/%Y")
            desc = f"Scheduled Meter PM (Every {freq_hrs:g} hrs — Triggered at {due_hrs:g} hrs)"
        else:
            wo_due = due_date
            desc = f"Scheduled Preventative Maintenance (Every {freq_days} days)"

        conn = self.get_connection()
        cur = conn.cursor()
        if self.mode == "network":
            cur.execute(
                """INSERT INTO work_orders (title, asset, priority, status, due_date, description, pm_template_id, created_at)
                   VALUES (%s, %s, %s, 'Open', %s, %s, %s, %s) RETURNING id""",
                (f"[PM] {title}", asset_name, priority, wo_due, desc, pm_id, now)
            )
            new_wo_id = cur.fetchone()[0]
        else:
            cur.execute(
                """INSERT INTO work_orders (title, asset, priority, status, due_date, description, pm_template_id, created_at)
                   VALUES (?, ?, ?, 'Open', ?, ?, ?, ?)""",
                (f"[PM] {title}", asset_name, priority, wo_due, desc, pm_id, now)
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

        if int_type == "Hours":
            cur_meter = self.get_machine_hours(asset_name)
            base_hrs = max(float(due_hrs), cur_meter)
            next_hrs = base_hrs + float(freq_hrs)
            self._execute("UPDATE pm_templates SET next_due_hours = %s WHERE id = %s", (next_hrs, pm_id))
        else:
            base_dt = self.parse_date(due_date) or datetime.now()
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
        for tbl in ("work_order_steps", "work_order_parts", "work_order_labor"):
            try:
                self._execute(f"DELETE FROM {tbl} WHERE work_order_id = %s", (wo_id,))
            except Exception:
                pass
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

        # Upcoming PM templates (Days due within 14 days OR Hours within 50 hrs)
        all_pms = self.get_all_pm_templates_full()
        upcoming_pms = []
        for pm in all_pms:
            int_type = pm[7]
            if int_type == "Hours":
                cur_m = self.get_machine_hours(pm[2])
                if cur_m >= (float(pm[9]) - 50):
                    upcoming_pms.append(pm)
            else:
                pm_dt = self.parse_date(pm[5])
                if pm_dt and (pm_dt - today).days <= 14:
                    upcoming_pms.append(pm)

        return sorted_wos, upcoming_pms

    # ---------------- INVENTORY, PARTS COST & LABOR HOURS ---------------- #

    def ensure_cost_and_labor_tables(self):
        id_col = "id SERIAL PRIMARY KEY" if self.mode == "network" else "id INTEGER PRIMARY KEY AUTOINCREMENT"
        self._execute(f"""
            CREATE TABLE IF NOT EXISTS inventory_parts (
                {id_col},
                part_name TEXT NOT NULL,
                part_number TEXT,
                unit_cost REAL DEFAULT 0.0,
                notes TEXT,
                created_at TEXT
            )
        """)
        self._execute(f"""
            CREATE TABLE IF NOT EXISTS work_order_parts (
                {id_col},
                work_order_id INTEGER NOT NULL,
                part_name TEXT NOT NULL,
                part_number TEXT,
                quantity REAL DEFAULT 1.0,
                unit_cost REAL DEFAULT 0.0
            )
        """)
        self._execute(f"""
            CREATE TABLE IF NOT EXISTS work_order_labor (
                {id_col},
                work_order_id INTEGER NOT NULL,
                tech_name TEXT NOT NULL,
                hours REAL DEFAULT 0.0,
                logged_at TEXT
            )
        """)

    # Parts Catalog CRUD
    def add_catalog_part(self, part_name, part_number, unit_cost, notes):
        self.ensure_cost_and_labor_tables()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._execute(
            "INSERT INTO inventory_parts (part_name, part_number, unit_cost, notes, created_at) VALUES (%s, %s, %s, %s, %s)",
            (part_name, part_number, float(unit_cost), notes, now)
        )

    def get_catalog_parts(self, search_query=""):
        self.ensure_cost_and_labor_tables()
        query = "SELECT id, part_name, part_number, unit_cost, notes, created_at FROM inventory_parts WHERE 1=1"
        params = []
        if search_query:
            query += " AND (part_name LIKE %s OR part_number LIKE %s OR notes LIKE %s)"
            w = f"%{search_query}%"
            params.extend([w, w, w])
        query += " ORDER BY part_name ASC"
        return self._execute(query, tuple(params), fetch=True)

    def update_catalog_part(self, part_id, part_name, part_number, unit_cost, notes):
        self.ensure_cost_and_labor_tables()
        self._execute(
            "UPDATE inventory_parts SET part_name = %s, part_number = %s, unit_cost = %s, notes = %s WHERE id = %s",
            (part_name, part_number, float(unit_cost), notes, part_id)
        )

    def delete_catalog_part(self, part_id):
        self.ensure_cost_and_labor_tables()
        self._execute("DELETE FROM inventory_parts WHERE id = %s", (part_id,))

    # Work Order Parts & Costs
    def add_wo_part(self, wo_id, part_name, part_number, quantity, unit_cost):
        self.ensure_cost_and_labor_tables()
        self._execute(
            "INSERT INTO work_order_parts (work_order_id, part_name, part_number, quantity, unit_cost) VALUES (%s, %s, %s, %s, %s)",
            (wo_id, part_name, part_number, float(quantity), float(unit_cost))
        )

    def get_wo_parts(self, wo_id):
        self.ensure_cost_and_labor_tables()
        return self._execute(
            "SELECT id, part_name, part_number, quantity, unit_cost FROM work_order_parts WHERE work_order_id = %s ORDER BY id ASC",
            (wo_id,), fetch=True
        )

    def delete_wo_part(self, row_id):
        self.ensure_cost_and_labor_tables()
        self._execute("DELETE FROM work_order_parts WHERE id = %s", (row_id,))

    # Work Order Technician Labor Hours
    def add_wo_labor(self, wo_id, tech_name, hours):
        self.ensure_cost_and_labor_tables()
        now = datetime.now().strftime("%m/%d/%Y")
        self._execute(
            "INSERT INTO work_order_labor (work_order_id, tech_name, hours, logged_at) VALUES (%s, %s, %s, %s)",
            (wo_id, tech_name, float(hours), now)
        )

    def get_wo_labor(self, wo_id):
        self.ensure_cost_and_labor_tables()
        return self._execute(
            "SELECT id, tech_name, hours, logged_at FROM work_order_labor WHERE work_order_id = %s ORDER BY id ASC",
            (wo_id,), fetch=True
        )

    def delete_wo_labor(self, row_id):
        self.ensure_cost_and_labor_tables()
        self._execute("DELETE FROM work_order_labor WHERE id = %s", (row_id,))

    # ---------------- DOWNTIME & MTTR KPI METHODS ---------------- #

    def ensure_downtime_column(self):
        try:
            self._execute("ALTER TABLE work_orders ADD COLUMN downtime_hours REAL DEFAULT 0.0")
        except Exception:
            pass

    def update_wo_downtime(self, wo_id, downtime_hours):
        self.ensure_downtime_column()
        self._execute(
            "UPDATE work_orders SET downtime_hours = %s WHERE id = %s",
            (float(downtime_hours), wo_id)
        )

    def get_wo_downtime(self, wo_id):
        self.ensure_downtime_column()
        rows = self._execute("SELECT downtime_hours FROM work_orders WHERE id = %s", (wo_id,), fetch=True)
        if rows and rows[0][0] is not None:
            return float(rows[0][0])
        return 0.0

    def get_downtime_kpis(self, asset_filter="All Machines"):
        """Calculates Total Downtime, PM Downtime, and Mean Time to Repair (MTTR)."""
        self.ensure_downtime_column()
        query = "SELECT title, asset, status, pm_template_id, downtime_hours FROM work_orders WHERE 1=1"
        params = []
        if asset_filter and asset_filter != "All Machines":
            query += " AND asset = %s"
            params.append(asset_filter)

        rows = self._execute(query, tuple(params), fetch=True)

        total_downtime = 0.0
        pm_downtime = 0.0
        repair_downtimes = []

        for title, asset, status, pm_id, dt_hrs in rows:
            hrs = float(dt_hrs) if dt_hrs else 0.0
            total_downtime += hrs

            is_pm = (pm_id is not None) or (title and title.strip().startswith("[PM]"))
            if is_pm:
                pm_downtime += hrs
            else:
                if status == "Completed" and hrs > 0:
                    repair_downtimes.append(hrs)

        mttr = (sum(repair_downtimes) / len(repair_downtimes)) if repair_downtimes else 0.0
        return {
            "total_downtime": round(total_downtime, 2),
            "pm_downtime": round(pm_downtime, 2),
            "repair_downtime": round(total_downtime - pm_downtime, 2),
            "mttr": round(mttr, 2),
            "repair_count": len(repair_downtimes)
        }

    # ---------------- AUTO-PM GENERATION & MACHINE HISTORY ---------------- #

    def auto_generate_due_pms(self, lead_days=3, lead_hours=25):
        """Automatically generates active work orders for Days-based or Hours-based PMs coming due."""
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        schedules = self.get_all_pm_templates_full()
        generated_titles = []

        for pm in schedules:
            pm_id, title, asset_name, freq_days, priority, next_due, steps_text, int_type, freq_hrs, due_hrs = pm
            if int_type == "Hours":
                cur_hrs = self.get_machine_hours(asset_name)
                if cur_hrs >= (float(due_hrs) - lead_hours):
                    self.generate_wo_from_pm(pm_id)
                    generated_titles.append(f"{title} ({asset_name} @ {due_hrs:g} hrs)")
            else:
                due_dt = self.parse_date(next_due)
                if due_dt and (due_dt - today).days <= lead_days:
                    self.generate_wo_from_pm(pm_id)
                    generated_titles.append(f"{title} ({asset_name})")

        return generated_titles

    def get_equipment_history(self, asset_name):
        """Returns all work orders for a specific machine ordered newest first."""
        self.ensure_downtime_column()
        return self._execute(
            """SELECT id, title, priority, status, due_date, completed_at, downtime_hours, description
               FROM work_orders WHERE asset = %s ORDER BY id DESC""",
            (asset_name,), fetch=True
        )

    # ---------------- WORK ORDER DUE-SOON & OVERDUE ALERTS ---------------- #

    def get_due_soon_work_orders(self, lead_days=1):
        """Returns Open work orders that are overdue or due within lead_days (default: today or tomorrow)."""
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        open_orders = self._execute(
            "SELECT id, title, asset, priority, status, due_date, description, image_filename, created_at, completed_at FROM work_orders WHERE status = 'Open'",
            fetch=True
        )
        urgent = []
        for row in open_orders:
            dt = self.parse_date(row[5])
            if dt is not None:
                days_diff = (dt - today).days
                if days_diff <= lead_days:
                    urgent.append((days_diff, row))
        # Sort most overdue first
        urgent.sort(key=lambda item: item[0])
        return [item[1] for item in urgent]

    def get_equipment_by_name(self, asset_name):
        """Fetches a single machine's details (including manual_filename) by exact asset_name."""
        rows = self._execute(
            """SELECT id, asset_name, department, manufacturer, model, serial_number, notes, image_filename, manual_filename, created_at
               FROM equipment WHERE asset_name = %s""",
            (asset_name,), fetch=True
        )
        return rows[0] if rows else None

    # ---------------- HOURS-BASED PM & METER TRACKING ---------------- #

    def ensure_meter_columns(self):
        for stmt in [
            "ALTER TABLE equipment ADD COLUMN current_hours REAL DEFAULT 0.0",
            "ALTER TABLE pm_templates ADD COLUMN interval_type TEXT DEFAULT 'Days'",
            "ALTER TABLE pm_templates ADD COLUMN frequency_hours REAL DEFAULT 0.0",
            "ALTER TABLE pm_templates ADD COLUMN next_due_hours REAL DEFAULT 0.0"
        ]:
            try:
                self._execute(stmt)
            except Exception:
                pass

    def get_machine_hours(self, asset_name):
        self.ensure_meter_columns()
        rows = self._execute("SELECT current_hours FROM equipment WHERE asset_name = %s", (asset_name,), fetch=True)
        if rows and rows[0][0] is not None:
            return float(rows[0][0])
        return 0.0

    def update_machine_hours(self, asset_name, new_hours):
        self.ensure_meter_columns()
        self._execute("UPDATE equipment SET current_hours = %s WHERE asset_name = %s", (float(new_hours), asset_name))

    def save_pm_full(self, pm_id, title, asset_name, interval_type, freq_val, priority, next_due_date, next_due_hours, steps_list):
        self.ensure_meter_columns()
        steps_text = "\n".join(steps_list)
        freq_days = int(freq_val) if interval_type == "Days" else 0
        freq_hrs = float(freq_val) if interval_type == "Hours" else 0.0
        due_date_str = next_due_date if interval_type == "Days" else ""
        due_hrs_val = float(next_due_hours) if interval_type == "Hours" else 0.0

        if pm_id is None:
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self._execute(
                """INSERT INTO pm_templates
                   (title, asset_name, frequency_days, priority, next_due_date, steps_text, created_at, interval_type, frequency_hours, next_due_hours)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (title, asset_name, freq_days, priority, due_date_str, steps_text, now, interval_type, freq_hrs, due_hrs_val)
            )
        else:
            self._execute(
                """UPDATE pm_templates
                   SET title = %s, asset_name = %s, frequency_days = %s, priority = %s, next_due_date = %s,
                       steps_text = %s, interval_type = %s, frequency_hours = %s, next_due_hours = %s
                   WHERE id = %s""",
                (title, asset_name, freq_days, priority, due_date_str, steps_text, interval_type, freq_hrs, due_hrs_val, pm_id)
            )

    def get_all_pm_templates_full(self):
        self.ensure_meter_columns()
        return self._execute(
            """SELECT id, title, asset_name, frequency_days, priority, next_due_date, steps_text,
                      COALESCE(interval_type, 'Days'), COALESCE(frequency_hours, 0), COALESCE(next_due_hours, 0)
               FROM pm_templates ORDER BY id DESC""",
            fetch=True
        )
