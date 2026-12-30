import csv
import os
import subprocess
import sys
from datetime import datetime
from tkinter import filedialog, messagebox
import customtkinter as ctk
from PIL import Image
from database import IMAGE_DIR, MANUAL_DIR
from pdf_export import export_work_order_pdf
from image_helpers import parse_image_list, serialize_image_list, copy_images_to_storage

class HistoryView(ctk.CTkFrame):
    def __init__(self, parent, db, initial_filter="All"):
        super().__init__(parent, fg_color="transparent")
        self.db = db

        header = ctk.CTkLabel(
            self, text="Work Orders & Historical Log", font=ctk.CTkFont(size=26, weight="bold")
        )
        header.pack(anchor="w", padx=25, pady=(20, 10))

        filter_bar = ctk.CTkFrame(self, fg_color="transparent")
        filter_bar.pack(fill="x", padx=25, pady=(0, 10))

        self.status_filter = ctk.CTkSegmentedButton(
            filter_bar, values=["All", "Open", "Due / Overdue", "Overdue", "Completed"], command=lambda _: self.refresh_list()
        )
        self.status_filter.set(initial_filter if initial_filter in ["All", "Open", "Due / Overdue", "Overdue", "Completed"] else "All")
        self.status_filter.pack(side="left", padx=(0, 15))

        self.search_entry = ctk.CTkEntry(
            filter_bar, placeholder_text="Search by title or machine...", width=260
        )
        self.search_entry.pack(side="left", padx=(0, 10))
        self.search_entry.bind("<KeyRelease>", lambda _: self.refresh_list())

        ctk.CTkButton(
            filter_bar, text="Export CSV (Excel)", width=140,
            fg_color="#1f6aa5", font=ctk.CTkFont(weight="bold"),
            command=self.export_csv
        ).pack(side="right")

        self.wo_scroll = ctk.CTkScrollableFrame(self)
        self.wo_scroll.pack(fill="both", expand=True, padx=25, pady=(5, 20))

        self.refresh_list()

    def refresh_list(self):
        for widget in self.wo_scroll.winfo_children():
            widget.destroy()

        selected_tab = self.status_filter.get()
        search = self.search_entry.get().strip()

        db_status = "Open" if selected_tab in ("Overdue", "Due / Overdue") else selected_tab
        orders = self.db.get_work_orders(status_filter=db_status, search_query=search)

        if selected_tab == "Overdue":
            today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            orders = [r for r in orders if (dt := self.db.parse_date(r[5])) and dt < today]
        elif selected_tab == "Due / Overdue":
            today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            orders = [r for r in orders if (dt := self.db.parse_date(r[5])) and (dt - today).days <= 1]

        if not orders:
            ctk.CTkLabel(
                self.wo_scroll, text=f"No {selected_tab.lower()} work orders found.", text_color="gray"
            ).pack(pady=40)
            return

        priority_colors = {
            "Low": "#5bc0de",
            "Medium": "#f0ad4e",
            "High": "#e67e22",
            "Critical": "#d9534f"
        }

        for row in orders:
            wo_id, title, asset, priority, wo_status, due_date, desc, img_field, created_at, completed_at = row
            steps = self.db.get_wo_steps(wo_id)
            img_list = parse_image_list(img_field)
            dt_hrs = self.db.get_wo_downtime(wo_id)

            card = ctk.CTkFrame(self.wo_scroll, corner_radius=8)
            card.pack(fill="x", pady=5, padx=5)

            info_frame = ctk.CTkFrame(card, fg_color="transparent")
            info_frame.pack(side="left", fill="both", expand=True, padx=15, pady=10)

            top_line = f"#{wo_id}  •  {title}   [{asset}]"
            ctk.CTkLabel(info_frame, text=top_line, font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w")

            due_text = f"Due: {due_date}" if due_date else "No due date"
            dt_badge = f"  |  Downtime: {dt_hrs:g}h" if dt_hrs > 0 else ""
            photo_badge = f"  |  📷 {len(img_list)}" if img_list else ""
            step_badge = ""
            if steps:
                done_cnt = sum(1 for s in steps if s[3] == 1)
                step_badge = f"  |  Checklist: {done_cnt}/{len(steps)}"

            sub_line = f"Status: {wo_status}  |  Priority: {priority}  |  {due_text}{dt_badge}{step_badge}{photo_badge}"
            ctk.CTkLabel(
                info_frame, text=sub_line, font=ctk.CTkFont(size=12),
                text_color=priority_colors.get(priority, "gray")
            ).pack(anchor="w", pady=(2, 0))

            btn_frame = ctk.CTkFrame(card, fg_color="transparent")
            btn_frame.pack(side="right", padx=15, pady=10)

            ctk.CTkButton(
                btn_frame, text="Edit", width=65, fg_color="#d9822b", hover_color="#b5691e",
                command=lambda r=row: self.open_edit_popup(r)
            ).pack(side="left", padx=4)

            ctk.CTkButton(
                btn_frame, text="View / Log Costs", width=125,
                command=lambda r=row: self.open_detail_popup(r)
            ).pack(side="left", padx=4)

            if wo_status == "Open":
                ctk.CTkButton(
                    btn_frame, text="Complete", width=90,
                    fg_color="#2e8b57", hover_color="#246b43",
                    command=lambda wid=wo_id: self.mark_complete(wid)
                ).pack(side="left", padx=4)

            def quick_del_wo(wid=wo_id, t=title):
                if messagebox.askyesno("Delete Work Order", f"Permanently delete Work Order #{wid} ({t})?"):
                    self.db.delete_work_order(wid)
                    self.refresh_list()

            ctk.CTkButton(
                btn_frame, text="Delete", width=68,
                fg_color="#d9534f", hover_color="#b52b27",
                command=quick_del_wo
            ).pack(side="left", padx=4)

    def export_csv(self):
        orders = self.db.get_work_orders(status_filter=self.status_filter.get() if self.status_filter.get() != "Overdue" else "Open", search_query=self.search_entry.get().strip())
        if self.status_filter.get() == "Overdue":
            today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            orders = [r for r in orders if (dt := self.db.parse_date(r[5])) and dt < today]

        if not orders:
            messagebox.showinfo("No Data", "There are no work orders in the current filter to export.")
            return

        save_path = filedialog.asksaveasfilename(
            title="Save Work Orders Report",
            defaultextension=".csv",
            initialfile=f"WorkOrders_Report_{datetime.now().strftime('%Y%m%d')}.csv",
            filetypes=[("CSV Spreadsheet (Excel)", "*.csv")]
        )
        if not save_path:
            return

        with open(save_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["WO #", "Title", "Machine / Asset", "Priority", "Status", "Due Date", "Downtime (Hrs)", "Tech Hours", "Parts Cost ($)", "Created At", "Completed At", "Notes"])
            for row in orders:
                wo_id, title, asset, priority, wo_status, due_date, desc, _, created_at, completed_at = row
                dt_hrs = self.db.get_wo_downtime(wo_id)
                t_hrs = sum(float(l[2]) for l in self.db.get_wo_labor(wo_id))
                p_cost = sum(float(p[3]) * float(p[4]) for p in self.db.get_wo_parts(wo_id))
                writer.writerow([wo_id, title, asset, priority, wo_status, due_date, f"{dt_hrs:.2f}", f"{t_hrs:.2f}", f"{p_cost:.2f}", created_at, completed_at or "", desc or ""])

        messagebox.showinfo("Exported", f"Report saved to:\n{save_path}")

    def mark_complete(self, wo_id):
        if messagebox.askyesno("Confirm Completion", f"Mark Work Order #{wo_id} as Completed?"):
            self.db.complete_work_order(wo_id)
            self.refresh_list()

    def open_edit_popup(self, row):
        wo_id, title, asset, priority, wo_status, due_date, desc, img_field, created_at, completed_at = row
        photo_items = [{"type": "saved", "val": fn} for fn in parse_image_list(img_field)]

        formatted_due = due_date or ""
        if formatted_due and "-" in formatted_due:
            try:
                formatted_due = datetime.strptime(formatted_due, "%Y-%m-%d").strftime("%m/%d/%Y")
            except ValueError:
                pass

        popup = ctk.CTkToplevel(self)
        popup.title(f"Edit Work Order #{wo_id}")
        popup.geometry("940x680")
        popup.minsize(820, 600)
        popup.grab_set()

        ctk.CTkLabel(popup, text=f"Edit Work Order #{wo_id}", font=ctk.CTkFont(size=24, weight="bold")).pack(anchor="w", padx=25, pady=(18, 10))

        body = ctk.CTkFrame(popup, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=25, pady=5)
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=2)
        body.grid_rowconfigure(0, weight=1)

        left = ctk.CTkFrame(body, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 20))

        ctk.CTkLabel(left, text="Issue Title *", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        title_entry = ctk.CTkEntry(left)
        title_entry.insert(0, title)
        title_entry.pack(fill="x", pady=(2, 10))

        ctk.CTkLabel(left, text="Machine / Asset Name *", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        machines = [eq[1] for eq in self.db.get_all_equipment()]
        if asset and asset not in machines:
            machines.insert(0, asset)
        asset_combo = ctk.CTkComboBox(left, values=machines if machines else [asset])
        asset_combo.set(asset)
        asset_combo.pack(fill="x", pady=(2, 10))

        row_box = ctk.CTkFrame(left, fg_color="transparent")
        row_box.pack(fill="x", pady=(0, 10))
        row_box.grid_columnconfigure((0, 1, 2), weight=1)

        p_col = ctk.CTkFrame(row_box, fg_color="transparent")
        p_col.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ctk.CTkLabel(p_col, text="Priority", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        prio_menu = ctk.CTkOptionMenu(p_col, values=["Low", "Medium", "High", "Critical"])
        prio_menu.set(priority or "Medium")
        prio_menu.pack(fill="x", pady=(2, 0))

        s_col = ctk.CTkFrame(row_box, fg_color="transparent")
        s_col.grid(row=0, column=1, sticky="ew", padx=(0, 8))
        ctk.CTkLabel(s_col, text="Status", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        status_menu = ctk.CTkOptionMenu(s_col, values=["Open", "Completed"])
        status_menu.set(wo_status)
        status_menu.pack(fill="x", pady=(2, 0))

        d_col = ctk.CTkFrame(row_box, fg_color="transparent")
        d_col.grid(row=0, column=2, sticky="ew")
        ctk.CTkLabel(d_col, text="Due Date (MM/DD/YYYY)", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        date_entry = ctk.CTkEntry(d_col, placeholder_text="MM/DD/YYYY")
        date_entry.insert(0, formatted_due)
        date_entry.pack(fill="x", pady=(2, 0))

        ctk.CTkLabel(left, text="Description / Notes", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        desc_box = ctk.CTkTextbox(left, height=110)
        desc_box.insert("1.0", desc or "")
        desc_box.pack(fill="both", expand=True, pady=(2, 10))

        existing_steps = self.db.get_wo_steps(wo_id)
        ctk.CTkLabel(left, text="Checklist Steps (One per line, optional):", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        steps_box = ctk.CTkTextbox(left, height=110)
        if existing_steps:
            steps_box.insert("1.0", "\n".join(s[2] for s in existing_steps))
        steps_box.pack(fill="both", expand=True, pady=(2, 5))

        right = ctk.CTkFrame(body, corner_radius=10)
        right.grid(row=0, column=1, sticky="nsew", pady=(0, 5))

        ctk.CTkLabel(right, text="Work Order Photos", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=(15, 6))
        gallery = ctk.CTkScrollableFrame(right)
        gallery.pack(fill="both", expand=True, padx=12, pady=6)

        def refresh_gallery():
            for w in gallery.winfo_children():
                w.destroy()
            if not photo_items:
                ctk.CTkLabel(gallery, text="No pictures attached", text_color="gray").pack(pady=40)
                return
            for idx, item in enumerate(photo_items):
                full_p = os.path.join(IMAGE_DIR, item["val"]) if item["type"] == "saved" else item["val"]
                row_f = ctk.CTkFrame(gallery, corner_radius=6)
                row_f.pack(fill="x", pady=4, padx=4)
                if os.path.exists(full_p):
                    img = Image.open(full_p)
                    img.thumbnail((65, 65))
                    ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=img.size)
                    lbl = ctk.CTkLabel(row_f, image=ctk_img, text="")
                    lbl.image = ctk_img
                    lbl.pack(side="left", padx=6, pady=6)
                ctk.CTkLabel(row_f, text=os.path.basename(full_p), font=ctk.CTkFont(size=11), wraplength=130).pack(side="left", padx=4)
                ctk.CTkButton(
                    row_f, text="✕", width=28, height=28, fg_color="#d9534f",
                    command=lambda i=idx: (photo_items.pop(i), refresh_gallery())
                ).pack(side="right", padx=6)

        refresh_gallery()

        def pick_more_photos():
            paths = filedialog.askopenfilenames(filetypes=[("Image Files", "*.png *.jpg *.jpeg *.bmp *.webp")])
            for p in paths:
                photo_items.append({"type": "new", "val": p})
            if paths:
                refresh_gallery()

        ctk.CTkButton(right, text="+ Add Pictures...", height=36, command=pick_more_photos).pack(pady=(6, 15))

        def save_changes():
            new_title = title_entry.get().strip()
            new_asset = asset_combo.get().strip()
            new_due = date_entry.get().strip()
            if not new_title or not new_asset:
                messagebox.showwarning("Missing Info", "Title and Machine are required.", parent=popup)
                return
            if new_due:
                try:
                    datetime.strptime(new_due, "%m/%d/%Y")
                except ValueError:
                    messagebox.showwarning("Invalid Date", "Due Date must be formatted as MM/DD/YYYY (e.g., 12/31/2026).", parent=popup)
                    return

            final_names = []
            new_paths = [it["val"] for it in photo_items if it["type"] == "new"]
            copied_new = copy_images_to_storage(new_paths)
            new_iter = iter(copied_new)
            for it in photo_items:
                if it["type"] == "saved":
                    final_names.append(it["val"])
                else:
                    fn = next(new_iter, None)
                    if fn:
                        final_names.append(fn)

            raw_steps = [s.strip() for s in steps_box.get("1.0", "end").splitlines() if s.strip()]
            steps_to_save = raw_steps if (raw_steps or existing_steps) else None

            self.db.update_work_order(
                wo_id, new_title, new_asset, prio_menu.get(), status_menu.get(),
                new_due, desc_box.get("1.0", "end").strip(), serialize_image_list(final_names), steps_to_save
            )
            popup.destroy()
            self.refresh_list()
            messagebox.showinfo("Updated", f"Work Order #{wo_id} updated!")

        btn_bar = ctk.CTkFrame(popup, fg_color="transparent")
        btn_bar.pack(fill="x", padx=25, pady=(10, 20))

        ctk.CTkButton(
            btn_bar, text="Save Changes", height=44,
            fg_color="#2e8b57", hover_color="#246b43", font=ctk.CTkFont(size=15, weight="bold"),
            command=save_changes
        ).pack(side="left", fill="x", expand=True, padx=(0, 10))

        def delete_wo():
            if messagebox.askyesno("Delete Work Order", f"Permanently delete Work Order #{wo_id}?", parent=popup):
                self.db.delete_work_order(wo_id)
                popup.destroy()
                self.refresh_list()

        ctk.CTkButton(
            btn_bar, text="Delete", width=110, height=44,
            fg_color="#d9534f", hover_color="#b52b27", font=ctk.CTkFont(weight="bold"),
            command=delete_wo
        ).pack(side="right")

    def open_detail_popup(self, row):
        wo_id, title, asset, priority, wo_status, due_date, desc, img_field, created_at, completed_at = row

        popup = ctk.CTkToplevel(self)
        popup.title(f"Work Order #{wo_id} Details & Costs")
        popup.geometry("820x720")
        popup.grab_set()

        def on_close():
            popup.destroy()
            self.refresh_list()

        popup.protocol("WM_DELETE_WINDOW", on_close)

        scroll = ctk.CTkScrollableFrame(popup)
        scroll.pack(fill="both", expand=True, padx=15, pady=15)

        hdr_row = ctk.CTkFrame(scroll, fg_color="transparent")
        hdr_row.pack(fill="x", pady=(5, 2))

        ctk.CTkLabel(hdr_row, text=f"#{wo_id}: {title}", font=ctk.CTkFont(size=20, weight="bold")).pack(side="left")

        def print_this_wo():
            export_work_order_pdf(
                row,
                self.db.get_wo_steps(wo_id),
                self.db.get_wo_parts(wo_id),
                self.db.get_wo_labor(wo_id),
                self.db.get_wo_downtime(wo_id)
            )

        ctk.CTkButton(
            hdr_row, text="Print / Export PDF", width=140,
            fg_color="#1f6aa5", font=ctk.CTkFont(weight="bold"),
            command=print_this_wo
        ).pack(side="right")

        ctk.CTkLabel(scroll, text=f"Machine / Asset: {asset}", font=ctk.CTkFont(size=15)).pack(anchor="w", pady=(0, 8))

        # One-click access to Machine PDF Manuals from Equipment Registry
        eq_record = self.db.get_equipment_by_name(asset)
        if eq_record and eq_record[8]:
            eq_pdfs = parse_image_list(eq_record[8])
            if eq_pdfs:
                pdf_bar = ctk.CTkFrame(scroll, fg_color="transparent")
                pdf_bar.pack(fill="x", pady=(0, 6))
                for idx, p_fn in enumerate(eq_pdfs, start=1):
                    full_pdf = os.path.join(MANUAL_DIR, p_fn)
                    def open_doc(p=full_pdf):
                        if not os.path.exists(p):
                            messagebox.showerror("File Missing", "PDF file not found in manuals folder.", parent=popup)
                            return
                        if sys.platform.startswith("win"):
                            os.startfile(p)
                        elif sys.platform == "darwin":
                            subprocess.run(["open", p])
                        else:
                            subprocess.run(["xdg-open", p])
                    ctk.CTkButton(
                        pdf_bar, text=f"📄 Open {asset} Manual #{idx} (PDF)", height=32,
                        fg_color="#1f6aa5", font=ctk.CTkFont(size=12, weight="bold"),
                        command=open_doc
                    ).pack(side="left", padx=(0, 8))

        # Machine Downtime Bar
        dt_bar = ctk.CTkFrame(scroll, corner_radius=8, fg_color=("gray88", "gray20"))
        dt_bar.pack(fill="x", pady=6, ipadx=10, ipady=6)

        ctk.CTkLabel(dt_bar, text="Machine Downtime (Hours):", font=ctk.CTkFont(weight="bold")).pack(side="left", padx=12)
        dt_entry = ctk.CTkEntry(dt_bar, width=90)
        dt_entry.insert(0, f"{self.db.get_wo_downtime(wo_id):g}")
        dt_entry.pack(side="left", padx=6)

        def save_dt():
            try:
                val = float(dt_entry.get().strip())
                if val < 0:
                    raise ValueError
                self.db.update_wo_downtime(wo_id, val)
                messagebox.showinfo("Saved", f"Downtime updated to {val:g} hours.", parent=popup)
            except ValueError:
                messagebox.showwarning("Invalid Hours", "Enter a valid number of downtime hours (e.g., 1.5).", parent=popup)

        ctk.CTkButton(dt_bar, text="Save Downtime", width=115, fg_color="#2e8b57", command=save_dt).pack(side="left", padx=8)

        # Checklist (if PM)
        steps = self.db.get_wo_steps(wo_id)
        if steps:
            ctk.CTkLabel(scroll, text="Preventative Maintenance Checklist:", font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", pady=(10, 4))
            checklist_box = ctk.CTkFrame(scroll, corner_radius=8, fg_color=("gray90", "gray18"))
            checklist_box.pack(fill="x", pady=(0, 10), ipadx=10, ipady=6)

            for step_id, step_order, step_text, is_done in steps:
                var = ctk.IntVar(value=is_done)
                cb = ctk.CTkCheckBox(
                    checklist_box, text=f"{step_order}. {step_text}", variable=var,
                    command=lambda sid=step_id, v=var: self.db.toggle_wo_step(sid, v.get())
                )
                if wo_status == "Completed":
                    cb.configure(state="disabled")
                cb.pack(anchor="w", padx=12, pady=3)

        # Parts & Material Costs Section
        ctk.CTkLabel(scroll, text="Parts Used & Material Costs:", font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", pady=(10, 4))
        parts_frame = ctk.CTkFrame(scroll, corner_radius=8, fg_color=("gray90", "gray18"))
        parts_frame.pack(fill="x", pady=(0, 10), ipadx=10, ipady=8)

        catalog = self.db.get_catalog_parts()
        part_map = {f"{p[1]} ({p[2]}) - ${p[3]:,.2f}" if p[2] else f"{p[1]} - ${p[3]:,.2f}": p for p in catalog}
        part_choices = list(part_map.keys()) if part_map else ["Custom / Unlisted Part"]

        add_p_row = ctk.CTkFrame(parts_frame, fg_color="transparent")
        add_p_row.pack(fill="x", padx=10, pady=4)

        part_combo = ctk.CTkComboBox(add_p_row, values=part_choices, width=290)
        part_combo.set(part_choices[0])
        part_combo.pack(side="left", padx=(0, 6))

        ctk.CTkLabel(add_p_row, text="Qty:").pack(side="left", padx=2)
        qty_entry = ctk.CTkEntry(add_p_row, width=55)
        qty_entry.insert(0, "1")
        qty_entry.pack(side="left", padx=(0, 6))

        ctk.CTkLabel(add_p_row, text="Unit $:").pack(side="left", padx=2)
        cost_override = ctk.CTkEntry(add_p_row, width=75, placeholder_text="Auto")
        cost_override.pack(side="left", padx=(0, 6))

        parts_list_box = ctk.CTkFrame(parts_frame, fg_color="transparent")
        parts_list_box.pack(fill="x", padx=10, pady=4)

        def refresh_parts_ui():
            for w in parts_list_box.winfo_children():
                w.destroy()
            logged_parts = self.db.get_wo_parts(wo_id)
            total_c = 0.0
            for pid, p_name, p_sku, qty, u_cost in logged_parts:
                line_t = float(qty) * float(u_cost)
                total_c += line_t
                r_f = ctk.CTkFrame(parts_list_box, fg_color="transparent")
                r_f.pack(fill="x", pady=2)
                lbl_txt = f"• {qty:g}x {p_name} (${u_cost:,.2f} ea) = ${line_t:,.2f}"
                ctk.CTkLabel(r_f, text=lbl_txt, font=ctk.CTkFont(size=12)).pack(side="left")
                ctk.CTkButton(
                    r_f, text="✕", width=24, height=22, fg_color="#d9534f",
                    command=lambda rid=pid: (self.db.delete_wo_part(rid), refresh_parts_ui())
                ).pack(side="right")
            ctk.CTkLabel(
                parts_list_box, text=f"Total Material Cost: ${total_c:,.2f}",
                font=ctk.CTkFont(weight="bold"), text_color="#5bc0de"
            ).pack(anchor="e", pady=(4, 0))

        def handle_add_part():
            sel = part_combo.get().strip()
            try:
                q_val = float(qty_entry.get().strip())
                if q_val <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showwarning("Invalid Qty", "Quantity must be greater than 0.", parent=popup)
                return

            if sel in part_map:
                _, p_name, p_sku, default_cost, _, _ = part_map[sel]
            else:
                p_name, p_sku, default_cost = sel, "", 0.0

            c_str = cost_override.get().strip().replace("$", "")
            try:
                u_val = float(c_str) if c_str else float(default_cost)
            except ValueError:
                messagebox.showwarning("Invalid Cost", "Unit cost must be a valid number.", parent=popup)
                return

            self.db.add_wo_part(wo_id, p_name, p_sku, q_val, u_val)
            cost_override.delete(0, "end")
            refresh_parts_ui()

        ctk.CTkButton(add_p_row, text="+ Add Part", width=90, fg_color="#2e8b57", command=handle_add_part).pack(side="left")
        refresh_parts_ui()

        # Technician Labor Hours Section
        ctk.CTkLabel(scroll, text="Technician Labor Hours:", font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", pady=(10, 4))
        labor_frame = ctk.CTkFrame(scroll, corner_radius=8, fg_color=("gray90", "gray18"))
        labor_frame.pack(fill="x", pady=(0, 10), ipadx=10, ipady=8)

        add_l_row = ctk.CTkFrame(labor_frame, fg_color="transparent")
        add_l_row.pack(fill="x", padx=10, pady=4)

        tech_entry = ctk.CTkEntry(add_l_row, placeholder_text="Technician Name", width=240)
        tech_entry.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(add_l_row, text="Hours:").pack(side="left", padx=2)
        hrs_entry = ctk.CTkEntry(add_l_row, width=70, placeholder_text="1.5")
        hrs_entry.pack(side="left", padx=(0, 8))

        labor_list_box = ctk.CTkFrame(labor_frame, fg_color="transparent")
        labor_list_box.pack(fill="x", padx=10, pady=4)

        def refresh_labor_ui():
            for w in labor_list_box.winfo_children():
                w.destroy()
            entries = self.db.get_wo_labor(wo_id)
            tot_h = 0.0
            for lid, t_name, hrs, dt_logged in entries:
                tot_h += float(hrs)
                r_f = ctk.CTkFrame(labor_list_box, fg_color="transparent")
                r_f.pack(fill="x", pady=2)
                ctk.CTkLabel(r_f, text=f"• {t_name} — {hrs:g} hrs ({dt_logged})", font=ctk.CTkFont(size=12)).pack(side="left")
                ctk.CTkButton(
                    r_f, text="✕", width=24, height=22, fg_color="#d9534f",
                    command=lambda row_id=lid: (self.db.delete_wo_labor(row_id), refresh_labor_ui())
                ).pack(side="right")
            ctk.CTkLabel(
                labor_list_box, text=f"Total Technician Hours: {tot_h:g} hrs",
                font=ctk.CTkFont(weight="bold"), text_color="#5bc0de"
            ).pack(anchor="e", pady=(4, 0))

        def handle_add_labor():
            t_name = tech_entry.get().strip()
            if not t_name:
                messagebox.showwarning("Missing Name", "Enter the technician's name.", parent=popup)
                return
            try:
                h_val = float(hrs_entry.get().strip())
                if h_val <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showwarning("Invalid Hours", "Enter valid hours worked (e.g., 1.5).", parent=popup)
                return
            self.db.add_wo_labor(wo_id, t_name, h_val)
            hrs_entry.delete(0, "end")
            refresh_labor_ui()

        ctk.CTkButton(add_l_row, text="+ Log Hours", width=95, fg_color="#2e8b57", command=handle_add_labor).pack(side="left")
        refresh_labor_ui()

        # Notes & Photos
        ctk.CTkLabel(scroll, text="Description / Notes:", font=ctk.CTkFont(weight="bold")).pack(anchor="w", pady=(8, 2))
        desc_display = ctk.CTkTextbox(scroll, height=75)
        desc_display.insert("1.0", desc or "No description provided.")
        desc_display.configure(state="disabled")
        desc_display.pack(fill="x", pady=(0, 12))

        images = parse_image_list(img_field)
        if images:
            ctk.CTkLabel(scroll, text=f"Attached Equipment Photos ({len(images)}):", font=ctk.CTkFont(weight="bold")).pack(anchor="w", pady=(5, 5))
            for fn in images:
                img_path = os.path.join(IMAGE_DIR, fn)
                if os.path.exists(img_path):
                    pil_img = Image.open(img_path)
                    pil_img.thumbnail((520, 400))
                    ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=pil_img.size)
                    img_lbl = ctk.CTkLabel(scroll, image=ctk_img, text="")
                    img_lbl.image = ctk_img
                    img_lbl.pack(pady=6)
