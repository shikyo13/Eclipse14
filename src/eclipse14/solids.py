"""Small vocabulary of solids on top of manifold3d. Every result is a closed mesh by construction."""

from math import cos, radians, sin

import numpy as np
from manifold3d import CrossSection, FillRule, JoinType, Manifold, Mesh, OpType

FINE = 240  # sides on a full circle of the outer parts
SMALL = 64  # sides on small round features


def outline(points):
    return CrossSection([np.asarray(points, float)], fillrule=FillRule.NonZero)


def eight_sided(end, end_half, side, half_width):
    """A rectangle with its corners cut to facets: flat ends at +-end, straight sides at +-half_width."""
    quarter = [(end, end_half), (side, half_width)]
    upper = quarter + [(-x, y) for x, y in quarter[::-1]]
    return outline(upper + [(-x, -y) for x, y in upper])


def disc(radius, x=0.0, y=0.0, sides=FINE):
    return CrossSection.circle(radius, sides).translate((x, y))


def rounded(shape, radius):
    """Round every corner of a flat shape, inside and out."""
    return (
        shape.offset(-radius, JoinType.Round, 2.0, SMALL)
        .offset(2 * radius, JoinType.Round, 2.0, SMALL)
        .offset(-radius, JoinType.Round, 2.0, SMALL)
    )


def plate(shape, z0, z1):
    """Extrude a flat shape (or a list of points) up Z."""
    shape = shape if isinstance(shape, CrossSection) else outline(shape)
    return shape.extrude(z1 - z0).translate((0, 0, z0))


def bar_x(points_yz, x0, x1):
    """Extrude an outline given in (y, z) along X."""
    shape = points_yz if isinstance(points_yz, CrossSection) else outline(points_yz)
    return shape.extrude(x1 - x0).transform(np.array([[0, 0, 1, x0], [1, 0, 0, 0], [0, 1, 0, 0]], float))


def box(x0, x1, y0, y1, z0, z1):
    return Manifold.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))


def cylinder(radius, z0, z1, x=0.0, y=0.0, sides=FINE):
    return Manifold.cylinder(z1 - z0, radius, radius, sides).translate((x, y, z0))


def cylinder_x(radius, x0, x1, y, z, sides=128, end_radius=None):
    """Round bar along X, or a cone when `end_radius` differs."""
    end = radius if end_radius is None else end_radius
    return Manifold.cylinder(x1 - x0, radius, end, sides).transform(np.array([[0, 0, 1, x0], [1, 0, 0, y], [0, 1, 0, z]], float))


def revolved(profile_rz, degrees=360.0, start=0.0, sides=FINE):
    """Turn an outline given in (r, z) about the Z axis."""
    return outline(profile_rz).revolve(sides, degrees).rotate((0, 0, start))


def ring(r0, r1, z0, z1, sides=FINE):
    return plate(disc(r1, sides=sides) - disc(r0, sides=sides), z0, z1)


def turned(solid, degrees):
    return solid.rotate((0, 0, degrees))


def union(parts):
    return Manifold.batch_boolean(list(parts), OpType.Add)


def from_arrays(vertices, faces):
    solid = Manifold(Mesh(np.asarray(vertices, np.float32), np.asarray(faces, np.uint32)))
    if solid.is_empty() or solid.volume() <= 0:
        raise ValueError(f"mesh did not make a solid: {solid.status()}")
    return solid


def arrays(solid):
    mesh = solid.to_mesh()
    return np.asarray(mesh.vert_properties[:, :3], float), np.asarray(mesh.tri_verts, int)


def single_body(name, solid):
    """The solid itself, or an error if a boolean left loose pieces or nothing at all."""
    pieces = [p for p in solid.decompose() if p.volume() > 1e-4]
    if len(pieces) != 1:
        raise ValueError(f"{name} came out as {len(pieces)} pieces")
    return pieces[0]


def shared_volume(a, b):
    both = a ^ b
    return 0.0 if both.is_empty() else both.volume()


def polar(radius, degrees, z=None):
    x, y = radius * cos(radians(degrees)), radius * sin(radians(degrees))
    return (x, y) if z is None else (x, y, z)
