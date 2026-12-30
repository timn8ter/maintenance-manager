import os
import shutil
import uuid
from database import IMAGE_DIR

def parse_image_list(raw_str):
    """Converts a comma-separated string of filenames into a clean Python list."""
    if not raw_str:
        return []
    return [item.strip() for item in raw_str.split(",") if item.strip()]

def serialize_image_list(file_list):
    """Joins a list of filenames back into a comma-separated database string."""
    return ",".join([f.strip() for f in file_list if f.strip()])

def copy_images_to_storage(source_paths):
    """Copies a list of local image paths into IMAGE_DIR with unique UUIDs and returns their new filenames."""
    saved_names = []
    for path in source_paths:
        if path and os.path.exists(path):
            ext = os.path.splitext(path)[1].lower()
            unique_name = f"{uuid.uuid4().hex}{ext}"
            shutil.copy2(path, os.path.join(IMAGE_DIR, unique_name))
            saved_names.append(unique_name)
    return saved_names

from database import MANUAL_DIR

def copy_pdfs_to_storage(source_paths):
    """Copies a list of local PDF paths into MANUAL_DIR with unique UUIDs and returns their new filenames."""
    saved_names = []
    for path in source_paths:
        if path and os.path.exists(path):
            unique_name = f"{uuid.uuid4().hex}.pdf"
            shutil.copy2(path, os.path.join(MANUAL_DIR, unique_name))
            saved_names.append(unique_name)
    return saved_names
