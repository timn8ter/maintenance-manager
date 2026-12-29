import csv
from datetime import datetime
from tkinter import filedialog, messagebox
import customtkinter as ctk

class MetricsView(ctk.CTkFrame):
    def __init__(self, parent, db):
        super().__init__(parent, fg_color="transparent")
        self.db = db

        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.pack(fill="x", padx=25, pady=(20, 10))

        ctk.CTkLabel(
            top_bar, text="Reliability & Downtime KPIs", font=ctk.CTkFont(size=26, weight="bold")
        ).pack(side="left")

        machines = ["All Machines"] + [eq[1] for eq in self.db.get_all_equipment()]
        self.machine_filter = ctk.CTkOptionMenu(
            top_bar, values=machines, width=220, command=lambda _: self.refresh_kpis()
        )
        self.machine_filter.set("All Machines")
        self.machine_filter.pack(side="right")

        ctk.CTkLabel(top_bar, text="Filter Machine:", font=ctk.CTkFont(weight="bold")).pack(side="right", padx=10)

        ctk.CTkButton(
            top_bar, text="Export KPI CSV", width=125,
            fg_color="#1f6aa5", font=ctk.CTkFont(weight="bold"),
            command=self.export_kpi_csv
        ).pack(side="right", padx=(10, 0))

        self.cards_container = ctk.CTkFrame(self, fg_color="transparent")
        self.cards_container.pack(fill="x", padx=20, pady=10)
        self.cards_container.grid_columnconfigure((0, 1, 2, 3), weight=1)

        self.breakdown_scroll = ctk.CTkScrollableFrame(self)
        self.breakdown_scroll.pack(fill="both", expand=True, padx=25, pady=(10, 20))

        self.refresh_kpis()

    def refresh_kpis(self):
        for w in self.cards_container.winfo_children():
            w.destroy()
        for w in self.breakdown_scroll.winfo_children():
            w.destroy()

        selected_machine = self.machine_filter.get()
        kpis = self.db.get_downtime_kpis(asset_filter=selected_machine)

        self._make_kpi_card(
            0, "Mean Time to Repair (MTTR)", f"{kpis['mttr']:.2f} hrs",
            f"Across {kpis['repair_count']} completed repair(s)", "#1f6aa5"
        )
        self._make_kpi_card(
            1, "Total Downtime", f"{kpis['total_downtime']:.2f} hrs",
            "Combined PM + Unplanned", "#d9534f"
        )
        self._make_kpi_card(
            2, "PM Downtime", f"{kpis['pm_downtime']:.2f} hrs",
            "Scheduled preventative stops", "#f0ad4e"
        )
        self._make_kpi_card(
            3, "Breakdown Downtime", f"{kpis['repair_downtime']:.2f} hrs",
            "Unplanned repair stops", "#e67e22"
        )

        ctk.CTkLabel(
            self.breakdown_scroll, text="Machine-by-Machine Downtime & Cost Summary",
            font=ctk.CTkFont(size=18, weight="bold")
        ).pack(anchor="w", padx=10, pady=(10, 10))

        all_machines = [eq[1] for eq in self.db.get_all_equipment()]
        if not all_machines:
            ctk.CTkLabel(self.breakdown_scroll, text="Register equipment to see per-machine KPI breakdowns.", text_color="gray").pack(pady=30)
            return

        for m_name in all_machines:
            if selected_machine != "All Machines" and m_name != selected_machine:
                continue
            m_kpi = self.db.get_downtime_kpis(asset_filter=m_name)

            wos = self.db.get_work_orders(status_filter="All", search_query=m_name)
            m_parts_cost = 0.0
            m_tech_hrs = 0.0
            for w in wos:
                if w[2] == m_name:
                    for p in self.db.get_wo_parts(w[0]):
                        m_parts_cost += float(p[3]) * float(p[4])
                    for l in self.db.get_wo_labor(w[0]):
                        m_tech_hrs += float(l[2])

            row_card = ctk.CTkFrame(self.breakdown_scroll, corner_radius=8)
            row_card.pack(fill="x", pady=4, padx=5)

            ctk.CTkLabel(row_card, text=m_name, font=ctk.CTkFont(size=15, weight="bold")).pack(side="left", padx=15, pady=12)

            stats_str = (
                f"MTTR: {m_kpi['mttr']:.2f}h   |   "
                f"Total DT: {m_kpi['total_downtime']:.2f}h   |   "
                f"PM DT: {m_kpi['pm_downtime']:.2f}h   |   "
                f"Tech Hours: {m_tech_hrs:g}h   |   "
                f"Parts Cost: ${m_parts_cost:,.2f}"
            )
            ctk.CTkLabel(row_card, text=stats_str, font=ctk.CTkFont(size=12), text_color="#5bc0de").pack(side="right", padx=15, pady=12)

    def export_kpi_csv(self):
        all_machines = [eq[1] for eq in self.db.get_all_equipment()]
        if not all_machines:
            messagebox.showinfo("No Equipment", "Register machines first to export KPI reports.")
            return

        save_path = filedialog.asksaveasfilename(
            title="Save Reliability & Downtime KPI Report",
            defaultextension=".csv",
            initialfile=f"Maintenance_KPIs_{datetime.now().strftime('%Y%m%d')}.csv",
            filetypes=[("CSV Spreadsheet (Excel)", "*.csv")]
        )
        if not save_path:
            return

        with open(save_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Machine / Asset", "MTTR (Hrs)", "Completed Repairs", "Total Downtime (Hrs)", "PM Downtime (Hrs)", "Breakdown Downtime (Hrs)", "Technician Hours", "Total Parts Cost ($)"])
            for m_name in all_machines:
                m_kpi = self.db.get_downtime_kpis(asset_filter=m_name)
                wos = self.db.get_work_orders(status_filter="All", search_query=m_name)
                m_parts_cost = 0.0
                m_tech_hrs = 0.0
                for w in wos:
                    if w[2] == m_name:
                        for p in self.db.get_wo_parts(w[0]):
                            m_parts_cost += float(p[3]) * float(p[4])
                        for l in self.db.get_wo_labor(w[0]):
                            m_tech_hrs += float(l[2])
                writer.writerow([
                    m_name, f"{m_kpi['mttr']:.2f}", m_kpi['repair_count'],
                    f"{m_kpi['total_downtime']:.2f}", f"{m_kpi['pm_downtime']:.2f}",
                    f"{m_kpi['repair_downtime']:.2f}", f"{m_tech_hrs:.2f}", f"{m_parts_cost:.2f}"
                ])

        messagebox.showinfo("Exported", f"KPI Report saved to:\n{save_path}")

    def _make_kpi_card(self, col, title, big_val, sub_text, color):
        card = ctk.CTkFrame(self.cards_container, corner_radius=12, border_width=2, border_color=color)
        card.grid(row=0, column=col, padx=8, pady=8, sticky="nsew")

        ctk.CTkLabel(card, text=title, font=ctk.CTkFont(size=14, weight="bold")).pack(pady=(12, 4))
        ctk.CTkLabel(card, text=big_val, font=ctk.CTkFont(size=28, weight="bold"), text_color=color).pack(pady=2)
        ctk.CTkLabel(card, text=sub_text, font=ctk.CTkFont(size=11), text_color="gray65").pack(pady=(2, 12))
