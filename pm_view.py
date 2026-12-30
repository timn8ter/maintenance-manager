from datetime import datetime
from tkinter import messagebox
import customtkinter as ctk

class PMView(ctk.CTkFrame):
    def __init__(self, parent, db):
        super().__init__(parent, fg_color="transparent")
        self.db = db

        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.pack(fill="x", padx=25, pady=(20, 10))

        ctk.CTkLabel(
            top_bar, text="Preventative Maintenance (PM) Schedules", font=ctk.CTkFont(size=24, weight="bold")
        ).pack(side="left")

        ctk.CTkButton(
            top_bar, text="+ New PM Schedule", height=38,
            fg_color="#2e8b57", hover_color="#246b43", font=ctk.CTkFont(weight="bold"),
            command=lambda: self.open_pm_form(existing_row=None)
        ).pack(side="right")

        self.pm_scroll = ctk.CTkScrollableFrame(self)
        self.pm_scroll.pack(fill="both", expand=True, padx=25, pady=(5, 20))

        self.refresh_list()

    def refresh_list(self):
        for widget in self.pm_scroll.winfo_children():
            widget.destroy()

        schedules = self.db.get_all_pm_templates_full()

        if not schedules:
            ctk.CTkLabel(
                self.pm_scroll,
                text="No PM schedules created yet. Click '+ New PM Schedule' to set up recurring maintenance checklists!",
                text_color="gray"
            ).pack(pady=40)
            return

        for row in schedules:
            pm_id, title, asset_name, freq_days, priority, next_due, steps_text, int_type, freq_hrs, next_due_hrs = row
            steps_count = len([s for s in (steps_text or "").splitlines() if s.strip()])
            cur_meter = self.db.get_machine_hours(asset_name)

            card = ctk.CTkFrame(self.pm_scroll, corner_radius=8)
            card.pack(fill="x", pady=5, padx=5)

            info = ctk.CTkFrame(card, fg_color="transparent")
            info.pack(side="left", fill="both", expand=True, padx=15, pady=10)

            ctk.CTkLabel(
                info, text=f"{title}   [{asset_name}]", font=ctk.CTkFont(size=16, weight="bold")
            ).pack(anchor="w")

            if int_type == "Hours":
                sub = f"Repeats every {freq_hrs:g} hrs  |  Next Due @ {next_due_hrs:g} hrs (Current Meter: {cur_meter:g} hrs)  |  Priority: {priority}  |  Steps: {steps_count}"
            else:
                sub = f"Repeats every {freq_days} days  |  Next Due: {next_due}  |  Priority: {priority}  |  Checklist Steps: {steps_count}"

            ctk.CTkLabel(info, text=sub, font=ctk.CTkFont(size=12), text_color="gray70").pack(anchor="w", pady=(2, 0))

            btns = ctk.CTkFrame(card, fg_color="transparent")
            btns.pack(side="right", padx=15, pady=10)

            ctk.CTkButton(
                btns, text="Edit", width=65, fg_color="#d9822b", hover_color="#b5691e",
                command=lambda r=row: self.open_pm_form(existing_row=r)
            ).pack(side="left", padx=5)

            ctk.CTkButton(
                btns, text="Generate Work Order", width=160,
                fg_color="#1f6aa5", font=ctk.CTkFont(weight="bold"),
                command=lambda pid=pm_id, t=title: self.trigger_pm(pid, t)
            ).pack(side="left", padx=5)

    def trigger_pm(self, pm_id, title):
        if messagebox.askyesno("Generate PM Work Order", f"Create an active Work Order now for '{title}' and advance its next due target?"):
            self.db.generate_wo_from_pm(pm_id)
            self.refresh_list()
            messagebox.showinfo("Work Order Created", "PM Work Order created! View it in 'Work Orders & History' to check off steps.")

    def open_pm_form(self, existing_row=None):
        is_edit = existing_row is not None
        machines = [eq[1] for eq in self.db.get_all_equipment()]
        if not machines and not is_edit:
            messagebox.showwarning("No Equipment Found", "Please register at least one machine in the Equipment Registry first!")
            return
        if is_edit and existing_row[2] not in machines:
            machines.insert(0, existing_row[2])

        popup = ctk.CTkToplevel(self)
        popup.title("Edit PM Schedule" if is_edit else "Create Preventative Maintenance Schedule")
        popup.geometry("620x640")
        popup.grab_set()

        ctk.CTkLabel(
            popup, text="Edit Recurring PM & Checklist" if is_edit else "New Recurring PM & Checklist",
            font=ctk.CTkFont(size=22, weight="bold")
        ).pack(anchor="w", padx=20, pady=(15, 10))

        form = ctk.CTkFrame(popup, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=20, pady=5)

        ctk.CTkLabel(form, text="Select Machine / Asset *", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        asset_menu = ctk.CTkOptionMenu(form, values=machines)
        asset_menu.set(existing_row[2] if is_edit else machines[0])
        asset_menu.pack(fill="x", pady=(2, 10))

        ctk.CTkLabel(form, text="PM Task Name *", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        title_entry = ctk.CTkEntry(form, placeholder_text="e.g., 500-Hour Hydraulic Filter Service")
        if is_edit:
            title_entry.insert(0, existing_row[1])
        title_entry.pack(fill="x", pady=(2, 10))

        # Schedule Type Switch (Days vs. Operating Hours)
        type_row = ctk.CTkFrame(form, fg_color="transparent")
        type_row.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(type_row, text="Schedule Based On:", font=ctk.CTkFont(weight="bold")).pack(side="left", padx=(0, 12))

        init_type = existing_row[7] if is_edit else "Days"
        type_switch = ctk.CTkSegmentedButton(type_row, values=["Days", "Hours"])
        type_switch.set(init_type)
        type_switch.pack(side="left")

        # Dynamic Interval & Next Target Row
        row = ctk.CTkFrame(form, fg_color="transparent")
        row.pack(fill="x", pady=(0, 10))
        row.grid_columnconfigure((0, 1, 2), weight=1)

        f_col = ctk.CTkFrame(row, fg_color="transparent")
        f_col.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        freq_lbl = ctk.CTkLabel(f_col, text="Repeat Every (Days) *", font=ctk.CTkFont(weight="bold"))
        freq_lbl.pack(anchor="w")
        freq_entry = ctk.CTkEntry(f_col)
        freq_entry.pack(fill="x", pady=(2, 0))

        d_col = ctk.CTkFrame(row, fg_color="transparent")
        d_col.grid(row=0, column=1, sticky="ew", padx=(0, 8))
        target_lbl = ctk.CTkLabel(d_col, text="Next Due Date *", font=ctk.CTkFont(weight="bold"))
        target_lbl.pack(anchor="w")
        target_entry = ctk.CTkEntry(d_col)
        target_entry.pack(fill="x", pady=(2, 0))

        p_col = ctk.CTkFrame(row, fg_color="transparent")
        p_col.grid(row=0, column=2, sticky="ew")
        ctk.CTkLabel(p_col, text="Priority", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        prio_menu = ctk.CTkOptionMenu(p_col, values=["Low", "Medium", "High", "Critical"])
        prio_menu.set(existing_row[4] if is_edit else "Medium")
        prio_menu.pack(fill="x", pady=(2, 0))

        def on_mode_change(mode):
            freq_entry.delete(0, "end")
            target_entry.delete(0, "end")
            if mode == "Hours":
                freq_lbl.configure(text="Repeat Every (Hours) *")
                target_lbl.configure(text="Next Due at Meter Hrs *")
                if is_edit and existing_row[7] == "Hours":
                    freq_entry.insert(0, f"{existing_row[8]:g}")
                    target_entry.insert(0, f"{existing_row[9]:g}")
                else:
                    cur_m = self.db.get_machine_hours(asset_menu.get())
                    freq_entry.insert(0, "500")
                    target_entry.insert(0, f"{cur_m + 500:g}")
            else:
                freq_lbl.configure(text="Repeat Every (Days) *")
                target_lbl.configure(text="Next Due Date (MM/DD/YYYY) *")
                if is_edit and existing_row[7] == "Days":
                    freq_entry.insert(0, str(existing_row[3]))
                    target_entry.insert(0, existing_row[5])
                else:
                    freq_entry.insert(0, "30")
                    target_entry.insert(0, datetime.now().strftime("%m/%d/%Y"))

        type_switch.configure(command=on_mode_change)
        on_mode_change(init_type)

        ctk.CTkLabel(
            form, text="Checklist Steps (Enter ONE step per line):", font=ctk.CTkFont(weight="bold")
        ).pack(anchor="w", pady=(5, 2))

        steps_box = ctk.CTkTextbox(form, height=160)
        if is_edit:
            steps_box.insert("1.0", existing_row[6] or "")
        else:
            steps_box.insert("1.0", "Lock out / tag out main power disconnect\nCheck oil sight glass and top off if needed\nInspect drive belts for wear or cracking\nClean air intake filters and remove debris")
        steps_box.pack(fill="both", expand=True, pady=(2, 12))

        def save_pm():
            title = title_entry.get().strip()
            asset = asset_menu.get()
            mode = type_switch.get()
            freq_str = freq_entry.get().strip()
            target_str = target_entry.get().strip()
            steps_list = [s.strip() for s in steps_box.get("1.0", "end").splitlines() if s.strip()]

            if not title or not steps_list:
                messagebox.showwarning("Missing Info", "Please enter a PM Task Name and at least one checklist step.", parent=popup)
                return

            try:
                freq_val = float(freq_str) if mode == "Hours" else int(freq_str)
                if freq_val <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showwarning("Invalid Interval", f"Repeat Every ({mode}) must be greater than 0.", parent=popup)
                return

            next_date_val = ""
            next_hrs_val = 0.0
            if mode == "Hours":
                try:
                    next_hrs_val = float(target_str)
                    if next_hrs_val < 0:
                        raise ValueError
                except ValueError:
                    messagebox.showwarning("Invalid Meter Hours", "Next Due at Meter Hrs must be a valid number (e.g., 2500).", parent=popup)
                    return
            else:
                try:
                    datetime.strptime(target_str, "%m/%d/%Y")
                    next_date_val = target_str
                except ValueError:
                    messagebox.showwarning("Invalid Date", "Next Due Date must be formatted as MM/DD/YYYY.", parent=popup)
                    return

            self.db.save_pm_full(
                existing_row[0] if is_edit else None,
                title, asset, mode, freq_val, prio_menu.get(),
                next_date_val, next_hrs_val, steps_list
            )
            popup.destroy()
            self.refresh_list()
            messagebox.showinfo("Saved", f"PM Schedule '{title}' saved!")

        btn_bar = ctk.CTkFrame(popup, fg_color="transparent")
        btn_bar.pack(fill="x", padx=20, pady=(5, 15))

        ctk.CTkButton(
            btn_bar, text="Save Changes" if is_edit else "Save PM Schedule", height=42,
            fg_color="#2e8b57", hover_color="#246b43", font=ctk.CTkFont(size=15, weight="bold"),
            command=save_pm
        ).pack(side="left", fill="x", expand=True, padx=(0, 8 if is_edit else 0))

        if is_edit:
            def delete_pm():
                if messagebox.askyesno("Delete PM Schedule", f"Permanently delete '{existing_row[1]}'?", parent=popup):
                    self.db.delete_pm_template(existing_row[0])
                    popup.destroy()
                    self.refresh_list()

            ctk.CTkButton(
                btn_bar, text="Delete", width=100, height=42,
                fg_color="#d9534f", hover_color="#b52b27", font=ctk.CTkFont(weight="bold"),
                command=delete_pm
            ).pack(side="right")
