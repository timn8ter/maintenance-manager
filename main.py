import os
import shutil
import uuid
from datetime import datetime
from tkinter import filedialog, messagebox
import customtkinter as ctk
from PIL import Image
from database import Database, IMAGE_DIR
from history_view import HistoryView
from equipment_view import EquipmentView
from pm_view import PMView

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

class MaintenanceApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Maintenance Manager (CMMS)")
        self.geometry("1100x720")
        self.minsize(940, 620)

        self.db = Database()
        self.selected_image_path = None

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Left Sidebar
        self.sidebar = ctk.CTkFrame(self, width=220, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_rowconfigure(7, weight=1)

        self.logo_label = ctk.CTkLabel(
            self.sidebar, text="🔧 CMMS Pro", font=ctk.CTkFont(size=22, weight="bold")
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

        # Theme Switcher
        self.appearance_label = ctk.CTkLabel(self.sidebar, text="Theme:", anchor="w")
        self.appearance_label.grid(row=8, column=0, padx=20, pady=(10, 0), sticky="w")
        self.appearance_menu = ctk.CTkOptionMenu(
            self.sidebar, values=["System", "Dark", "Light"], command=self.change_theme
        )
        self.appearance_menu.grid(row=9, column=0, padx=20, pady=(5, 20), sticky="ew")

        # Right Main Container
        self.main_frame = ctk.CTkFrame(self, corner_radius=10)
        self.main_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)

        self.show_dashboard()

    def clear_main(self):
        for widget in self.main_frame.winfo_children():
            widget.destroy()

    def change_theme(self, new_theme):
        ctk.set_appearance_mode(new_theme)

    # ---------------- DASHBOARD PAGE ---------------- #

    def show_dashboard(self):
        self.clear_main()

        header = ctk.CTkLabel(
            self.main_frame, text="Maintenance Dashboard", font=ctk.CTkFont(size=26, weight="bold")
        )
        header.pack(anchor="w", padx=25, pady=(20, 15))

        stats = self.db.get_dashboard_stats()

        cards_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        cards_frame.pack(fill="x", padx=20, pady=10)
        cards_frame.grid_columnconfigure((0, 1, 2), weight=1)

        self._create_stat_card(cards_frame, "Open Work Orders", stats["open"], "#1f6aa5", col=0, target_filter="Open")
        self._create_stat_card(cards_frame, "Overdue Orders", stats["overdue"], "#d9534f", col=1, target_filter="Overdue")
        self._create_stat_card(cards_frame, "Completed Orders", stats["completed"], "#2e8b57", col=2, target_filter="Completed")

    def _create_stat_card(self, parent, title, count, color, col, target_filter):
        card = ctk.CTkFrame(parent, corner_radius=12, border_width=2, border_color=color, cursor="hand2")
        card.grid(row=0, column=col, padx=10, pady=10, sticky="nsew")

        lbl_title = ctk.CTkLabel(card, text=title, font=ctk.CTkFont(size=15, weight="bold"), cursor="hand2")
        lbl_title.pack(pady=(15, 5))

        lbl_count = ctk.CTkLabel(
            card, text=str(count), font=ctk.CTkFont(size=38, weight="bold"), text_color=color, cursor="hand2"
        )
        lbl_count.pack(pady=(0, 5))

        lbl_hint = ctk.CTkLabel(card, text="Click to view →", font=ctk.CTkFont(size=12), text_color="gray60", cursor="hand2")
        lbl_hint.pack(pady=(0, 12))

        for widget in (card, lbl_title, lbl_count, lbl_hint):
            widget.bind("<Button-1>", lambda _, f=target_filter: self.show_history(initial_filter=f))

    # ---------------- CREATE WORK ORDER PAGE ---------------- #

    def show_create_wo(self):
        self.clear_main()
        self.selected_image_path = None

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

        right_col = ctk.CTkFrame(form_container, corner_radius=10)
        right_col.grid(row=0, column=1, sticky="nsew", pady=(5, 15))

        ctk.CTkLabel(right_col, text="Equipment Photo", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=(15, 10))

        self.preview_label = ctk.CTkLabel(
            right_col, text="No picture attached", width=220, height=220,
            fg_color=("gray85", "gray20"), corner_radius=8
        )
        self.preview_label.pack(padx=15, pady=10)

        ctk.CTkButton(right_col, text="Select Picture...", command=self.pick_image).pack(pady=10)

        submit_btn = ctk.CTkButton(
            self.main_frame, text="Save & Submit Work Order", height=45,
            fg_color="#2e8b57", hover_color="#246b43", font=ctk.CTkFont(size=16, weight="bold"),
            command=self.submit_work_order
        )
        submit_btn.pack(fill="x", padx=25, pady=(5, 20))

    def pick_image(self):
        file_path = filedialog.askopenfilename(
            title="Select Equipment Photo",
            filetypes=[("Image Files", "*.png *.jpg *.jpeg *.bmp *.webp")]
        )
        if not file_path:
            return

        self.selected_image_path = file_path
        img = Image.open(file_path)
        img.thumbnail((210, 210))
        ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=img.size)
        self.preview_label.configure(image=ctk_img, text="")
        self.preview_label.image = ctk_img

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

        saved_filename = ""
        if self.selected_image_path:
            ext = os.path.splitext(self.selected_image_path)[1].lower()
            saved_filename = f"{uuid.uuid4().hex}{ext}"
            destination = os.path.join(IMAGE_DIR, saved_filename)
            shutil.copy2(self.selected_image_path, destination)

        try:
            self.db.create_work_order(title, asset, priority, due_date, description, saved_filename)
            messagebox.showinfo("Saved", "Work order created successfully!")
            self.show_dashboard()
        except Exception as e:
            messagebox.showerror("Database Error", f"Failed to save work order:\n{e}")

    # ---------------- NAVIGATION PAGES ---------------- #

    def show_history(self, initial_filter="All"):
        self.clear_main()
        view = HistoryView(self.main_frame, self.db, initial_filter=initial_filter)
        view.pack(fill="both", expand=True)

    def show_pm(self):
        self.clear_main()
        view = PMView(self.main_frame, self.db)
        view.pack(fill="both", expand=True)

    def show_equipment(self):
        self.clear_main()
        view = EquipmentView(self.main_frame, self.db)
        view.pack(fill="both", expand=True)

if __name__ == "__main__":
    app = MaintenanceApp()
    app.mainloop()
