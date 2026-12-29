from tkinter import messagebox
import customtkinter as ctk

class InventoryView(ctk.CTkFrame):
    def __init__(self, parent, db):
        super().__init__(parent, fg_color="transparent")
        self.db = db

        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.pack(fill="x", padx=25, pady=(20, 10))

        ctk.CTkLabel(
            top_bar, text="Parts & Cost Catalog", font=ctk.CTkFont(size=26, weight="bold")
        ).pack(side="left")

        ctk.CTkButton(
            top_bar, text="+ Add Part", height=38,
            fg_color="#2e8b57", hover_color="#246b43", font=ctk.CTkFont(weight="bold"),
            command=lambda: self.open_part_form(existing_row=None)
        ).pack(side="right")

        search_bar = ctk.CTkFrame(self, fg_color="transparent")
        search_bar.pack(fill="x", padx=25, pady=(0, 10))

        self.search_entry = ctk.CTkEntry(
            search_bar, placeholder_text="Search by part name, part number / SKU, or notes...", width=400
        )
        self.search_entry.pack(side="left")
        self.search_entry.bind("<KeyRelease>", lambda _: self.refresh_list())

        self.parts_scroll = ctk.CTkScrollableFrame(self)
        self.parts_scroll.pack(fill="both", expand=True, padx=25, pady=(5, 20))

        self.refresh_list()

    def refresh_list(self):
        for widget in self.parts_scroll.winfo_children():
            widget.destroy()

        search = self.search_entry.get().strip()
        parts = self.db.get_catalog_parts(search_query=search)

        if not parts:
            ctk.CTkLabel(
                self.parts_scroll,
                text="No parts in catalog yet. Click '+ Add Part' to add common spare parts and unit costs!",
                text_color="gray"
            ).pack(pady=40)
            return

        for row in parts:
            part_id, name, sku, unit_cost, notes, created_at = row

            card = ctk.CTkFrame(self.parts_scroll, corner_radius=8)
            card.pack(fill="x", pady=5, padx=5)

            info = ctk.CTkFrame(card, fg_color="transparent")
            info.pack(side="left", fill="both", expand=True, padx=15, pady=10)

            sku_badge = f"  [Part #: {sku}]" if sku else ""
            ctk.CTkLabel(
                info, text=f"{name}{sku_badge}", font=ctk.CTkFont(size=16, weight="bold")
            ).pack(anchor="w")

            note_str = f"  |  {notes}" if notes else ""
            sub = f"Unit Cost: ${unit_cost:,.2f}{note_str}"
            ctk.CTkLabel(info, text=sub, font=ctk.CTkFont(size=12), text_color="#5bc0de").pack(anchor="w", pady=(2, 0))

            ctk.CTkButton(
                card, text="Edit", width=70, fg_color="#d9822b", hover_color="#b5691e",
                command=lambda r=row: self.open_part_form(existing_row=r)
            ).pack(side="right", padx=15, pady=10)

    def open_part_form(self, existing_row=None):
        is_edit = existing_row is not None

        popup = ctk.CTkToplevel(self)
        popup.title("Edit Part" if is_edit else "Add New Part")
        popup.geometry("460x440")
        popup.grab_set()

        ctk.CTkLabel(
            popup, text="Edit Catalog Part" if is_edit else "Add Part to Catalog",
            font=ctk.CTkFont(size=20, weight="bold")
        ).pack(anchor="w", padx=20, pady=(15, 10))

        form = ctk.CTkFrame(popup, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=20, pady=5)

        ctk.CTkLabel(form, text="Part Name *", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        name_entry = ctk.CTkEntry(form, placeholder_text="e.g., Hydraulic Return Filter")
        name_entry.pack(fill="x", pady=(2, 10))

        ctk.CTkLabel(form, text="Part Number / SKU", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        sku_entry = ctk.CTkEntry(form, placeholder_text="e.g., HF-6555")
        sku_entry.pack(fill="x", pady=(2, 10))

        ctk.CTkLabel(form, text="Unit Cost ($) *", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        cost_entry = ctk.CTkEntry(form, placeholder_text="0.00")
        cost_entry.pack(fill="x", pady=(2, 10))

        ctk.CTkLabel(form, text="Vendor / Notes", font=ctk.CTkFont(weight="bold")).pack(anchor="w")
        notes_entry = ctk.CTkEntry(form, placeholder_text="e.g., McMaster-Carr #4421K12")
        notes_entry.pack(fill="x", pady=(2, 10))

        if is_edit:
            part_id, name, sku, unit_cost, notes, _ = existing_row
            name_entry.insert(0, name or "")
            sku_entry.insert(0, sku or "")
            cost_entry.insert(0, f"{unit_cost:.2f}")
            notes_entry.insert(0, notes or "")
        else:
            cost_entry.insert(0, "0.00")

        def save_part():
            p_name = name_entry.get().strip()
            if not p_name:
                messagebox.showwarning("Missing Info", "Part Name is required.", parent=popup)
                return
            try:
                cost_val = float(cost_entry.get().strip().replace("$", ""))
                if cost_val < 0:
                    raise ValueError
            except ValueError:
                messagebox.showwarning("Invalid Cost", "Unit Cost must be a valid number (e.g., 24.50).", parent=popup)
                return

            if is_edit:
                self.db.update_catalog_part(existing_row[0], p_name, sku_entry.get().strip(), cost_val, notes_entry.get().strip())
            else:
                self.db.add_catalog_part(p_name, sku_entry.get().strip(), cost_val, notes_entry.get().strip())

            popup.destroy()
            self.refresh_list()
            messagebox.showinfo("Saved", f"Part '{p_name}' saved!")

        btn_bar = ctk.CTkFrame(popup, fg_color="transparent")
        btn_bar.pack(fill="x", padx=20, pady=(10, 15))

        ctk.CTkButton(
            btn_bar, text="Save Changes" if is_edit else "Save Part", height=40,
            fg_color="#2e8b57", hover_color="#246b43", font=ctk.CTkFont(weight="bold"),
            command=save_part
        ).pack(side="left", fill="x", expand=True, padx=(0, 8 if is_edit else 0))

        if is_edit:
            def delete_part():
                if messagebox.askyesno("Delete Part", f"Remove '{existing_row[1]}' from catalog?", parent=popup):
                    self.db.delete_catalog_part(existing_row[0])
                    popup.destroy()
                    self.refresh_list()

            ctk.CTkButton(
                btn_bar, text="Delete", width=90, height=40,
                fg_color="#d9534f", hover_color="#b52b27", font=ctk.CTkFont(weight="bold"),
                command=delete_part
            ).pack(side="right")
