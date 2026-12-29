import os
import shutil
import subprocess
import sys
import uuid
from tkinter import filedialog, messagebox
import customtkinter as ctk
from PIL import Image
from database import IMAGE_DIR, MANUAL_DIR

class EquipmentView(ctk.CTkFrame):
    def __init__(self, parent, db):
        super().__init__(parent, fg_color="transparent")
        self.db = db
        self.selected_image_path = None
        self.selected_manual_path = None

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
            eq_id, name, dept, mfg, model, serial, notes, img_file, manual_file, created_at = row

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
            if img_file:
                specs.append("Photo")
            if manual_file:
                specs.append("Manual (PDF)")

            sub_text = "  |  ".join(specs) if specs else "No manufacturer/model details recorded"
            ctk.CTkLabel(info_frame, text=sub_text, font=ctk.CTkFont(size=12), text_color="gray70").pack(anchor="w", pady=(2, 0))

            btns = ctk.CTkFrame(card, fg_color="transparent")
            btns.pack(side="right", padx=15, pady=10)

            ctk.CTkButton(
                btns, text="Edit", width=70, fg_color="#d9822b", hover_color="#b5691e",
                command=lambda r=row: self.open_form_popup(existing_row=r)
            ).pack(side="left", padx=5)

            ctk.CTkButton(
                btns, text="Inspect Machine", width=120,
                command=lambda r=row: self.open_detail_popup(r)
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
        self.selected_image_path = None
        self.selected_manual_path = None
        is_edit = existing_row is not None

        popup = ctk.CTkToplevel(self)
        popup.title("Edit Equipment" if is_edit else "Register New Equipment")
        popup.geometry("680x630")
        popup.grab_set()

        ctk.CTkLabel(
            popup, text="Edit Machine / Asset" if is_edit else "Add New Machine / Asset",
            font=ctk.CTkFont(size=22, weight="bold")
        ).pack(anchor="w", padx=20, pady=(15, 10))

        body = ctk.CTkFrame(popup, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=20, pady=5)
        body.grid_columnconfigure(0, weight=2)
        body.grid_columnconfigure(1, weight=1)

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
        notes_box = ctk.CTkTextbox(left, height=90)
        notes_box.pack(fill="both", expand=True, pady=(2, 10))

        right = ctk.CTkFrame(body, corner_radius=10)
        right.grid(row=0, column=1, sticky="nsew", pady=(5, 10))

        ctk.CTkLabel(right, text="Machine Photo", font=ctk.CTkFont(weight="bold")).pack(pady=(12, 5))
        preview_lbl = ctk.CTkLabel(
            right, text="No photo", width=155, height=155,
            fg_color=("gray85", "gray20"), corner_radius=8
        )
        preview_lbl.pack(padx=12, pady=5)

        def show_preview(path):
            if path and os.path.exists(path):
                img = Image.open(path)
                img.thumbnail((145, 145))
                ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=img.size)
                preview_lbl.configure(image=ctk_img, text="")
                preview_lbl.image = ctk_img

        def pick_eq_photo():
            path = filedialog.askopenfilename(
                title="Select Machine Photo",
                filetypes=[("Image Files", "*.png *.jpg *.jpeg *.bmp *.webp")]
            )
            if path:
                self.selected_image_path = path
                show_preview(path)

        ctk.CTkButton(right, text="Attach / Replace Photo...", command=pick_eq_photo).pack(pady=(4, 15))

        ctk.CTkLabel(right, text="Operator Manual (PDF)", font=ctk.CTkFont(weight="bold")).pack(pady=(5, 2))
        manual_lbl = ctk.CTkLabel(right, text="No PDF selected", font=ctk.CTkFont(size=12), text_color="gray70", wraplength=180)
        manual_lbl.pack(pady=4)

        def pick_eq_manual():
            path = filedialog.askopenfilename(
                title="Select Operator Manual (PDF)",
                filetypes=[("PDF Documents", "*.pdf")]
            )
            if path:
                self.selected_manual_path = path
                manual_lbl.configure(text=os.path.basename(path), text_color="#5bc0de")

        ctk.CTkButton(right, text="Attach / Replace PDF...", command=pick_eq_manual).pack(pady=(4, 15))

        existing_img = ""
        existing_pdf = ""
        if is_edit:
            eq_id, name, dept, mfg, model, serial, notes, existing_img, existing_pdf, _ = existing_row
            name_entry.insert(0, name or "")
            dept_entry.insert(0, dept or "")
            mfg_entry.insert(0, mfg or "")
            model_entry.insert(0, model or "")
            serial_entry.insert(0, serial or "")
            notes_box.insert("1.0", notes or "")
            if existing_img:
                show_preview(os.path.join(IMAGE_DIR, existing_img))
            if existing_pdf:
                manual_lbl.configure(text="PDF Attached (Keep or Replace)", text_color="#5bc0de")

        def save_equipment():
            name = name_entry.get().strip()
            if not name:
                messagebox.showwarning("Missing Info", "Asset Name / ID is required.", parent=popup)
                return

            final_img = existing_img
            if self.selected_image_path:
                ext = os.path.splitext(self.selected_image_path)[1].lower()
                final_img = f"{uuid.uuid4().hex}{ext}"
                shutil.copy2(self.selected_image_path, os.path.join(IMAGE_DIR, final_img))

            final_pdf = existing_pdf
            if self.selected_manual_path:
                final_pdf = f"{uuid.uuid4().hex}.pdf"
                shutil.copy2(self.selected_manual_path, os.path.join(MANUAL_DIR, final_pdf))

            try:
                if is_edit:
                    self.db.update_equipment(
                        existing_row[0], name, dept_entry.get().strip(), mfg_entry.get().strip(),
                        model_entry.get().strip(), serial_entry.get().strip(),
                        notes_box.get("1.0", "end").strip(), final_img, final_pdf
                    )
                else:
                    self.db.add_equipment(
                        name, dept_entry.get().strip(), mfg_entry.get().strip(),
                        model_entry.get().strip(), serial_entry.get().strip(),
                        notes_box.get("1.0", "end").strip(), final_img, final_pdf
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
        eq_id, name, dept, mfg, model, serial, notes, img_file, manual_file, created_at = row

        popup = ctk.CTkToplevel(self)
        popup.title(f"Equipment Details: {name}")
        popup.geometry("600x600")
        popup.grab_set()

        scroll = ctk.CTkScrollableFrame(popup)
        scroll.pack(fill="both", expand=True, padx=15, pady=15)

        ctk.CTkLabel(scroll, text=name, font=ctk.CTkFont(size=22, weight="bold")).pack(anchor="w", pady=(5, 2))
        ctk.CTkLabel(scroll, text=f"Department / Line: {dept or 'N/A'}", font=ctk.CTkFont(size=15)).pack(anchor="w", pady=(0, 10))

        if manual_file:
            pdf_full_path = os.path.join(MANUAL_DIR, manual_file)
            ctk.CTkButton(
                scroll, text="Open Operator Manual (PDF)", height=38,
                fg_color="#1f6aa5", font=ctk.CTkFont(weight="bold"),
                command=lambda p=pdf_full_path: self.open_pdf(p)
            ).pack(fill="x", pady=(0, 10))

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

        if img_file:
            img_path = os.path.join(IMAGE_DIR, img_file)
            if os.path.exists(img_path):
                ctk.CTkLabel(scroll, text="Equipment Photo:", font=ctk.CTkFont(weight="bold")).pack(anchor="w", pady=(5, 5))
                pil_img = Image.open(img_path)
                pil_img.thumbnail((500, 380))
                ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=pil_img.size)
                img_lbl = ctk.CTkLabel(scroll, image=ctk_img, text="")
                img_lbl.image = ctk_img
                img_lbl.pack(pady=5)
