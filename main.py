import customtkinter as ctk
from database import Database

# Set global theme
ctk.set_appearance_mode("System")  # Follows your OS theme (Dark or Light)
ctk.set_default_color_theme("blue")


class MaintenanceApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        # 1. Window Setup
        self.title("Maintenance Manager (CMMS)")
        self.geometry("1000x650")
        self.minsize(850, 550)

        # 2. Connect to our database layer
        self.db = Database()

        # 3. Configure Grid Layout (Column 0 = Sidebar, Column 1 = Main Area)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # 4. Build the Left Sidebar
        self.sidebar = ctk.CTkFrame(self, width=210, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_rowconfigure(5, weight=1)  # Pushes bottom items down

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

        # Appearance Mode Switcher at bottom of sidebar
        self.appearance_label = ctk.CTkLabel(self.sidebar, text="Theme:", anchor="w")
        self.appearance_label.grid(row=6, column=0, padx=20, pady=(10, 0), sticky="w")
        self.appearance_menu = ctk.CTkOptionMenu(
            self.sidebar, values=["System", "Dark", "Light"], command=self.change_theme
        )
        self.appearance_menu.grid(row=7, column=0, padx=20, pady=(5, 20), sticky="ew")

        # 5. Build the Right Main Container
        self.main_frame = ctk.CTkFrame(self, corner_radius=10)
        self.main_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)

        # Load the Dashboard first
        self.show_dashboard()

    def clear_main(self):
        """Removes all widgets from the right-hand panel before drawing a new page."""
        for widget in self.main_frame.winfo_children():
            widget.destroy()

    def change_theme(self, new_theme):
        ctk.set_appearance_mode(new_theme)

    # ---------------- PAGES ---------------- #

    def show_dashboard(self):
        self.clear_main()

        header = ctk.CTkLabel(
            self.main_frame, text="Maintenance Dashboard", font=ctk.CTkFont(size=26, weight="bold")
        )
        header.pack(anchor="w", padx=25, pady=(20, 15))

        # Fetch live numbers from database.py
        stats = self.db.get_dashboard_stats()

        # Container for the 3 stat cards
        cards_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        cards_frame.pack(fill="x", padx=20, pady=10)
        cards_frame.grid_columnconfigure((0, 1, 2), weight=1)

        self._create_stat_card(cards_frame, "Open Work Orders", stats["open"], "#1f6aa5", col=0)
        self._create_stat_card(cards_frame, "Overdue Orders", stats["overdue"], "#d9534f", col=1)
        self._create_stat_card(cards_frame, "Completed Orders", stats["completed"], "#2e8b57", col=2)

    def _create_stat_card(self, parent, title, count, color, col):
        card = ctk.CTkFrame(parent, corner_radius=12, border_width=2, border_color=color)
        card.grid(row=0, column=col, padx=10, pady=10, sticky="nsew")

        ctk.CTkLabel(card, text=title, font=ctk.CTkFont(size=15)).pack(pady=(15, 5))
        ctk.CTkLabel(
            card, text=str(count), font=ctk.CTkFont(size=36, weight="bold"), text_color=color
        ).pack(pady=(0, 15))

    def show_create_wo(self):
        self.clear_main()
        ctk.CTkLabel(
            self.main_frame, text="Create New Work Order (Step 4)", font=ctk.CTkFont(size=24, weight="bold")
        ).pack(pady=40)

    def show_history(self):
        self.clear_main()
        ctk.CTkLabel(
            self.main_frame, text="Work Orders & History (Step 5)", font=ctk.CTkFont(size=24, weight="bold")
        ).pack(pady=40)


if __name__ == "__main__":
    app = MaintenanceApp()
    app.mainloop()
