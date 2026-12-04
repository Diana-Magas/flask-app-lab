import os
import secrets

from flask import current_app
from PIL import Image


def save_avatar(file_storage):
    """Зберігає аватар до 256x256 у static/uploads/avatars, повертає ім'я файлу."""
    folder = os.path.join(current_app.root_path, "static", "uploads", "avatars")
    os.makedirs(folder, exist_ok=True)

    filename = secrets.token_hex(8) + ".png"
    img = Image.open(file_storage).convert("RGB")
    img.thumbnail((256, 256))
    img.save(os.path.join(folder, filename), "PNG")
    return filename