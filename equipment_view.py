import os
import subprocess
import sys
from tkinter import filedialog, messagebox
import customtkinter as ctk
from PIL import Image
from database import IMAGE_DIR, MANUAL_DIR
from image_helpers import parse_image_list, serialize_image_list, copy_images_to_storage, copy_pdfs_to_storage

class EquipmentView(ctk.CTkFrame):
    def __init__(self, parent, db):
        super().__init__(parent, fg_color="transparent")
        self.db = db

        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.pack(fill="x", padx=25, pady=(20, 10))

        ctk.CTkLabel(
            top_bar, text="Equipment Registry", font=ctk.CTkFont(size=26, weight="bold")
        ).pack(side="left")

        ctk.CTkButton(
            top_bar, text="+ Add Equipment", height=38,
            fg_color="#2e8b57", hover_color="#246b43", font=ctk.CTkFont(weight="bold"),
            command=lambda: self.open_form_popup(existing_row=None)
        ).pack(side="right")

        search_bar = ctk.CTkFrame(self, fg_color="transparent")
        search_bar.pack(fill="x", padx=25, pady=(0, 10))

        self.search_entry = ctk.CTkEntry(
            search_bar, placeholder_text="Search by asset name, department, manufacturer, or serial #...", width=400
        )
        self.search_entry.pack(side="left")
        self.search_entry.bind("<KeyRelease>", lambda _: self.refresh_list())

        self.equip_scroll = ctk.CTkScrollableFrame(self)
        self.equip_scroll.pack(fill="both", expand=True, padx=25, pady=(5, 20))

        self.refresh_list()

    def refresh_list(self):
        for widget in self.equip_scroll.winfo_children():
            widget.destroy()

        search = self.search_entry.get().strip()
        items = self.db.get_all_equipment(search_query=search)

        if not items:
            ctk.CTkLabel(
                self.equip_scroll,
                text="No equipment registered yet. Click '+ Add Equipment' to add your first machine!",
                text_color="gray"
            ).pack(pady=40)
            return

        for row in items:
            eq_id, name, dept, mfg, model, serial, notes, img_field, manual_field, created_at = row
            img_list = parse_image_list(img_field)
            pdf_list = parse_image_list(manual_field)

            card = ctk.CTkFrame(self.equip_scroll, corner_radius=8)
            card.pack(fill="x", pady=5, padx=5)

            info_frame = ctk.CTkFrame(card, fg_color="transparent")
            info_frame.pack(side="left", fill="both", expand=True, padx=15, pady=10)

            dept_badge = f"  [{dept}]" if dept else ""
            ctk.CTkLabel(
                info_frame, text=f"{name}{dept_badge}", font=ctk.CTkFont(size=16, weight="bold")
            ).pack(anchor="w")

            specs = []
            if mfg:
                specs.append(f"Mfg: {mfg}")
            if model:
                specs.append(f"Model: {model}")
            if serial:
                specs.append(f"S/N: {serial}")
            if img_list:
                specs.append(f"📷 {len(img_list)} Photo(s)")
            if pdf_list:
                specs.append(f"📄 {len(pdf_list)} PDF(s)")
            cur_hrs = self.db.get_machine_hours(name)
            specs.append(f"⏱️ Meter: {cur_hrs:g} hrs")

            sub_text = "  |  ".join(specs) if specs else "No manufacturer/model details recorded"
            ctk.CTkLabel(info_frame, text=sub_text, font=ctk.CTkFont(size=12), text_color="gray70").pack(anchor="w", pady=(2, 0))

            btns = ctk.CTkFrame(card, fg_color="transparent")
            btns.pack(side="right", padx=15, pady=10)

            def prompt_meter(m_name=name, old_h=cur_hrs):
                dialog = ctk.CTkInputDialog(text=f"Enter current operating hours for {m_name}\n(Previous: {old_h:g} hrs):", title="Update Hour Meter")
                val_str = dialog.get_input()
                if val_str is not None and val_str.strip():
                    try:
                        new_h = float(val_str.strip())
                        if new_h < 0:
                            raise ValueError
                        self.db.update_machine_hours(m_name, new_h)
                        self.refresh_list()
                    except ValueError:
                        messagebox.showwarning("Invalid Hours", "Please enter a valid positive number.")

            ctk.CTkButton(
                btns, text="Log Hours", width=85, fg_color="#3b7a57", hover_color="#2e6145",
                command=prompt_meter
            ).pack(side="left", padx=4)

            ctk.CTkButton(
                btns, text="Edit", width=70, fg_color="#d9822b", hover_color="#b5691e",
                command=lambda r=row: self.open_form_popup(existing_row=r)
            ).pack(side="left", padx=5)

            ctk.CTkButton(
                btns, text="Inspect Machine", width=120,
                command=lambda r=row: self.open_detail_popup(r)
            ).pack(side="left", padx=5)

            def quick_del_eq(eid=eq_id, m_name=name):
                if messagebox.askyesno("Delete Equipment", f"Permanently delete '{m_name}' from the Equipment Registry?"):
                    self.db.delete_equipment(eid)
                    self.refresh_list()

            ctk.CTkButton(
                btns, text="Delete", width=68,
                fg_color="#d9534f", hover_color="#b52b27",
                command=quick_del_eq
            ).pack(side="left", padx=5)

    def open_pdf(self, pdf_path):
        if not os.path.exists(pdf_path):
            messagebox.showerror("File Missing", "Could not find the PDF manual in the manuals folder.")
            return
        try:
            if sys.platform.startswith("win"):
                os.startfile(pdf_path)
            elif sys.platform == "darwin":
                subprocess.run(["open", pdf_path])
            else:
                subprocess.run(["xdg-open", pdf_path])
        except Exception as e:
            messagebox.showerror("Error Opening PDF", f"Could not open PDF viewer:\n{e}")

    def open_form_popup(self, existing_row=None):
        is_edit = existing_row is not None
        photo_items = [{"type": "saved", "val": fn} for fn in parse_image_list(existing_row[7])] if is_edit else []
        pdf_items = [{"type": "saved", "val": fn} for fn in parse_image_list(existing_row[8])] if is_edit else []

        popup = ctk.CTkToplevel(self)
        popup.title("Edit Equipment" if is_edit else "Register New Equipment")
        popup.geometry("820x660")
        popup.grab_set()

        ctk.CTkLabel(
            popup, text="Edit Machine / Asset" if is_edit else "Add New Machine / Asset",
            font=ctk.CTkFont(size=22, weight="bold")
        ).pack(anchor="w", padx=20, pady=(15, 10))

        body = ctk.CTkFrame(popup, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=20, pady=5)
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=2)
        body.grid_rowconfigure(0, weight=1)

        left = ctk.CTkFrame(body, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 15))

        ctk.CTkLabel(left, text="Asset Name / ID *", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        name_entry = ctk.CTkEntry(left, placeholder_text="e.g., CNC Mill #2")
        name_entry.pack(fill="x", pady=(2, 8))

        ctk.CTkLabel(left, text="Department / Production Line", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        dept_entry = ctk.CTkEntry(left, placeholder_text="e.g., Machining / Line B")
        dept_entry.pack(fill="x", pady=(2, 8))

        ctk.CTkLabel(left, text="Manufacturer", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        mfg_entry = ctk.CTkEntry(left, placeholder_text="e.g., Haas, Siemens")
        mfg_entry.pack(fill="x", pady=(2, 8))

        ms_frame = ctk.CTkFrame(left, fg_color="transparent")
        ms_frame.pack(fill="x", pady=(0, 8))
        ms_frame.grid_columnconfigure((0, 1), weight=1)

        m_col = ctk.CTkFrame(ms_frame, fg_color="transparent")
        m_col.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ctk.CTkLabel(m_col, text="Model #", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        model_entry = ctk.CTkEntry(m_col)
        model_entry.pack(fill="x", pady=(2, 0))

        s_col = ctk.CTkFrame(ms_frame, fg_color="transparent")
        s_col.grid(row=0, column=1, sticky="ew")
        ctk.CTkLabel(s_col, text="Serial #", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        serial_entry = ctk.CTkEntry(s_col)
        serial_entry.pack(fill="x", pady=(2, 0))

        ctk.CTkLabel(left, text="Equipment Notes / Specs", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        notes_box = ctk.CTkTextbox(left, height=110)
        notes_box.pack(fill="both", expand=True, pady=(2, 10))

        # Right Column: Multi-Photo + Multi-PDF Galleries
        right = ctk.CTkFrame(body, corner_radius=10)
        right.grid(row=0, column=1, sticky="nsew", pady=(5, 10))

        ctk.CTkLabel(right, text="Machine Photos", font=ctk.CTkFont(weight="bold")).pack(pady=(10, 2))
        photo_gallery = ctk.CTkScrollableFrame(right, height=130)
        photo_gallery.pack(fill="both", expand=True, padx=10, pady=2)

        def refresh_photo_gallery():
            for w in photo_gallery.winfo_children():
                w.destroy()
            if not photo_items:
                ctk.CTkLabel(photo_gallery, text="No photos", text_color="gray").pack(pady=20)
                return
            for idx, item in enumerate(photo_items):
                full_p = os.path.join(IMAGE_DIR, item["val"]) if item["type"] == "saved" else item["val"]
                row_f = ctk.CTkFrame(photo_gallery, corner_radius=6)
                row_f.pack(fill="x", pady=2, padx=2)
                if os.path.exists(full_p):
                    img = Image.open(full_p)
                    img.thumbnail((42, 42))
                    ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=img.size)
                    lbl = ctk.CTkLabel(row_f, image=ctk_img, text="")
                    lbl.image = ctk_img
                    lbl.pack(side="left", padx=4, pady=3)
                ctk.CTkLabel(row_f, text=os.path.basename(full_p), font=ctk.CTkFont(size=10), wraplength=120).pack(side="left", padx=3)
                ctk.CTkButton(
                    row_f, text="✕", width=24, height=22, fg_color="#d9534f",
                    command=lambda i=idx: (photo_items.pop(i), refresh_photo_gallery())
                ).pack(side="right", padx=4)

        def pick_eq_photos():
            paths = filedialog.askopenfilenames(
                title="Select Machine Photos (Hold Ctrl/Shift for multiple)",
                filetypes=[("Image Files", "*.png *.jpg *.jpeg *.bmp *.webp")]
            )
            for p in paths:
                photo_items.append({"type": "new", "val": p})
            if paths:
                refresh_photo_gallery()

        ctk.CTkButton(right, text="+ Add Photos...", height=28, command=pick_eq_photos).pack(pady=(3, 10))

        ctk.CTkLabel(right, text="Manuals & Schematics (PDF)", font=ctk.CTkFont(weight="bold")).pack(pady=(4, 2))
        pdf_gallery = ctk.CTkScrollableFrame(right, height=130)
        pdf_gallery.pack(fill="both", expand=True, padx=10, pady=2)

        def refresh_pdf_gallery():
            for w in pdf_gallery.winfo_children():
                w.destroy()
            if not pdf_items:
                ctk.CTkLabel(pdf_gallery, text="No PDFs attached", text_color="gray").pack(pady=20)
                return
            for idx, item in enumerate(pdf_items):
                disp_name = f"Saved Manual #{idx + 1}.pdf" if item["type"] == "saved" else os.path.basename(item["val"])
                row_f = ctk.CTkFrame(pdf_gallery, corner_radius=6)
                row_f.pack(fill="x", pady=2, padx=2)
                ctk.CTkLabel(row_f, text=f"📄 {disp_name}", font=ctk.CTkFont(size=11), wraplength=165).pack(side="left", padx=6, pady=4)
                ctk.CTkButton(
                    row_f, text="✕", width=24, height=22, fg_color="#d9534f",
                    command=lambda i=idx: (pdf_items.pop(i), refresh_pdf_gallery())
                ).pack(side="right", padx=4)

        def pick_eq_pdfs():
            paths = filedialog.askopenfilenames(
                title="Select PDF Manuals (Hold Ctrl/Shift for multiple)",
                filetypes=[("PDF Documents", "*.pdf")]
            )
            for p in paths:
                pdf_items.append({"type": "new", "val": p})
            if paths:
                refresh_pdf_gallery()

        ctk.CTkButton(right, text="+ Add PDF Manuals...", height=28, command=pick_eq_pdfs).pack(pady=(3, 10))

        if is_edit:
            eq_id, name, dept, mfg, model, serial, notes, _, _, _ = existing_row
            name_entry.insert(0, name or "")
            dept_entry.insert(0, dept or "")
            mfg_entry.insert(0, mfg or "")
            model_entry.insert(0, model or "")
            serial_entry.insert(0, serial or "")
            notes_box.insert("1.0", notes or "")

        refresh_photo_gallery()
        refresh_pdf_gallery()

        def save_equipment():
            name = name_entry.get().strip()
            if not name:
                messagebox.showwarning("Missing Info", "Asset Name / ID is required.", parent=popup)
                return

            final_imgs = []
            new_img_iter = iter(copy_images_to_storage([it["val"] for it in photo_items if it["type"] == "new"]))
            for it in photo_items:
                final_imgs.append(it["val"] if it["type"] == "saved" else next(new_img_iter))

            final_pdfs = []
            new_pdf_iter = iter(copy_pdfs_to_storage([it["val"] for it in pdf_items if it["type"] == "new"]))
            for it in pdf_items:
                final_pdfs.append(it["val"] if it["type"] == "saved" else next(new_pdf_iter))

            try:
                if is_edit:
                    self.db.update_equipment(
                        existing_row[0], name, dept_entry.get().strip(), mfg_entry.get().strip(),
                        model_entry.get().strip(), serial_entry.get().strip(),
                        notes_box.get("1.0", "end").strip(), serialize_image_list(final_imgs), serialize_image_list(final_pdfs)
                    )
                else:
                    self.db.add_equipment(
                        name, dept_entry.get().strip(), mfg_entry.get().strip(),
                        model_entry.get().strip(), serial_entry.get().strip(),
                        notes_box.get("1.0", "end").strip(), serialize_image_list(final_imgs), serialize_image_list(final_pdfs)
                    )
                popup.destroy()
                self.refresh_list()
                messagebox.showinfo("Saved", f"Equipment '{name}' saved!")
            except Exception as e:
                messagebox.showerror("Error", f"Could not save equipment:\n{e}", parent=popup)

        btn_bar = ctk.CTkFrame(popup, fg_color="transparent")
        btn_bar.pack(fill="x", padx=20, pady=(5, 15))

        ctk.CTkButton(
            btn_bar, text="Save Changes" if is_edit else "Save Equipment", height=42,
            fg_color="#2e8b57", hover_color="#246b43", font=ctk.CTkFont(size=15, weight="bold"),
            command=save_equipment
        ).pack(side="left", fill="x", expand=True, padx=(0, 8 if is_edit else 0))

        if is_edit:
            def delete_this_eq():
                if messagebox.askyesno("Delete Equipment", f"Permanently delete '{existing_row[1]}'?", parent=popup):
                    self.db.delete_equipment(existing_row[0])
                    popup.destroy()
                    self.refresh_list()

            ctk.CTkButton(
                btn_bar, text="Delete", width=100, height=42,
                fg_color="#d9534f", hover_color="#b52b27", font=ctk.CTkFont(weight="bold"),
                command=delete_this_eq
            ).pack(side="right")

    def open_detail_popup(self, row):
        eq_id, name, dept, mfg, model, serial, notes, img_field, manual_field, created_at = row

        popup = ctk.CTkToplevel(self)
        popup.title(f"Equipment Details: {name}")
        popup.geometry("640x660")
        popup.grab_set()

        scroll = ctk.CTkScrollableFrame(popup)
        scroll.pack(fill="both", expand=True, padx=15, pady=15)

        ctk.CTkLabel(scroll, text=name, font=ctk.CTkFont(size=22, weight="bold")).pack(anchor="w", pady=(5, 2))
        ctk.CTkLabel(scroll, text=f"Department / Line: {dept or 'N/A'}", font=ctk.CTkFont(size=15)).pack(anchor="w", pady=(0, 10))

        pdfs = parse_image_list(manual_field)
        if pdfs:
            ctk.CTkLabel(scroll, text=f"Attached Manuals & Schematics ({len(pdfs)}):", font=ctk.CTkFont(weight="bold")).pack(anchor="w", pady=(4, 4))
            for idx, pdf_fn in enumerate(pdfs, start=1):
                pdf_full_path = os.path.join(MANUAL_DIR, pdf_fn)
                ctk.CTkButton(
                    scroll, text=f"📄 Open Machine Document #{idx} (PDF)", height=36,
                    fg_color="#1f6aa5", font=ctk.CTkFont(weight="bold"),
                    command=lambda p=pdf_full_path: self.open_pdf(p)
                ).pack(fill="x", pady=3)

        meta = (
            f"Manufacturer: {mfg or 'N/A'}\n"
            f"Model Number: {model or 'N/A'}\n"
            f"Serial Number: {serial or 'N/A'}\n"
            f"Registered On: {created_at}"
        )
        ctk.CTkLabel(
            scroll, text=meta, justify="left",
            fg_color=("gray88", "gray20"), corner_radius=8, padx=12, pady=10
        ).pack(fill="x", pady=8)

        ctk.CTkLabel(scroll, text="Equipment Notes / Specs:", font=ctk.CTkFont(weight="bold")).pack(anchor="w", pady=(10, 2))
        notes_display = ctk.CTkTextbox(scroll, height=90)
        notes_display.insert("1.0", notes or "No notes recorded.")
        notes_display.configure(state="disabled")
        notes_display.pack(fill="x", pady=(0, 15))

        # Machine Repair & Maintenance History Log
        ctk.CTkLabel(scroll, text="Maintenance & Repair History:", font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", pady=(10, 4))
        hist_box = ctk.CTkFrame(scroll, corner_radius=8, fg_color=("gray90", "gray18"))
        hist_box.pack(fill="x", pady=(0, 15), ipadx=8, ipady=6)

        past_wos = self.db.get_equipment_history(name)
        if not past_wos:
            ctk.CTkLabel(hist_box, text="No past work orders recorded for this machine.", text_color="gray").pack(pady=12)
        else:
            for w_id, w_title, w_prio, w_stat, w_due, w_comp, w_dt, _ in past_wos:
                w_parts = self.db.get_wo_parts(w_id)
                p_cost = sum(float(p[3]) * float(p[4]) for p in w_parts)
                w_labor = self.db.get_wo_labor(w_id)
                l_hrs = sum(float(l[2]) for l in w_labor)

                row_f = ctk.CTkFrame(hist_box, fg_color=("gray84", "gray24"), corner_radius=6)
                row_f.pack(fill="x", padx=8, pady=4)

                dt_val = float(w_dt) if w_dt else 0.0
                date_lbl = f"Completed: {w_comp[:10]}" if w_comp else f"Due: {w_due or 'N/A'}"
                line1 = f"#{w_id} • {w_title}  [{w_stat}]"
                line2 = f"{date_lbl}  |  Downtime: {dt_val:g}h  |  Tech Hrs: {l_hrs:g}h  |  Parts: ${p_cost:,.2f}"

                ctk.CTkLabel(row_f, text=line1, font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=10, pady=(4, 0))
                ctk.CTkLabel(row_f, text=line2, font=ctk.CTkFont(size=11), text_color="#5bc0de").pack(anchor="w", padx=10, pady=(0, 4))

        images = parse_image_list(img_field)
        if images:
            ctk.CTkLabel(scroll, text=f"Equipment Photos ({len(images)}):", font=ctk.CTkFont(weight="bold")).pack(anchor="w", pady=(5, 5))
            for fn in images:
                img_path = os.path.join(IMAGE_DIR, fn)
                if os.path.exists(img_path):
                    pil_img = Image.open(img_path)
                    pil_img.thumbnail((500, 380))
                    ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=pil_img.size)
                    img_lbl = ctk.CTkLabel(scroll, image=ctk_img, text="")
                    img_lbl.image = ctk_img
                    img_lbl.pack(pady=6)
