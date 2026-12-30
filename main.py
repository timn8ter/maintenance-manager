import os
from datetime import datetime
from tkinter import filedialog, messagebox
import customtkinter as ctk
from PIL import Image
from database import Database
from history_view import HistoryView
from equipment_view import EquipmentView
from pm_view import PMView
from inventory_view import InventoryView
from metrics_view import MetricsView
from image_helpers import copy_images_to_storage, serialize_image_list

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

class MaintenanceApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Maintenance Manager (CMMS)")
        self.geometry("1120x740")
        self.minsize(960, 640)

        self.db = Database()
        self.selected_image_paths = []
        self.current_page = "dashboard"

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Left Sidebar
        self.sidebar = ctk.CTkFrame(self, width=220, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_rowconfigure(9, weight=1)

        self.logo_label = ctk.CTkLabel(
            self.sidebar, text="🔧 CMMS", font=ctk.CTkFont(size=22, weight="bold")
        )
        self.logo_label.grid(row=0, column=0, padx=20, pady=(25, 20))

        self.btn_dashboard = ctk.CTkButton(
            self.sidebar, text="Dashboard", height=40, command=self.show_dashboard
        )
        self.btn_dashboard.grid(row=1, column=0, padx=20, pady=8, sticky="ew")

        self.btn_new_wo = ctk.CTkButton(
            self.sidebar, text="+ New Work Order", height=40, command=self.show_create_wo
        )
        self.btn_new_wo.grid(row=2, column=0, padx=20, pady=8, sticky="ew")

        self.btn_history = ctk.CTkButton(
            self.sidebar, text="Work Orders & History", height=40, command=self.show_history
        )
        self.btn_history.grid(row=3, column=0, padx=20, pady=8, sticky="ew")

        self.btn_pm = ctk.CTkButton(
            self.sidebar, text="PM Schedules", height=40, command=self.show_pm
        )
        self.btn_pm.grid(row=4, column=0, padx=20, pady=8, sticky="ew")

        self.btn_equipment = ctk.CTkButton(
            self.sidebar, text="Equipment Registry", height=40, command=self.show_equipment
        )
        self.btn_equipment.grid(row=5, column=0, padx=20, pady=8, sticky="ew")

        self.btn_inventory = ctk.CTkButton(
            self.sidebar, text="Parts & Costs", height=40, command=self.show_inventory
        )
        self.btn_inventory.grid(row=6, column=0, padx=20, pady=8, sticky="ew")

        self.btn_metrics = ctk.CTkButton(
            self.sidebar, text="KPIs & Downtime", height=40, command=self.show_metrics
        )
        self.btn_metrics.grid(row=7, column=0, padx=20, pady=8, sticky="ew")

        # Theme Switcher
        self.appearance_label = ctk.CTkLabel(self.sidebar, text="Theme:", anchor="w")
        self.appearance_label.grid(row=10, column=0, padx=20, pady=(10, 0), sticky="w")
        self.appearance_menu = ctk.CTkOptionMenu(
            self.sidebar, values=["System", "Dark", "Light"], command=self.change_theme
        )
        self.appearance_menu.grid(row=11, column=0, padx=20, pady=(5, 20), sticky="ew")

        # Right Main Container
        self.main_frame = ctk.CTkFrame(self, corner_radius=10)
        self.main_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)

        self.recent_auto_pms = self.db.auto_generate_due_pms(lead_days=3)
        self.due_soon_wos = self.db.get_due_soon_work_orders(lead_days=1)
        self.show_dashboard()

        startup_msgs = []
        if self.recent_auto_pms:
            startup_msgs.append("AUTO-GENERATED PM WORK ORDERS:\n• " + "\n• ".join(self.recent_auto_pms))
        if self.due_soon_wos:
            due_lines = [f"#{w[0]} {w[1]} [{w[2]}] — Due: {w[5]}" for w in self.due_soon_wos]
            startup_msgs.append("WORK ORDERS OVERDUE OR DUE WITHIN 1 DAY:\n• " + "\n• ".join(due_lines))

        if startup_msgs:
            msg_body = "\n\n".join(startup_msgs)
            self.after(400, lambda: self.show_startup_alert_popup(msg_body))
        self.after(600000, self.auto_refresh_loop)

    def show_startup_alert_popup(self, message_text):
        alert_win = ctk.CTkToplevel(self)
        alert_win.title("Maintenance Alerts")
        alert_win.geometry("520x340")
        alert_win.attributes("-topmost", True)
        alert_win.grab_set()

        ctk.CTkLabel(
            alert_win, text="⚠️ Attention Needed: Maintenance Alerts",
            font=ctk.CTkFont(size=18, weight="bold"), text_color="#d9534f"
        ).pack(anchor="w", padx=20, pady=(18, 10))

        box = ctk.CTkTextbox(alert_win, height=180)
        box.insert("1.0", message_text)
        box.configure(state="disabled")
        box.pack(fill="both", expand=True, padx=20, pady=(0, 15))

        btns = ctk.CTkFrame(alert_win, fg_color="transparent")
        btns.pack(fill="x", padx=20, pady=(0, 15))

        ctk.CTkButton(
            btns, text="View Due / Overdue Jobs", fg_color="#1f6aa5", font=ctk.CTkFont(weight="bold"),
            command=lambda: (alert_win.destroy(), self.show_history(initial_filter="Due / Overdue"))
        ).pack(side="left", fill="x", expand=True, padx=(0, 8))

        ctk.CTkButton(
            btns, text="OK / Dismiss", width=110, fg_color="gray40",
            command=alert_win.destroy
        ).pack(side="right")

    def auto_refresh_loop(self):
        newly_created = self.db.auto_generate_due_pms(lead_days=3)
        if newly_created:
            self.recent_auto_pms = newly_created
        self.due_soon_wos = self.db.get_due_soon_work_orders(lead_days=1)
        if self.current_page == "dashboard":
            self.show_dashboard()
        self.after(600000, self.auto_refresh_loop)

    def clear_main(self):
        for widget in self.main_frame.winfo_children():
            widget.destroy()

    def change_theme(self, new_theme):
        ctk.set_appearance_mode(new_theme)

    # ---------------- DASHBOARD PAGE ---------------- #

    def show_dashboard(self):
        self.current_page = "dashboard"
        self.clear_main()

        top_hdr = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        top_hdr.pack(fill="x", padx=25, pady=(20, 10))

        ctk.CTkLabel(
            top_hdr, text="Maintenance Dashboard", font=ctk.CTkFont(size=26, weight="bold")
        ).pack(side="left")

        ctk.CTkButton(
            top_hdr, text="↻ Refresh", width=95, height=32,
            fg_color=("gray75", "gray28"), command=self.show_dashboard
        ).pack(side="right")

        if getattr(self, "recent_auto_pms", None):
            alert_bar = ctk.CTkFrame(self.main_frame, corner_radius=8, fg_color="#1f6aa5")
            alert_bar.pack(fill="x", padx=25, pady=(0, 8))
            msg = f"🔔 Auto-Generated {len(self.recent_auto_pms)} Scheduled PM Work Order(s): " + ", ".join(self.recent_auto_pms)
            ctk.CTkLabel(alert_bar, text=msg, font=ctk.CTkFont(size=12, weight="bold"), text_color="white", wraplength=760).pack(side="left", padx=12, pady=8)
            ctk.CTkButton(
                alert_bar, text="Dismiss", width=70, height=26, fg_color="#144870",
                command=lambda: (setattr(self, "recent_auto_pms", []), self.show_dashboard())
            ).pack(side="right", padx=10, pady=6)

        if getattr(self, "due_soon_wos", None):
            due_bar = ctk.CTkFrame(self.main_frame, corner_radius=8, fg_color="#c9302c")
            due_bar.pack(fill="x", padx=25, pady=(0, 8))
            due_txt = f"⚠️ {len(self.due_soon_wos)} Open Work Order(s) Overdue or Due Within 1 Day!"
            ctk.CTkLabel(due_bar, text=due_txt, font=ctk.CTkFont(size=13, weight="bold"), text_color="white").pack(side="left", padx=12, pady=8)
            ctk.CTkButton(
                due_bar, text="Dismiss", width=70, height=26, fg_color="#8c1d1a",
                command=lambda: (setattr(self, "due_soon_wos", []), self.show_dashboard())
            ).pack(side="right", padx=(4, 10), pady=6)
            ctk.CTkButton(
                due_bar, text="View Jobs", width=85, height=26, fg_color="#1f6aa5",
                command=lambda: self.show_history(initial_filter="Due / Overdue")
            ).pack(side="right", padx=4, pady=6)

        stats = self.db.get_dashboard_stats()

        cards_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        cards_frame.pack(fill="x", padx=20, pady=5)
        cards_frame.grid_columnconfigure((0, 1, 2), weight=1)

        self._create_stat_card(cards_frame, "Open Work Orders", stats["open"], "#1f6aa5", col=0, target_filter="Open")
        self._create_stat_card(cards_frame, "Overdue Orders", stats["overdue"], "#d9534f", col=1, target_filter="Overdue")
        self._create_stat_card(cards_frame, "Completed Orders", stats["completed"], "#2e8b57", col=2, target_filter="Completed")

        self._build_dashboard_tables()

    def _create_stat_card(self, parent, title, count, color, col, target_filter):
        card = ctk.CTkFrame(parent, corner_radius=12, border_width=2, border_color=color, cursor="hand2")
        card.grid(row=0, column=col, padx=10, pady=8, sticky="nsew")

        lbl_title = ctk.CTkLabel(card, text=title, font=ctk.CTkFont(size=15, weight="bold"), cursor="hand2")
        lbl_title.pack(pady=(12, 2))

        lbl_count = ctk.CTkLabel(
            card, text=str(count), font=ctk.CTkFont(size=36, weight="bold"), text_color=color, cursor="hand2"
        )
        lbl_count.pack(pady=(0, 2))

        lbl_hint = ctk.CTkLabel(card, text="Click to view →", font=ctk.CTkFont(size=12), text_color="gray60", cursor="hand2")
        lbl_hint.pack(pady=(0, 10))

        for widget in (card, lbl_title, lbl_count, lbl_hint):
            widget.bind("<Button-1>", lambda _, f=target_filter: self.show_history(initial_filter=f))

    def _build_dashboard_tables(self):
        sorted_wos, upcoming_pms = self.db.get_dashboard_action_items()
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

        tables_wrap = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        tables_wrap.pack(fill="both", expand=True, padx=25, pady=(10, 20))
        tables_wrap.grid_columnconfigure(0, weight=3)
        tables_wrap.grid_columnconfigure(1, weight=2)
        tables_wrap.grid_rowconfigure(0, weight=1)

        wo_panel = ctk.CTkFrame(tables_wrap, corner_radius=10)
        wo_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        ctk.CTkLabel(
            wo_panel, text="Active & Overdue Work Orders", font=ctk.CTkFont(size=17, weight="bold")
        ).pack(anchor="w", padx=15, pady=(12, 6))

        wo_scroll = ctk.CTkScrollableFrame(wo_panel, fg_color="transparent")
        wo_scroll.pack(fill="both", expand=True, padx=8, pady=(0, 10))

        if not sorted_wos:
            ctk.CTkLabel(wo_scroll, text="All caught up! No open work orders.", text_color="gray").pack(pady=30)
        else:
            for row in sorted_wos:
                wo_id, title, asset, priority, _, due_date, *_ = row
                dt = self.db.parse_date(due_date)
                is_overdue = dt is not None and dt < today

                item = ctk.CTkFrame(wo_scroll, corner_radius=6, fg_color=("gray88", "gray20"))
                item.pack(fill="x", pady=4, padx=4)

                left_info = ctk.CTkFrame(item, fg_color="transparent")
                left_info.pack(side="left", fill="both", expand=True, padx=10, pady=6)

                ctk.CTkLabel(
                    left_info, text=f"#{wo_id} • {title} [{asset}]", font=ctk.CTkFont(size=13, weight="bold")
                ).pack(anchor="w")

                due_str = f"OVERDUE ({due_date})" if is_overdue else (f"Due: {due_date}" if due_date else "No due date")
                lbl_color = "#d9534f" if is_overdue else "gray70"
                ctk.CTkLabel(
                    left_info, text=f"{due_str}  |  Priority: {priority}", font=ctk.CTkFont(size=11), text_color=lbl_color
                ).pack(anchor="w")

                ctk.CTkButton(
                    item, text="Open", width=60, height=28,
                    command=lambda f="Overdue" if is_overdue else "Open": self.show_history(initial_filter=f)
                ).pack(side="right", padx=10)

        pm_panel = ctk.CTkFrame(tables_wrap, corner_radius=10)
        pm_panel.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

        ctk.CTkLabel(
            pm_panel, text="PMs Due Within 14 Days", font=ctk.CTkFont(size=17, weight="bold")
        ).pack(anchor="w", padx=15, pady=(12, 6))

        pm_scroll = ctk.CTkScrollableFrame(pm_panel, fg_color="transparent")
        pm_scroll.pack(fill="both", expand=True, padx=8, pady=(0, 10))

        if not upcoming_pms:
            ctk.CTkLabel(pm_scroll, text="No PMs due in the next 14 days.", text_color="gray").pack(pady=30)
        else:
            for pm in upcoming_pms:
                pm_id, pm_title, pm_asset, freq, prio, next_due, _, int_type, freq_hrs, due_hrs = pm
                if int_type == "Hours":
                    cur_m = self.db.get_machine_hours(pm_asset)
                    pm_overdue = cur_m >= float(due_hrs)
                    next_due = f"{due_hrs:g} hrs (Now: {cur_m:g}h)"
                else:
                    pm_dt = self.db.parse_date(next_due)
                    pm_overdue = pm_dt is not None and pm_dt < today

                p_item = ctk.CTkFrame(pm_scroll, corner_radius=6, fg_color=("gray88", "gray20"))
                p_item.pack(fill="x", pady=4, padx=4)

                p_info = ctk.CTkFrame(p_item, fg_color="transparent")
                p_info.pack(side="left", fill="both", expand=True, padx=10, pady=6)

                ctk.CTkLabel(
                    p_info, text=f"{pm_title} [{pm_asset}]", font=ctk.CTkFont(size=13, weight="bold")
                ).pack(anchor="w")

                due_lbl = f"OVERDUE ({next_due})" if pm_overdue else f"Due: {next_due}"
                ctk.CTkLabel(
                    p_info, text=due_lbl, font=ctk.CTkFont(size=11),
                    text_color="#d9534f" if pm_overdue else "#5bc0de"
                ).pack(anchor="w")

                def quick_gen(pid=pm_id, t=pm_title):
                    if messagebox.askyesno("Generate PM", f"Create active work order now for '{t}'?"):
                        self.db.generate_wo_from_pm(pid)
                        self.show_dashboard()

                ctk.CTkButton(
                    p_item, text="Start PM", width=75, height=28,
                    fg_color="#1f6aa5", command=quick_gen
                ).pack(side="right", padx=10)

    # ---------------- CREATE WORK ORDER PAGE ---------------- #

    def show_create_wo(self):
        self.current_page = "create"
        self.clear_main()
        self.selected_image_paths = []

        header = ctk.CTkLabel(
            self.main_frame, text="Create New Work Order", font=ctk.CTkFont(size=26, weight="bold")
        )
        header.pack(anchor="w", padx=25, pady=(20, 10))

        form_container = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        form_container.pack(fill="both", expand=True, padx=25, pady=10)
        form_container.grid_columnconfigure(0, weight=2)
        form_container.grid_columnconfigure(1, weight=1)

        left_col = ctk.CTkFrame(form_container, fg_color="transparent")
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 20))

        ctk.CTkLabel(left_col, text="Issue Title *", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        self.title_entry = ctk.CTkEntry(left_col, placeholder_text="e.g., Conveyor Belt Misalignment")
        self.title_entry.pack(fill="x", pady=(2, 12))

        ctk.CTkLabel(left_col, text="Machine / Asset Name *", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        registered_machines = [eq[1] for eq in self.db.get_all_equipment()]
        self.asset_combo = ctk.CTkComboBox(
            left_col, values=registered_machines if registered_machines else ["Enter or register a machine..."]
        )
        if registered_machines:
            self.asset_combo.set(registered_machines[0])
        else:
            self.asset_combo.set("")
        self.asset_combo.pack(fill="x", pady=(2, 12))

        row_frame = ctk.CTkFrame(left_col, fg_color="transparent")
        row_frame.pack(fill="x", pady=(0, 12))
        row_frame.grid_columnconfigure((0, 1), weight=1)

        p_frame = ctk.CTkFrame(row_frame, fg_color="transparent")
        p_frame.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        ctk.CTkLabel(p_frame, text="Priority", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        self.priority_menu = ctk.CTkOptionMenu(p_frame, values=["Low", "Medium", "High", "Critical"])
        self.priority_menu.set("Medium")
        self.priority_menu.pack(fill="x", pady=(2, 0))

        d_frame = ctk.CTkFrame(row_frame, fg_color="transparent")
        d_frame.grid(row=0, column=1, sticky="ew")
        ctk.CTkLabel(d_frame, text="Due Date (MM/DD/YYYY)", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        self.date_entry = ctk.CTkEntry(d_frame, placeholder_text="12/31/2026")
        self.date_entry.pack(fill="x", pady=(2, 0))

        ctk.CTkLabel(left_col, text="Detailed Description / Notes", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        self.desc_box = ctk.CTkTextbox(left_col, height=130)
        self.desc_box.pack(fill="both", expand=True, pady=(2, 15))

        # Right Column: Multi-Picture Attachment Gallery
        right_col = ctk.CTkFrame(form_container, corner_radius=10)
        right_col.grid(row=0, column=1, sticky="nsew", pady=(5, 15))

        ctk.CTkLabel(right_col, text="Equipment Photos", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=(12, 6))
        ctk.CTkButton(right_col, text="+ Add Pictures...", command=self.pick_images).pack(pady=(0, 8))

        self.photo_gallery = ctk.CTkScrollableFrame(right_col, height=240)
        self.photo_gallery.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.refresh_new_wo_gallery()

        submit_btn = ctk.CTkButton(
            self.main_frame, text="Save & Submit Work Order", height=45,
            fg_color="#2e8b57", hover_color="#246b43", font=ctk.CTkFont(size=16, weight="bold"),
            command=self.submit_work_order
        )
        submit_btn.pack(fill="x", padx=25, pady=(5, 20))

    def pick_images(self):
        paths = filedialog.askopenfilenames(
            title="Select Equipment Photos (Hold Ctrl/Shift for multiple)",
            filetypes=[("Image Files", "*.png *.jpg *.jpeg *.bmp *.webp")]
        )
        if paths:
            for p in paths:
                if p not in self.selected_image_paths:
                    self.selected_image_paths.append(p)
            self.refresh_new_wo_gallery()

    def refresh_new_wo_gallery(self):
        for w in self.photo_gallery.winfo_children():
            w.destroy()

        if not self.selected_image_paths:
            ctk.CTkLabel(self.photo_gallery, text="No pictures attached", text_color="gray").pack(pady=40)
            return

        for idx, path in enumerate(self.selected_image_paths):
            row_f = ctk.CTkFrame(self.photo_gallery, corner_radius=6)
            row_f.pack(fill="x", pady=4, padx=4)

            img = Image.open(path)
            img.thumbnail((65, 65))
            ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=img.size)
            thumb = ctk.CTkLabel(row_f, image=ctk_img, text="")
            thumb.image = ctk_img
            thumb.pack(side="left", padx=6, pady=6)

            ctk.CTkLabel(row_f, text=os.path.basename(path), font=ctk.CTkFont(size=11), wraplength=120).pack(side="left", padx=4)

            def remove_idx(i=idx):
                self.selected_image_paths.pop(i)
                self.refresh_new_wo_gallery()

            ctk.CTkButton(row_f, text="✕", width=28, height=28, fg_color="#d9534f", command=remove_idx).pack(side="right", padx=6)

    def submit_work_order(self):
        title = self.title_entry.get().strip()
        asset = self.asset_combo.get().strip()
        priority = self.priority_menu.get()
        due_date = self.date_entry.get().strip()
        description = self.desc_box.get("1.0", "end").strip()

        if not title or not asset:
            messagebox.showwarning("Missing Info", "Please enter both an Issue Title and Machine/Asset Name.")
            return

        if due_date:
            try:
                datetime.strptime(due_date, "%m/%d/%Y")
            except ValueError:
                messagebox.showwarning("Invalid Date", "Due Date must be formatted as MM/DD/YYYY (e.g., 12/31/2026).")
                return

        saved_names = copy_images_to_storage(self.selected_image_paths)
        saved_field = serialize_image_list(saved_names)

        try:
            self.db.create_work_order(title, asset, priority, due_date, description, saved_field)
            messagebox.showinfo("Saved", "Work order created successfully!")
            self.show_dashboard()
        except Exception as e:
            messagebox.showerror("Database Error", f"Failed to save work order:\n{e}")

    # ---------------- NAVIGATION PAGES ---------------- #

    def show_history(self, initial_filter="All"):
        self.current_page = "history"
        self.clear_main()
        view = HistoryView(self.main_frame, self.db, initial_filter=initial_filter)
        view.pack(fill="both", expand=True)

    def show_pm(self):
        self.current_page = "pm"
        self.clear_main()
        view = PMView(self.main_frame, self.db)
        view.pack(fill="both", expand=True)

    def show_equipment(self):
        self.current_page = "equipment"
        self.clear_main()
        view = EquipmentView(self.main_frame, self.db)
        view.pack(fill="both", expand=True)

    def show_inventory(self):
        self.current_page = "inventory"
        self.clear_main()
        view = InventoryView(self.main_frame, self.db)
        view.pack(fill="both", expand=True)

    def show_metrics(self):
        self.current_page = "metrics"
        self.clear_main()
        view = MetricsView(self.main_frame, self.db)
        view.pack(fill="both", expand=True)

if __name__ == "__main__":
    app = MaintenanceApp()
    app.mainloop()
