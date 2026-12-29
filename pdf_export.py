import os
import subprocess
import sys
import tempfile
from fpdf import FPDF
from database import IMAGE_DIR
from image_helpers import parse_image_list

def export_work_order_pdf(row, steps, parts=None, labor=None, downtime_hours=0.0):
    """Generates a printable PDF work order sheet with checklists, parts, costs, hours, downtime, and photos."""
    wo_id, title, asset, priority, wo_status, due_date, desc, img_field, created_at, completed_at = row
    parts = parts or []
    labor = labor or []

    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    # Header Banner
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 10, f"MAINTENANCE WORK ORDER #{wo_id}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(180, 180, 180)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(5)

    # Title & Machine
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 8, f"Issue / Task: {title}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 12)
    pdf.cell(0, 7, f"Machine / Asset: {asset}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    # Metadata Grid
    pdf.set_fill_color(240, 240, 240)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(47, 7, f"Status: {wo_status}", border=1, fill=True)
    pdf.cell(48, 7, f"Priority: {priority}", border=1, fill=True)
    pdf.cell(47, 7, f"Due Date: {due_date or 'N/A'}", border=1, fill=True)
    pdf.cell(48, 7, f"Downtime: {downtime_hours:.2f} hrs", border=1, fill=True, new_x="LMARGIN", new_y="NEXT")
    if completed_at:
        pdf.cell(0, 7, f"Completed At: {completed_at}", border=1, fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)

    # Preventative Maintenance Checklist
    if steps:
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "Preventative Maintenance Checklist:", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 11)
        for _, step_order, step_text, is_done in steps:
            pdf.set_x(pdf.l_margin)
            box = "[X]" if is_done else "[  ]"
            clean_step = f"{box}  {step_order}. {step_text}".encode("latin-1", "replace").decode("latin-1")
            pdf.multi_cell(0, 7, clean_step, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(5)

    # Parts & Material Costs Table
    if parts:
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "Parts & Material Costs:", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_fill_color(235, 235, 235)
        pdf.cell(95, 7, "Part Name / SKU", border=1, fill=True)
        pdf.cell(25, 7, "Qty", border=1, fill=True)
        pdf.cell(35, 7, "Unit Cost", border=1, fill=True)
        pdf.cell(35, 7, "Line Total", border=1, fill=True, new_x="LMARGIN", new_y="NEXT")

        pdf.set_font("Helvetica", "", 10)
        total_parts_cost = 0.0
        for _, p_name, p_sku, qty, u_cost in parts:
            line_tot = float(qty) * float(u_cost)
            total_parts_cost += line_tot
            label = f"{p_name} ({p_sku})" if p_sku else p_name
            label = label[:45].encode("latin-1", "replace").decode("latin-1")
            pdf.cell(95, 7, label, border=1)
            pdf.cell(25, 7, f"{qty:g}", border=1)
            pdf.cell(35, 7, f"${u_cost:,.2f}", border=1)
            pdf.cell(35, 7, f"${line_tot:,.2f}", border=1, new_x="LMARGIN", new_y="NEXT")

        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(155, 7, "Total Parts Cost:", border=1, align="R")
        pdf.cell(35, 7, f"${total_parts_cost:,.2f}", border=1, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(5)

    # Technician Labor Hours Table
    if labor:
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "Technician Labor Hours:", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_fill_color(235, 235, 235)
        pdf.cell(110, 7, "Technician Name", border=1, fill=True)
        pdf.cell(45, 7, "Date Logged", border=1, fill=True)
        pdf.cell(35, 7, "Hours", border=1, fill=True, new_x="LMARGIN", new_y="NEXT")

        pdf.set_font("Helvetica", "", 10)
        total_hrs = 0.0
        for _, t_name, hrs, logged_at in labor:
            total_hrs += float(hrs)
            clean_t = t_name.encode("latin-1", "replace").decode("latin-1")
            pdf.cell(110, 7, clean_t, border=1)
            pdf.cell(45, 7, logged_at or "", border=1)
            pdf.cell(35, 7, f"{hrs:.2f}", border=1, new_x="LMARGIN", new_y="NEXT")

        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(155, 7, "Total Technician Hours:", border=1, align="R")
        pdf.cell(35, 7, f"{total_hrs:.2f} hrs", border=1, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(5)

    # Description / Notes
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Description / Technician Notes:", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    pdf.set_x(pdf.l_margin)
    clean_desc = (desc or "No notes provided.").encode("latin-1", "replace").decode("latin-1")
    pdf.multi_cell(0, 6, clean_desc, border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)

    # All Attached Photos
    images = parse_image_list(img_field)
    valid_paths = [os.path.join(IMAGE_DIR, f) for f in images if os.path.exists(os.path.join(IMAGE_DIR, f))]
    if valid_paths:
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, f"Attached Equipment Photos ({len(valid_paths)}):", new_x="LMARGIN", new_y="NEXT")
        for img_path in valid_paths:
            if pdf.get_y() > 210:
                pdf.add_page()
            pdf.image(img_path, w=85)
            pdf.ln(4)

    # Sign-off Footer
    pdf.ln(6)
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "", 11)
    pdf.cell(110, 8, "Technician Signature: ___________________________")
    pdf.cell(0, 8, "Date: _______________", new_x="LMARGIN", new_y="NEXT")

    out_path = os.path.join(tempfile.gettempdir(), f"WorkOrder_{wo_id}.pdf")
    pdf.output(out_path)

    if sys.platform.startswith("win"):
        os.startfile(out_path)
    elif sys.platform == "darwin":
        subprocess.run(["open", out_path])
    else:
        subprocess.run(["xdg-open", out_path])
