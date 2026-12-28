import os
from tkinter import messagebox
import customtkinter as ctk
from PIL import Image
from database import IMAGE_DIR
from pdf_export import export_work_order_pdf

class HistoryView(ctk.CTkFrame):
    def __init__(self, parent, db):
        super().__init__(parent, fg_color="transparent")
        self.db = db

        header = ctk.CTkLabel(
            self, text="Work Orders & Historical Log", font=ctk.CTkFont(size=26, weight="bold")
        )
        header.pack(anchor="w", padx=25, pady=(20, 10))

        filter_bar = ctk.CTkFrame(self, fg_color="transparent")
        filter_bar.pack(fill="x", padx=25, pady=(0, 10))

        self.status_filter = ctk.CTkSegmentedButton(
            filter_bar, values=["All", "Open", "Completed"], command=lambda _: self.refresh_list()
        )
        self.status_filter.set("All")
        self.status_filter.pack(side="left", padx=(0, 15))

        self.search_entry = ctk.CTkEntry(
            filter_bar, placeholder_text="Search by title or machine...", width=260
        )
        self.search_entry.pack(side="left", padx=(0, 10))
        self.search_entry.bind("<KeyRelease>", lambda _: self.refresh_list())

        self.wo_scroll = ctk.CTkScrollableFrame(self)
        self.wo_scroll.pack(fill="both", expand=True, padx=25, pady=(5, 20))

        self.refresh_list()

    def refresh_list(self):
        for widget in self.wo_scroll.winfo_children():
            widget.destroy()

        status = self.status_filter.get()
        search = self.search_entry.get().strip()
        orders = self.db.get_work_orders(status_filter=status, search_query=search)

        if not orders:
            ctk.CTkLabel(
                self.wo_scroll, text="No work orders match your filter.", text_color="gray"
            ).pack(pady=40)
            return

        priority_colors = {
            "Low": "#5bc0de",
            "Medium": "#f0ad4e",
            "High": "#e67e22",
            "Critical": "#d9534f"
        }

        for row in orders:
            wo_id, title, asset, priority, wo_status, due_date, desc, img_file, created_at, completed_at = row
            steps = self.db.get_wo_steps(wo_id)

            card = ctk.CTkFrame(self.wo_scroll, corner_radius=8)
            card.pack(fill="x", pady=5, padx=5)

            info_frame = ctk.CTkFrame(card, fg_color="transparent")
            info_frame.pack(side="left", fill="both", expand=True, padx=15, pady=10)

            top_line = f"#{wo_id}  •  {title}   [{asset}]"
            ctk.CTkLabel(info_frame, text=top_line, font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w")

            due_text = f"Due: {due_date}" if due_date else "No due date"
            photo_badge = "  |  Photo" if img_file else ""
            step_badge = ""
            if steps:
                done_cnt = sum(1 for s in steps if s[3] == 1)
                step_badge = f"  |  Checklist: {done_cnt}/{len(steps)}"

            sub_line = f"Status: {wo_status}  |  Priority: {priority}  |  {due_text}{step_badge}{photo_badge}"
            ctk.CTkLabel(
                info_frame, text=sub_line, font=ctk.CTkFont(size=12),
                text_color=priority_colors.get(priority, "gray")
            ).pack(anchor="w", pady=(2, 0))

            btn_frame = ctk.CTkFrame(card, fg_color="transparent")
            btn_frame.pack(side="right", padx=15, pady=10)

            ctk.CTkButton(
                btn_frame, text="View Details", width=105,
                command=lambda r=row: self.open_detail_popup(r)
            ).pack(side="left", padx=5)

            if wo_status == "Open":
                ctk.CTkButton(
                    btn_frame, text="Mark Complete", width=115,
                    fg_color="#2e8b57", hover_color="#246b43",
                    command=lambda wid=wo_id: self.mark_complete(wid)
                ).pack(side="left", padx=5)

    def mark_complete(self, wo_id):
        if messagebox.askyesno("Confirm Completion", f"Mark Work Order #{wo_id} as Completed?"):
            self.db.complete_work_order(wo_id)
            self.refresh_list()

    def open_detail_popup(self, row):
        wo_id, title, asset, priority, wo_status, due_date, desc, img_file, created_at, completed_at = row

        popup = ctk.CTkToplevel(self)
        popup.title(f"Work Order #{wo_id} Details")
        popup.geometry("640x640")
        popup.grab_set()

        def on_close():
            popup.destroy()
            self.refresh_list()

        popup.protocol("WM_DELETE_WINDOW", on_close)

        scroll = ctk.CTkScrollableFrame(popup)
        scroll.pack(fill="both", expand=True, padx=15, pady=15)

        # Header + Print Button
        hdr_row = ctk.CTkFrame(scroll, fg_color="transparent")
        hdr_row.pack(fill="x", pady=(5, 2))

        ctk.CTkLabel(hdr_row, text=f"#{wo_id}: {title}", font=ctk.CTkFont(size=20, weight="bold")).pack(side="left")

        def print_this_wo():
            latest_steps = self.db.get_wo_steps(wo_id)
            export_work_order_pdf(row, latest_steps)

        ctk.CTkButton(
            hdr_row, text="Print / Export PDF", width=140,
            fg_color="#1f6aa5", font=ctk.CTkFont(weight="bold"),
            command=print_this_wo
        ).pack(side="right")

        ctk.CTkLabel(scroll, text=f"Machine / Asset: {asset}", font=ctk.CTkFont(size=15)).pack(anchor="w", pady=(0, 10))

        meta_text = (
            f"Status: {wo_status}   |   Priority: {priority}\n"
            f"Due Date: {due_date or 'N/A'}\n"
            f"Created: {created_at}\n"
            f"Completed: {completed_at or 'Not yet completed'}"
        )
        ctk.CTkLabel(
            scroll, text=meta_text, justify="left",
            fg_color=("gray88", "gray20"), corner_radius=8, padx=12, pady=10
        ).pack(fill="x", pady=8)

        steps = self.db.get_wo_steps(wo_id)
        if steps:
            ctk.CTkLabel(
                scroll, text="Preventative Maintenance Checklist:", font=ctk.CTkFont(size=15, weight="bold")
            ).pack(anchor="w", pady=(10, 5))

            checklist_box = ctk.CTkFrame(scroll, corner_radius=8, fg_color=("gray90", "gray18"))
            checklist_box.pack(fill="x", pady=(0, 15), ipadx=10, ipady=8)

            for step_id, step_order, step_text, is_done in steps:
                var = ctk.IntVar(value=is_done)
                cb = ctk.CTkCheckBox(
                    checklist_box,
                    text=f"{step_order}. {step_text}",
                    variable=var,
                    command=lambda sid=step_id, v=var: self.db.toggle_wo_step(sid, v.get())
                )
                if wo_status == "Completed":
                    cb.configure(state="disabled")
                cb.pack(anchor="w", padx=12, pady=4)

        ctk.CTkLabel(scroll, text="Description / Notes:", font=ctk.CTkFont(weight="bold")).pack(anchor="w", pady=(5, 2))
        desc_display = ctk.CTkTextbox(scroll, height=90)
        desc_display.insert("1.0", desc or "No description provided.")
        desc_display.configure(state="disabled")
        desc_display.pack(fill="x", pady=(0, 15))

        if img_file:
            img_path = os.path.join(IMAGE_DIR, img_file)
            if os.path.exists(img_path):
                ctk.CTkLabel(scroll, text="Attached Equipment Photo:", font=ctk.CTkFont(weight="bold")).pack(anchor="w", pady=(5, 5))
                pil_img = Image.open(img_path)
                pil_img.thumbnail((520, 400))
                ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=pil_img.size)
                img_lbl = ctk.CTkLabel(scroll, image=ctk_img, text="")
                img_lbl.image = ctk_img
                img_lbl.pack(pady=5)
