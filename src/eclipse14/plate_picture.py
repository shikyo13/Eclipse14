"""The shaded drawing of a plate that a project shows as its thumbnail."""

import io

import numpy as np
from PIL import Image, ImageDraw


def plate_picture(parts):
    """A shaded drawing of one plate for the project's thumbnail."""
    eye = np.array([0.45, -0.70, 0.55]) / np.linalg.norm([0.45, -0.70, 0.55])
    right = np.cross([0, 0, 1], eye)
    right /= np.linalg.norm(right)
    onto = np.column_stack([right, -np.cross(eye, right), eye])
    corners, depth, shade = [], [], []
    for (vertices, faces), shift, colour in parts:
        triangles = (vertices + shift)[faces]
        normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        normals /= np.maximum(np.linalg.norm(normals, axis=1), 1e-12)[:, None]
        front = normals @ eye > 0
        flat = triangles[front] @ onto
        corners.append(flat[:, :, :2])
        depth.append(flat[:, :, 2].mean(axis=1))
        light = 0.45 + 0.6 * np.maximum(0, normals[front] @ [0.15, -0.45, 0.88])
        tint = np.maximum(np.frombuffer(bytes.fromhex(colour.lstrip("#")[:6]), np.uint8), 48)
        shade.append((light[:, None] * tint).clip(0, 255).astype(np.uint8))
    corners, depth, shade = np.concatenate(corners), np.concatenate(depth), np.concatenate(shade)
    low, high = corners.min(axis=(0, 1)), corners.max(axis=(0, 1))
    pixels = ((corners - (low + high) / 2) * (940 / max(high - low)) + 512).round().astype(int)
    picture = Image.new("RGB", (1024, 1024), (244, 246, 248))
    pen = ImageDraw.Draw(picture)
    for k in np.argsort(depth):
        pen.polygon(pixels[k].ravel().tolist(), fill=tuple(shade[k].tolist()))
    return picture.resize((512, 512), Image.Resampling.LANCZOS)


def png(picture):
    buffer = io.BytesIO()
    picture.save(buffer, format="PNG")
    return buffer.getvalue()
