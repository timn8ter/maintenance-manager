import os
import subprocess
import sys
import tempfile
from fpdf import FPDF
from database import IMAGE_DIR

def export_work_order_pdf(row, steps):
    """Generates a printable PDF work order sheet and opens it in the default viewer."""
    wo_id, title, asset, priority, wo_status, due_date, desc, img_file, created_at, completed_at = row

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
    pdf.cell(48, 7, f"Created: {created_at[:10]}", border=1, fill=True, new_x="LMARGIN", new_y="NEXT")
    if completed_at:
        pdf.cell(0, 7, f"Completed At: {completed_at}", border=1, fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)

    # Preventative Maintenance Checklist (if applicable)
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

    # Description / Notes
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Description / Technician Notes:", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    pdf.set_x(pdf.l_margin)
    clean_desc = (desc or "No notes provided.").encode("latin-1", "replace").decode("latin-1")
    pdf.multi_cell(0, 6, clean_desc, border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)

    # Attached Photo (if present)
    if img_file:
        img_path = os.path.join(IMAGE_DIR, img_file)
        if os.path.exists(img_path):
            pdf.set_x(pdf.l_margin)
            pdf.set_font("Helvetica", "B", 12)
            pdf.cell(0, 8, "Attached Equipment Photo:", new_x="LMARGIN", new_y="NEXT")
            pdf.image(img_path, w=95)
            pdf.ln(6)

    # Sign-off Footer
    pdf.ln(8)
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
