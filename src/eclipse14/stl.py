"""Binary STL files."""

import numpy as np

from .solids import arrays


def write_stl(path, solid):
    vertices, faces = arrays(solid)
    corners = vertices[faces]
    normals = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    normals /= np.maximum(np.linalg.norm(normals, axis=1), 1e-12)[:, None]
    records = np.zeros(len(faces), dtype=[("normal", "<f4", 3), ("corners", "<f4", (3, 3)), ("spare", "<u2")])
    records["normal"], records["corners"] = normals, corners
    path.write_bytes(b"\0" * 80 + len(faces).to_bytes(4, "little") + records.tobytes())
