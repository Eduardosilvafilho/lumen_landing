"""Lumen 3D object library.

Soft "clay toy" objects for the landing page, modeled procedurally with Blender (bpy)
and rendered with Cycles to transparent PNGs. Brand palette only.

Usage:
  python blender/lumen3d.py OUT_DIR [object ...] [--size 900] [--samples 64]
  python blender/lumen3d.py OUT_DIR --turntable crib --frames 24
"""
import math
import os
import sys

import bpy
from mathutils import Euler, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "fonts", "FamiljenGrotesk-SemiBold.ttf")

# ---------------------------------------------------------------- palette
PALETTE = {
    "plum": "#5B3A4A",      # Lumen
    "rose": "#D7A8A3",      # Acolhimento
    "sand": "#EBDCC9",      # Equilíbrio
    "gold": "#D4AF7C",      # Confiança
    "cream": "#FAF8F4",     # Leveza
    "blush": "#F3DDD6",     # tint between rose and cream
    "well": "#EDE7E3",
    "lilac": "#E4CECE",
}


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_lin(h):
    h = h.lstrip("#")
    return [srgb_to_linear(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)] + [1.0]


_mats = {}


def mat(color, rough=0.55, coat=0.25, sheen=0.15, metal=0.0):
    key = (color, rough, coat, sheen, metal)
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new(f"clay_{color}_{rough}")
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = hex_lin(PALETTE.get(color, color))
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.35
    b.inputs["Sheen Weight"].default_value = sheen
    b.inputs["Sheen Tint"].default_value = hex_lin("#FFFFFF")
    b.inputs["Subsurface Weight"].default_value = 0.04
    b.inputs["Subsurface Radius"].default_value = (0.2, 0.12, 0.1)
    _mats[key] = m
    return m


# ---------------------------------------------------------------- helpers
def smooth(obj):
    if obj.type == "MESH":
        for p in obj.data.polygons:
            p.use_smooth = True
    return obj


def assign(obj, m):
    obj.data.materials.clear()
    obj.data.materials.append(m)
    return obj


def bevel(obj, width, segments=6):
    mod = obj.modifiers.new("bevel", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "NONE"
    mod.harden_normals = False
    return obj


def subsurf(obj, levels=2):
    mod = obj.modifiers.new("sub", "SUBSURF")
    mod.levels = levels
    mod.render_levels = levels
    return obj


def rbox(size, loc=(0, 0, 0), r=0.05, color="cream", rot=(0, 0, 0), **mk):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bevel(o, min(r, min(size) / 2 - 1e-3), 8)
    smooth(o)
    return assign(o, mat(color, **mk))


def cyl(radius, depth, loc=(0, 0, 0), rot=(0, 0, 0), color="cream", r=0.02, verts=48, **mk):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=loc, rotation=rot, vertices=verts)
    o = bpy.context.active_object
    if r:
        bevel(o, min(r, radius * 0.9, depth / 2 - 1e-3), 6)
    smooth(o)
    return assign(o, mat(color, **mk))


def sphere(radius, loc=(0, 0, 0), color="cream", scale=(1, 1, 1), **mk):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=loc, segments=64, ring_count=32)
    o = bpy.context.active_object
    o.scale = scale
    smooth(o)
    return assign(o, mat(color, **mk))


def torus(major, minor, loc=(0, 0, 0), rot=(0, 0, 0), color="cream", **mk):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, location=loc, rotation=rot,
                                     major_segments=96, minor_segments=32)
    o = bpy.context.active_object
    smooth(o)
    return assign(o, mat(color, **mk))


def curve_shape(points, extrude=0.1, bevel_depth=0.05, color="gold", loc=(0, 0, 0), rot=(0, 0, 0),
                scale=1.0, **mk):
    """points: list of (co, handle_left, handle_right) in 2D. Closed cyclic bezier, extruded & beveled."""
    cu = bpy.data.curves.new("shape", "CURVE")
    cu.dimensions = "2D"
    cu.fill_mode = "BOTH"
    cu.extrude = extrude
    cu.bevel_depth = bevel_depth
    cu.bevel_resolution = 8
    cu.resolution_u = 24
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for bp, (co, hl, hr) in zip(sp.bezier_points, points):
        bp.handle_left_type = "FREE"
        bp.handle_right_type = "FREE"
        bp.co = (co[0] * scale, co[1] * scale, 0)
        bp.handle_left = (hl[0] * scale, hl[1] * scale, 0)
        bp.handle_right = (hr[0] * scale, hr[1] * scale, 0)
    sp.use_cyclic_u = True
    o = bpy.data.objects.new("shape", cu)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = rot
    o.data.materials.append(mat(color, **mk))
    return o


def text3d(s, size=0.6, extrude=0.05, loc=(0, 0, 0), rot=(0, 0, 0), color="cream", **mk):
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body = s
    cu.font = bpy.data.fonts.load(FONT, check_existing=True)
    cu.size = size
    cu.extrude = extrude
    cu.bevel_depth = 0.012
    cu.bevel_resolution = 4
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    o = bpy.data.objects.new("txt", cu)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = rot
    o.data.materials.append(mat(color, **mk))
    return o


def group(objs, name):
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    for o in objs:
        o.parent = root
    return root


def boolean(target, cutter, op="DIFFERENCE"):
    m = target.modifiers.new("bool", "BOOLEAN")
    m.operation = op
    m.object = cutter
    m.solver = "EXACT"
    cutter.hide_render = True
    cutter.hide_viewport = True
    return target


# ---------------------------------------------------------------- shapes (2D)
def spark_points(k=0.16):
    """Lumen's four-point spark: sharp tips, concave soft sides (slightly uneven, hand-made)."""
    tips = [(0, 1.0), (0.92, 0), (0, -0.96), (-0.9, 0.02)]
    pts = []
    n = len(tips)
    for i, t in enumerate(tips):
        prev_t = tips[(i - 1) % n]
        next_t = tips[(i + 1) % n]
        hl = (t[0] + (prev_t[0] - t[0]) * 0.18 - t[0] * 0.55, t[1] + (prev_t[1] - t[1]) * 0.18 - t[1] * 0.55)
        hr = (t[0] + (next_t[0] - t[0]) * 0.18 - t[0] * 0.55, t[1] + (next_t[1] - t[1]) * 0.18 - t[1] * 0.55)
        pts.append((t, hl, hr))
    return pts


def heart_points():
    return [
        ((0, -1.0), (0.35, -0.55), (-0.35, -0.55)),
        ((-0.95, 0.25), (-1.0, -0.2), (-0.9, 0.75)),
        ((-0.48, 0.92), (-0.8, 0.95), (-0.2, 0.9)),
        ((0, 0.55), (-0.05, 0.8), (0.05, 0.8)),
        ((0.48, 0.92), (0.2, 0.9), (0.8, 0.95)),
        ((0.95, 0.25), (0.9, 0.75), (1.0, -0.2)),
    ]


# ---------------------------------------------------------------- objects
def build_spark():
    o = curve_shape(spark_points(), extrude=0.14, bevel_depth=0.09, color="gold", rough=0.38, coat=0.5,
                    rot=(math.radians(90), 0, 0))
    return group([o], "spark"), (math.radians(8), math.radians(-14))


def build_heart():
    mb = bpy.data.metaballs.new("heart")
    mb.resolution = 0.04
    mb.render_resolution = 0.02
    for side in (-1, 1):
        n = 14
        for i in range(n):
            t = i / (n - 1)
            e = mb.elements.new()
            e.co = (side * (0.46 * (1 - t) + 0.0 * t), 0, 0.32 * (1 - t) - 0.74 * t)
            e.radius = 0.56 * (1 - t) + 0.24 * t
            e.stiffness = 2.0
    e = mb.elements.new()
    e.co = (0, 0, 0.0)
    e.radius = 0.45
    e.stiffness = 1.5
    o = bpy.data.objects.new("heart", mb)
    bpy.context.collection.objects.link(o)
    o.scale = (1, 0.62, 1)
    o.data.materials.append(mat("rose", rough=0.45, coat=0.4, sheen=0.2))
    return group([o], "heart"), (math.radians(6), math.radians(-18))


def build_moon():
    m = sphere(1.0, color="gold", scale=(1, 0.42, 1), rough=0.45, coat=0.35)
    c = sphere(0.86, loc=(0.48, 0, 0.3), scale=(1, 1, 1))
    boolean(m, c)
    return group([m], "moon"), (math.radians(4), math.radians(-24))


def build_cloud():
    mb = bpy.data.metaballs.new("cloud")
    mb.resolution = 0.04
    mb.render_resolution = 0.025
    for (x, z, r) in [(-0.75, 0, 0.5), (-0.25, 0.25, 0.62), (0.35, 0.3, 0.7), (0.85, 0.02, 0.5), (0.1, -0.12, 0.6),
                      (-0.45, -0.15, 0.5), (0.55, -0.15, 0.5)]:
        e = mb.elements.new()
        e.co = (x, 0, z)
        e.radius = r
        e.stiffness = 2.0
    o = bpy.data.objects.new("cloud", mb)
    bpy.context.collection.objects.link(o)
    o.scale = (1, 0.7, 1)
    o.data.materials.append(mat("cream", rough=0.6, sheen=0.4, coat=0.1))
    return group([o], "cloud"), (math.radians(8), math.radians(-12))


def build_pearl(color="cream"):
    o = sphere(1.0, color=color, rough=0.22, coat=0.9, sheen=0.3)
    return group([o], "pearl"), (0, 0)


def build_pregnancy_test():
    parts = []
    body = rbox((0.36, 0.16, 2.2), r=0.08, color="cream", rough=0.4, coat=0.5)
    parts.append(body)
    cap = rbox((0.38, 0.18, 0.62), loc=(0, 0, -1.0), r=0.09, color="plum", rough=0.45, coat=0.4)
    parts.append(cap)
    # result window (oval) + lines
    win = rbox((0.2, 0.04, 0.5), loc=(0, -0.075, 0.35), r=0.07, color="well", rough=0.6)
    parts.append(win)
    for z in (0.47, 0.27):
        parts.append(rbox((0.13, 0.03, 0.045), loc=(0, -0.09, z), r=0.012, color="plum", rough=0.5))
    # sample window (small round)
    parts.append(cyl(0.065, 0.04, loc=(0, -0.075, -0.12), rot=(math.radians(90), 0, 0), color="well", r=0.015))
    # grip ridges near top
    for i in range(4):
        parts.append(rbox((0.3, 0.03, 0.025), loc=(0, -0.085, 0.82 + i * 0.07), r=0.01, color="sand"))
    g = group(parts, "test")
    g.rotation_euler = (0, math.radians(-18), 0)
    return g, (math.radians(10), math.radians(-22))


def build_stacker():
    parts = [cyl(0.95, 0.22, loc=(0, 0, 0.11), color="plum", r=0.08, rough=0.45),
             cyl(0.13, 2.0, loc=(0, 0, 1.0), color="sand", r=0.06)]
    rings = [("rose", 0.7, 0.26), ("gold", 0.6, 0.24), ("sand", 0.5, 0.22), ("cream", 0.4, 0.2), ("rose", 0.32, 0.17)]
    z = 0.22
    for color, R, rr in rings:
        z += rr
        parts.append(torus(R, rr, loc=(0, 0, z), color=color))
        z += rr * 0.92
    parts.append(sphere(0.28, loc=(0, 0, z + 0.2), color="plum", rough=0.4, coat=0.5))
    return group(parts, "stacker"), (math.radians(14), math.radians(-20))


BLOCK_COLORS = {"L": ("plum", "cream"), "U": ("rose", "plum"), "M": ("sand", "plum"), "E": ("gold", "cream"),
                "N": ("cream", "plum")}


def build_block(letter="L"):
    body, ink = BLOCK_COLORS.get(letter, ("cream", "plum"))
    parts = [rbox((1, 1, 1), r=0.14, color=body, rough=0.5)]
    parts.append(text3d(letter, size=0.72, extrude=0.05, loc=(0, -0.5, -0.02), rot=(math.radians(90), 0, 0),
                        color=ink, rough=0.45))
    # side face: small spark relief
    s = curve_shape(spark_points(), extrude=0.03, bevel_depth=0.015, color=ink, scale=0.26,
                    loc=(0.5, 0, 0), rot=(math.radians(90), 0, math.radians(90)))
    parts.append(s)
    return group(parts, f"block_{letter}"), (math.radians(12), math.radians(-30))


def build_rattle():
    parts = [cyl(0.11, 1.3, loc=(0, 0, -0.2), color="plum", r=0.05, rough=0.45),
             torus(0.32, 0.09, loc=(0, 0, -1.0), rot=(math.radians(90), 0, 0), color="gold"),
             sphere(0.55, loc=(0, 0, 0.75), color="rose"),
             torus(0.55, 0.06, loc=(0, 0, 0.75), color="cream"),
             sphere(0.08, loc=(0, -0.45, 1.05), color="cream", rough=0.3, coat=0.8),
             sphere(0.07, loc=(0.4, -0.3, 0.45), color="cream", rough=0.3, coat=0.8)]
    g = group(parts, "rattle")
    g.rotation_euler = (0, math.radians(24), 0)
    return g, (math.radians(10), math.radians(-14))


def build_bowl():
    parts = []
    bowl = sphere(1.0, color="rose", scale=(1, 1, 0.72))
    inner = sphere(0.88, loc=(0, 0, 0.1), scale=(1, 1, 0.72))
    top = rbox((3, 3, 2), loc=(0, 0, 1.12), r=0.0)
    boolean(bowl, inner)
    boolean(bowl, top)
    parts.append(bowl)
    parts.append(cyl(0.5, 0.12, loc=(0, 0, -0.72), color="rose", r=0.04))
    # food: soft mound
    parts.append(sphere(0.78, loc=(0, 0, 0.02), color="gold", scale=(1, 1, 0.38), rough=0.7, coat=0.0, sheen=0.3))
    # spoon
    sp = [rbox((0.12, 0.07, 1.5), loc=(0.0, 0, 0), r=0.035, color="plum", rough=0.4),
          sphere(0.22, loc=(0, 0, 0.88), color="plum", scale=(1, 0.35, 1.35), rough=0.4)]
    sg = group(sp, "spoon")
    sg.location = (0.55, 0.1, 0.6)
    sg.rotation_euler = (math.radians(-10), math.radians(-38), 0)
    parts.append(sg)
    return group(parts, "bowl"), (math.radians(22), math.radians(-16))


def build_calendar():
    parts = [rbox((1.6, 0.18, 1.7), r=0.1, color="cream", rough=0.5),
             rbox((1.6, 0.2, 0.42), loc=(0, -0.005, 0.68), r=0.1, color="plum", rough=0.45)]
    for x in (-0.45, 0.45):
        parts.append(torus(0.13, 0.04, loc=(x, 0, 0.92), rot=(0, math.radians(90), 0), color="gold"))
    # day grid
    for r_ in range(3):
        for c in range(4):
            x = -0.54 + c * 0.36
            z = 0.22 - r_ * 0.3
            hl = (r_ == 1 and c == 2)
            parts.append(cyl(0.085 if hl else 0.06, 0.04, loc=(x, -0.1, z), rot=(math.radians(90), 0, 0),
                             color="rose" if hl else "sand", r=0.015))
    parts.append(curve_shape(spark_points(), extrude=0.03, bevel_depth=0.02, color="gold", scale=0.11,
                             loc=(0.18, -0.15, -0.08), rot=(math.radians(90), 0, 0)))
    return group(parts, "calendar"), (math.radians(8), math.radians(-24))


def build_clipboard():
    parts = [rbox((1.5, 0.12, 2.0), r=0.12, color="plum", rough=0.45),
             rbox((1.25, 0.06, 1.7), loc=(0, -0.08, -0.08), r=0.05, color="cream", rough=0.6),
             rbox((0.62, 0.16, 0.26), loc=(0, -0.08, 0.92), r=0.08, color="gold", rough=0.35, coat=0.5)]
    for i in range(4):
        z = 0.45 - i * 0.36
        done = i < 2
        parts.append(cyl(0.09, 0.05, loc=(-0.42, -0.12, z), rot=(math.radians(90), 0, 0),
                         color="rose" if done else "well", r=0.02))
        parts.append(rbox((0.62 if i % 2 == 0 else 0.48, 0.04, 0.08), loc=(0.06 - (0 if i % 2 == 0 else 0.07), -0.115, z),
                          r=0.03, color="sand"))
    return group(parts, "clipboard"), (math.radians(8), math.radians(-20))


def build_bubble(color="cream", dots="plum", tail_left=True):
    parts = [rbox((1.9, 0.36, 1.1), r=0.3, color=color, rough=0.5, sheen=0.2)]
    sx = -0.55 if tail_left else 0.55
    tail = sphere(0.24, loc=(sx, 0, -0.52), color=color, scale=(1, 0.75, 1))
    parts.append(tail)
    for i, x in enumerate((-0.42, 0, 0.42)):
        parts.append(sphere(0.12, loc=(x, -0.18, 0.0), color=dots, rough=0.4, coat=0.4))
    return group(parts, "bubble"), (math.radians(6), math.radians(-16 if tail_left else 16))


def build_crib(with_mobile=True):
    parts = []
    W, D = 2.4, 1.3
    wood = dict(color="rose", rough=0.5)
    # posts
    for x in (-W / 2, W / 2):
        for y in (-D / 2, D / 2):
            parts.append(cyl(0.075, 1.75, loc=(x, y, 0.875), r=0.03, **wood))
            parts.append(sphere(0.11, loc=(x, y, 1.78), color="gold", rough=0.4, coat=0.5))
            parts.append(sphere(0.1, loc=(x, y, 0.02), color="plum"))
    # rails (front/back)
    for y in (-D / 2, D / 2):
        for z in (0.42, 1.42):
            parts.append(rbox((W, 0.1, 0.1), loc=(0, y, z), r=0.045, **wood))
        n = 14
        for i in range(n):
            x = -W / 2 + W * (i + 1) / (n + 1)
            parts.append(cyl(0.035, 1.0, loc=(x, y, 0.92), r=0.015, color="sand", rough=0.5))
    # end panels with arched top
    for x in (-W / 2, W / 2):
        parts.append(rbox((0.08, D, 0.98), loc=(x, 0, 0.93), r=0.035, color="sand", rough=0.5))
        parts.append(cyl(D / 2, 0.08, loc=(x, 0, 1.42), rot=(0, math.radians(90), 0), color="sand", r=0.03, verts=96))
        parts.append(curve_shape(spark_points(), extrude=0.02, bevel_depth=0.02, color="gold", scale=0.14,
                                 loc=(x + (0.06 if x > 0 else -0.06), 0, 1.45),
                                 rot=(math.radians(90), 0, math.radians(90))))
    # mattress, blanket, pillow
    parts.append(rbox((W - 0.16, D - 0.14, 0.24), loc=(0, 0, 0.6), r=0.1, color="cream", rough=0.65, sheen=0.4))
    parts.append(rbox((W * 0.55, D - 0.1, 0.12), loc=(0.35, 0, 0.75), r=0.06, color="plum", rough=0.7, sheen=0.5))
    parts.append(rbox((0.1, D - 0.1, 0.13), loc=(0.35 - W * 0.275 + 0.05, 0, 0.77), r=0.05, color="cream",
                      rough=0.7, sheen=0.5))
    parts.append(sphere(0.32, loc=(-0.72, 0, 0.8), color="cream", scale=(0.85, 1.3, 0.45), rough=0.7, sheen=0.5))
    if with_mobile:
        mx = W / 2
        top = 3.05
        parts.append(cyl(0.04, top - 1.78, loc=(mx, 0, 1.78 + (top - 1.78) / 2), color="plum", r=0.015))
        parts.append(torus(0.32, 0.035, loc=(mx - 0.32, 0, top), rot=(math.radians(90), 0, 0), color="plum"))
        hub = (mx - 0.62, 0, top - 0.1)
        parts.append(sphere(0.08, loc=hub, color="gold", rough=0.35, coat=0.6))
        arms = [(0.75, 0.0), (-0.75, 0.0), (0, 0.6), (0, -0.6)]
        hang = ["moon", "spark", "cloud", "pearl"]
        for (dx, dy), what in zip(arms, hang):
            ax, ay = hub[0] + dx, hub[1] + dy
            L = math.hypot(dx, dy)
            ang = math.atan2(dy, dx)
            parts.append(cyl(0.022, L, loc=(hub[0] + dx / 2, hub[1] + dy / 2, hub[2]),
                             rot=(0, math.radians(90), ang), color="plum", r=0.008))
            drop = 0.5 if what in ("moon", "cloud") else 0.65
            parts.append(cyl(0.008, drop, loc=(ax, ay, hub[2] - drop / 2), color="plum", r=0, verts=12))
            z = hub[2] - drop - 0.18
            if what == "moon":
                m = sphere(0.24, loc=(ax, ay, z), color="gold", scale=(1, 0.42, 1), rough=0.45, coat=0.35)
                c = sphere(0.21, loc=(ax + 0.12, ay, z + 0.07))
                boolean(m, c)
                parts.append(m)
            elif what == "spark":
                parts.append(curve_shape(spark_points(), extrude=0.04, bevel_depth=0.03, color="gold", scale=0.22,
                                         loc=(ax, ay, z), rot=(math.radians(90), 0, 0), rough=0.38, coat=0.5))
            elif what == "cloud":
                for (cx, cz, cr) in [(-0.12, 0, 0.14), (0.04, 0.06, 0.17), (0.18, -0.01, 0.13)]:
                    parts.append(sphere(cr, loc=(ax + cx, ay, z + cz), color="cream", scale=(1, 0.75, 1),
                                        rough=0.6, sheen=0.4))
            else:
                parts.append(sphere(0.15, loc=(ax, ay, z), color="rose", rough=0.25, coat=0.9))
    return group(parts, "crib"), (math.radians(16), math.radians(-28))


OBJECTS = {
    "spark": build_spark,
    "heart": build_heart,
    "moon": build_moon,
    "cloud": build_cloud,
    "pearl": lambda: build_pearl("cream"),
    "pearl-rose": lambda: build_pearl("rose"),
    "pearl-gold": lambda: build_pearl("gold"),
    "pregnancy-test": build_pregnancy_test,
    "stacker": build_stacker,
    "block-L": lambda: build_block("L"),
    "block-U": lambda: build_block("U"),
    "block-M": lambda: build_block("M"),
    "block-E": lambda: build_block("E"),
    "block-N": lambda: build_block("N"),
    "rattle": build_rattle,
    "bowl": build_bowl,
    "calendar": build_calendar,
    "clipboard": build_clipboard,
    "bubble": lambda: build_bubble("cream", "plum", True),
    "bubble-rose": lambda: build_bubble("rose", "cream", False),
    "crib": build_crib,
}


# ---------------------------------------------------------------- scene
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats.clear()


def setup_scene(size, samples):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.render.film_transparent = True
    sc.render.resolution_x = size
    sc.render.resolution_y = size
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = -0.15
    # world: warm soft ambient
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = hex_lin("#FFF7F2")
    bg.inputs["Strength"].default_value = 0.35

    def area(name, loc, energy, size, color="#FFF4EA"):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        ld.color = hex_lin(color)[:3]
        lo = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(lo)
        lo.location = loc
        d = Vector((0, 0, 0)) - Vector(loc)
        lo.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        return lo

    area("key", (-5, -6, 7), 1500, 5, "#FFFAF5")
    area("fill", (6, -5, 2), 260, 6, "#FBEFEA")
    area("rim", (2, 6, 5), 600, 4, "#FFE9D6")
    area("bounce", (0, -2, -6), 120, 8, "#F3DDD6")


def frame_camera(root, tilt, yaw, size):
    sc = bpy.context.scene
    root.rotation_euler = (root.rotation_euler[0], root.rotation_euler[1], root.rotation_euler[2] + yaw)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in sc.objects:
        if o.type in ("MESH", "CURVE", "FONT", "META") and not o.hide_render:
            ev = o.evaluated_get(dg)
            try:
                me = ev.to_mesh()
            except RuntimeError:
                continue
            if me is None:
                continue
            mw = ev.matrix_world
            pts.extend(mw @ v.co for v in me.vertices)
            ev.to_mesh_clear()
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    center = (lo + hi) / 2
    radius = max((p - center).length for p in pts)
    cam_d = bpy.data.cameras.new("cam")
    cam_d.lens = 70
    cam = bpy.data.objects.new("cam", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    fov = 2 * math.atan(cam_d.sensor_width / 2 / cam_d.lens)
    dist = radius / math.sin(fov / 2) * 1.04
    direction = Vector((0, -math.cos(tilt), math.sin(tilt)))
    cam.location = center + direction * dist
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()


def render(name, out_dir, size=900, samples=64, frames=0):
    reset()
    setup_scene(size, samples)
    root, (tilt, yaw) = OBJECTS[name]()
    frame_camera(root, tilt, yaw, size)
    sc = bpy.context.scene
    if frames:
        base = root.rotation_euler[2]
        for f in range(frames):
            root.rotation_euler[2] = base + 2 * math.pi * f / frames
            sc.render.filepath = os.path.join(out_dir, f"{name}-turn-{f:02d}.png")
            bpy.ops.render.render(write_still=True)
            print("rendered", sc.render.filepath, flush=True)
        return
    sc.render.filepath = os.path.join(out_dir, f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print("rendered", sc.render.filepath, flush=True)


if __name__ == "__main__":
    args = sys.argv[1:]
    out = args.pop(0)
    os.makedirs(out, exist_ok=True)

    def opt(flag, default):
        if flag in args:
            i = args.index(flag)
            v = args[i + 1]
            del args[i:i + 2]
            return type(default)(v)
        return default

    size = opt("--size", 900)
    samples = opt("--samples", 64)
    frames = opt("--frames", 0)
    turn = opt("--turntable", "")
    if turn:
        render(turn, out, size, samples, frames or 24)
    else:
        for n in (args or list(OBJECTS)):
            render(n, out, size, samples)
