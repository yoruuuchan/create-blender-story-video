"""MORPHO | A mechanical butterfly, built entirely from geometry in Blender 5.3.

Run in a fresh background session:
    blender -b --factory-startup --python-exit-code 1 -P morpho.py -- --blend morpho.blend
Optional: --preview still.png --frame 1 --width 1280 --samples 16 --gpu
"""

import argparse
import random
import sys
from itertools import pairwise
from math import cos, pi, radians, sin, tau
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--blend", type=Path)
parser.add_argument("--preview", type=Path)
parser.add_argument("--frame", type=int, default=1)
parser.add_argument("--width", type=int, default=1920)
parser.add_argument("--samples", type=int, default=16)
parser.add_argument("--gpu", action="store_true")
parser.add_argument(
    "--clay", action="store_true", help="Use a single clay material to inspect the geometry."
)
parser.add_argument("--detail", action="store_true", help="Use the close-up of the balance wheel.")
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
if not args.blend and not args.preview:
    parser.error("Choose --blend or --preview")
if not bpy.app.background:
    raise RuntimeError("Use a fresh background session. This script creates a new scene.")
for out, suffix in ((args.blend, ".blend"), (args.preview, ".png")):
    if out is not None:
        if out.suffix.lower() != suffix:
            parser.error(f"Expected an output ending in {suffix}")
        if out.exists():
            raise FileExistsError(out)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
rng = random.Random(431)
FRAMES = 120
scene.frame_start, scene.frame_end = 1, FRAMES
scene.render.fps = 30
scene.render.resolution_x = args.width
scene.render.resolution_y = round(args.width * 9 / 16)
scene.render.resolution_percentage = 100
scene.render.engine = "CYCLES"
scene.render.use_persistent_data = True
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.compression = 15
scene.cycles.samples = args.samples
scene.cycles.use_denoising = True
scene.cycles.use_adaptive_sampling = False
scene.cycles.max_bounces = 5
scene.cycles.glossy_bounces = 4
scene.cycles.diffuse_bounces = 2
scene.cycles.sample_clamp_indirect = 4
scene.cycles.blur_glossy = 0.6
scene.cycles.use_animated_seed = False
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
if args.gpu:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.refresh_devices()
    if not any(d.type == "OPTIX" for d in prefs.devices):
        raise RuntimeError("No OptiX device found. Omit --gpu to use the CPU.")
    for d in prefs.devices:
        d.use = d.type == "OPTIX"
    scene.cycles.device = "GPU"


def collection(name):
    group = bpy.data.collections.new(name)
    scene.collection.children.link(group)
    return group


def obj(name, data=None, parent=None, at=(0, 0, 0)):
    ob = bpy.data.objects.new(name, data)
    group.objects.link(ob)
    ob.parent = parent
    ob.location = at
    return ob


def mesh(name, verts, faces, mat, parent=None, smooth=False, bevel=0):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    data.materials.append(mat)
    ob = obj(name, data, parent)
    if smooth:
        data.polygons.foreach_set("use_smooth", [True] * len(faces))
    if bevel:
        mod = ob.modifiers.new("Polished bevel", "BEVEL")
        mod.width, mod.segments = bevel, 3
        mod.harden_normals = True
        ob.modifiers.new("Face normals", "WEIGHTED_NORMAL")
    return ob


def material(name, rgb, metal, rough, coat=0, grain=0):
    mat = bpy.data.materials.new(name)
    if mat.node_tree is None:
        mat.use_nodes = True
    mat.diffuse_color = (*rgb, 1)
    tree = mat.node_tree
    p = tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*rgb, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Coat Roughness"].default_value = 0.115
    if grain:
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.location = (-650, -320)
        noise.inputs["Scale"].default_value = grain
        noise.inputs["Detail"].default_value = 2
        bump = tree.nodes.new("ShaderNodeBump")
        bump.location = (-350, -300)
        bump.inputs["Strength"].default_value = 0.18
        bump.inputs["Distance"].default_value = 0.0016
        tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        tree.links.new(bump.outputs["Normal"], p.inputs["Normal"])
    return mat


gold = material("18k champagne", (0.92, 0.51, 0.19), 0.97, 0.20, 0.18, 140)
polish = material("Pale gold / burnished lip", (1.0, 0.71, 0.37), 0.96, 0.15, 0.24)
bronze = material("Smoked brass", (0.41, 0.165, 0.045), 0.94, 0.27, 0, 200)
steel = material("Rhodium", (0.52, 0.61, 0.66), 0.97, 0.21, 0.18)
gun = material("Blued titanium", (0.042, 0.075, 0.111), 0.87, 0.27, 0.15, 280)
iron = material("Blackened plate", (0.006, 0.010, 0.018), 0.91, 0.5, 0, 230)
ink = material("Midnight enamel", (0.0025, 0.008, 0.022), 0.47, 0.185, 0.55)
ruby = material("Pivot / spinel", (0.48, 0.008, 0.032), 0.58, 0.123, 0.55)
opal = material("Glacial cabochon", (0.004, 0.36, 0.47), 0.53, 0.12, 0.62)
bead = material("Seed pearls", (0.8, 0.85, 0.79), 0.28, 0.18, 0.5)
scale_mat = material("Morpho / interference scales", (0.006, 0.31, 0.67), 0.59, 0.255, 0.21)
tree = scale_mat.node_tree
pigment = tree.nodes.new("ShaderNodeVertexColor")
pigment.layer_name = "Prism"
pigment.location = (-380, 290)
shader = tree.nodes.get("Principled BSDF")
tree.links.new(pigment.outputs["Color"], shader.inputs["Base Color"])
tree.links.new(pigment.outputs["Color"], shader.inputs["Emission Color"])
shader.inputs["Emission Strength"].default_value = 0.105


def lathe(name, pos, profile, mat, parent=None, n=64, closed=True, smooth=True):
    x, y, z = pos
    verts, faces = [], []
    m = len(profile)
    for i in range(n):
        c, s = cos(tau * i / n), sin(tau * i / n)
        verts.extend((x + r * c, y + r * s, z + h) for r, h in profile)
        a, b = i * m, ((i + 1) % n) * m
        for j in range(m if closed else m - 1):
            k = (j + 1) % m
            faces.append((a + j, b + j, b + k, a + k))
    return mesh(name, verts, faces, mat, parent, smooth)


def rim(p, at, ro, ri, h, mat, name="Bezel", n=96):
    d = min(h * 0.26, (ro - ri) * 0.27, 0.026)
    t = h / 2
    profile = [
        (ri, -t + d),
        (ri + d, -t),
        (ro - d, -t),
        (ro, -t + d),
        (ro, t - d),
        (ro - d, t),
        (ro - 1.4 * d, t),
        (ri + 1.4 * d, t),
        (ri + d, t),
        (ri, t - d),
    ]
    return lathe(name, at, profile, mat, p, n)


def wire(p, at, r, thick, mat, name="Fillet", n=80):
    return lathe(
        name, at, [(r + thick * cos(i * tau / 10), thick * sin(i * tau / 10)) for i in range(10)], mat, p, n
    )


def dome(p, at, r, mat, name="Cabochon", n=32):
    a, b, c = (r, r, r) if isinstance(r, (float, int)) else r
    profile = [(a * cos(i * pi / 16), c * sin(i * pi / 16)) for i in range(-8, 9)]
    ob = lathe(name, (0, 0, 0), profile, mat, p, n, False)
    ob.location, ob.scale.y = at, b / a
    return ob


def line(p, pts, thick, mat, name="Chased wire", radii=None, cyclic=False):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.bevel_depth, data.bevel_resolution = thick, 3
    data.use_fill_caps = True
    spl = data.splines.new("POLY")
    spl.points.add(len(pts) - 1)
    for i, v in enumerate(pts):
        spl.points[i].co = (*v, 1)
        if radii is not None:
            spl.points[i].radius = radii[i]
    spl.use_cyclic_u = cyclic
    data.materials.append(mat)
    return obj(name, data, p)


def cubic(points, steps=44):
    a, b, c, d = map(Vector, points)
    return [
        a * (1 - t) ** 3 + 3 * b * t * (1 - t) ** 2 + 3 * c * t * t * (1 - t) + d * t**3
        for t in (i / steps for i in range(steps + 1))
    ]


def bars(p, at, count, lo, hi, width, depth, mat, phase=0, name="Radial cuts"):
    x, y, z = at
    verts, faces = [], []
    for i in range(count):
        a = tau * i / count + phase
        c, s, k = cos(a), sin(a), len(verts)
        verts.extend(
            (x + u * c - v * s, y + u * s + v * c, z + w)
            for w in [-depth / 2, depth / 2]
            for u, v in [(lo, -width / 2), (hi, -width / 2), (hi, width / 2), (lo, width / 2)]
        )
        faces.extend(
            tuple(k + j for j in f)
            for f in [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        )
    return mesh(name, verts, faces, mat, p, bevel=min(width, depth) * 0.21)


def key(ob, channel, frame):
    ob.keyframe_insert(data_path=channel, frame=frame)


def spin(ob, turns, phase=0, rock=0):
    for f in range(FRAMES + 1):
        a = tau * f / FRAMES
        ob.rotation_euler.z = phase + (turns * a if not rock else rock * sin(turns * a))
        key(ob, "rotation_euler", f + 1)


def jewel(p, at, r, stone=ruby):
    x, y, z = at
    rim(p, at, r, 0.62 * r, 0.36 * r, gold, "Chaton", 40)
    wire(p, (x, y, z + 0.15 * r), 0.72 * r, 0.08 * r, polish, n=36)
    dome(p, (x, y, z + 0.16 * r), (0.64 * r, 0.64 * r, 0.4 * r), stone, n=24)


def cog(p, at, r, teeth, spokes, mat, turns=0, phase=0, hub=True):
    ob = obj(f"{teeth} tooth wheel", parent=p, at=at)
    h = min(0.084, r * 0.15)
    inner = r * 0.81
    verts, faces = [], []
    steps = [(0, 0), (0.16, 0), (0.26, 0.7), (0.34, 1), (0.66, 1), (0.74, 0.7), (0.84, 0)]
    count = teeth * len(steps)
    for i in range(count):
        u, v = steps[i % len(steps)]
        a = tau * (i // len(steps) + u) / teeth
        r1 = r + (v - 0.5) * r * 3.05 / teeth
        verts.extend(
            (rad * cos(a), rad * sin(a), z)
            for rad, z in [(inner, -h / 2), (r1, -h / 2), (r1, h / 2), (inner, h / 2)]
        )
        k, offset = i * 4, ((i + 1) % count) * 4
        for j in range(4):
            nxt = (j + 1) % 4
            faces.append((k + j, offset + j, offset + nxt, k + nxt))
    mesh("Milled teeth", verts, faces, mat, ob, bevel=min(r / teeth * 0.13, h * 0.16))
    wire(ob, (0, 0, h / 2), r * 0.86, h * 0.078, polish if mat == gold else mat, n=max(60, teeth * 2))
    bars(ob, (0, 0, 0), spokes, 0.14 * r, inner * 1.02, r * 0.087, h * 0.91, mat, name="Spokes")
    rim(ob, (0, 0, 0), 0.205 * r, 0.077 * r, h * 1.45, mat, "Boss", 48)
    if hub:
        jewel(ob, (0, 0, h * 0.71), r * 0.123)
    if turns:
        spin(ob, turns, phase)
    else:
        ob.rotation_euler.z = phase
    return ob


# The wing is a fan of curved ribs. A single surface parameterization drives
# the enamel, the veins, the individual scales and the openwork borders.
FRONT = [
    (4.23, 2.33),
    (4.27, 1.97),
    (4.08, 1.52),
    (3.84, 1.11),
    (3.63, 0.64),
    (3.49, 0.22),
    (3.31, -0.16),
    (3.12, -0.51),
    (2.77, -0.76),
    (2.2, -0.87),
    (1.33, -0.65),
]
BACK = [
    (2.84, -0.3),
    (3.02, -0.73),
    (2.92, -1.15),
    (2.71, -1.55),
    (2.35, -1.87),
    (1.96, -2.08),
    (1.5, -2.19),
    (1.08, -2.11),
    (0.72, -1.93),
    (0.41, -1.60),
    (0.21, -1.10),
]


def surface(front, u, v, lift=0.0):
    ends = FRONT if front else BACK
    i = min(int(v), len(ends) - 2)
    f = v - i
    x, y = (a * (1 - f) + b * f for a, b in zip(ends[i], ends[i + 1]))
    t = v / (len(ends) - 1)
    scallop = sin(pi * f)
    u *= 1 - (0.019 if front else 0.035) * scallop**1.7
    if front:
        x = u * x - (0.26 + 0.84 * (1 - t) ** 4) * u * (1 - u)
        y = u * y + (0.29 + 2.92 * (1 - t) ** 4) * u * (1 - u) + (0.19 - 0.38 * t) * (1 - u)
    else:
        x = u * x + (0.36 - 0.91 * t) * u * (1 - u)
        y = u * y + (0.45 - 0.8 * t) * u * (1 - u) + (0.14 - 0.29 * t) * (1 - u)
    z = 0.27 * sin(pi * u * 0.92) + (0.082 * cos(2 * pi * t) + 0.049 * sin(3 * pi * t)) * u
    z += 0.027 * scallop * sin(u * pi * 0.89) + 0.095 * (1 - t) * u**4 + lift
    return Vector((x, y, z))


def enamel(p, front, lo, hi, mat, name, inset=0, lift=0):
    verts, faces = [], []
    m, n = 10, 32
    for k in range(10):
        for i in range(n + 1):
            for j in range(m + 1):
                f = j / m
                v = k + f
                a = lo + inset * (sin(pi * f) ** 0.8)
                b = hi - 0.019 * sin(pi * f) ** 2
                u = a + (b - a) * i / n
                verts.append(surface(front, u, v, lift))
                if i and j:
                    corner = len(verts) - 1
                    faces.append((corner - m - 2, corner - m - 1, corner, corner - 1))
    ob = mesh(name, verts, faces, mat, p, smooth=True)
    solid = ob.modifiers.new("Enamel thickness", "SOLIDIFY")
    solid.thickness = 0.021
    return ob


def color(u, v, f, front):
    # Linear-light pigment. Bands follow the fan and darken at the ribs.
    t = u + 0.044 * sin(1.4 * v + 1.7 * u) + 0.04 * cos(v * 0.58) + (0 if front else 0.055)
    stops = [
        (0, (0.002, 0.014, 0.030)),
        (0.23, (0.002, 0.15, 0.20)),
        (0.42, (0.001, 0.59, 0.69)),
        (0.57, (0.001, 0.215, 0.91)),
        (0.72, (0.028, 0.037, 0.46)),
        (0.86, (0.022, 0.009, 0.090)),
        (1, (0.002, 0.006, 0.014)),
    ]
    t = max(0.0, min(t, 1.0))
    for (a, c1), (b, c2) in pairwise(stops):
        if t <= b:
            w = (t - a) / (b - a)
            gain = (0.14 + 0.86 * sin(pi * f) ** 0.61) * rng.uniform(0.64, 1.3)
            return tuple((i * (1 - w) + j * w) * gain for i, j in zip(c1, c2)) + (1,)


def scales(p, front):
    verts, faces, colors = [], [], []
    rows = 76 if front else 54
    for k in range(10):
        for i in range(rows):
            u = 0.094 + 0.667 * i / rows
            s = (surface(front, u, k + 1) - surface(front, u, k)).length
            count = max(2, round(s / 0.033))
            for j in range(count):
                f = (j + 0.5) / count
                v = k + f
                vj = v + rng.uniform(-0.07, 0.07) / count
                uj = u + (0.65 * sin(pi * f) + rng.uniform(-0.2, 0.2)) / rows
                col = color(u, v, f, front)
                shimmer = rng.uniform(0.002, 0.009)
                a = len(verts)
                for du, dv, h in [
                    (0, -0.51, 0),
                    (0, 0.51, 0),
                    (0.82, 0.55, 0.7),
                    (1.08, 0.35, 1),
                    (1.15, 0, 1.1),
                    (1.08, -0.35, 1),
                    (0.82, -0.55, 0.7),
                ]:
                    verts.append(
                        surface(
                            front, uj + du / rows, max(0, min(10, vj + dv / count)), 0.005 + h * shimmer
                        )
                    )
                    colors.append(col)
                faces.append(tuple(range(a, a + 7)))
    data = mesh(f"{len(faces):,} overlapping scales", verts, faces, scale_mat, p).data
    attr = data.color_attributes.new(name="Prism", type="FLOAT_COLOR", domain="POINT")
    attr.data.foreach_set("color", [x for col in colors for x in col])
    print(p.name, len(faces), "scales")


def wing(front):
    pivot = (0.23, 0.25, 1.17) if front else (0.235, -0.085, 0.975)
    p = obj("Forewing / R" if front else "Hindwing / R", at=pivot)
    enamel(p, front, 0.025, 0.803, ink, "Midnight ground")
    enamel(p, front, 0.884, 1.0, ink, "Scalloped edge", 0.023)
    scales(p, front)

    def point(u, v, lift=0.021):
        return surface(front, u, v, lift)

    for i in range(11):
        # Taper the ribs and split selected ones into two branches.
        main = i in (0, 10)
        base = 0.0001 if main else 0.042
        if i in (2, 4, 6, 8):
            base = 0.39 + 0.085 * sin(i)
        uv = [(base + (1 - base) * j / 60, i) for j in range(61)]
        if base > 0.2:
            uv = [(u, v - (1 - min(1, (u - base) / 0.29)) ** 2) for u, v in uv]
        line(
            p,
            [point(u, v) for u, v in uv],
            0.041 if main else 0.024,
            gold if main or i % 2 else bronze,
            "Longitudinal vein",
            [1.28 - 0.9 * u for u, v in uv],
        )
        if not main:
            line(p, [point(u, v, 0.031) for u, v in uv], 0.007, polish, "Vein highlight")
        if main:
            line(
                p,
                [point(j / 70, 0.088 if not i else 9.90, 0.029) for j in range(1, 71)],
                0.011,
                polish,
                "Raised welt",
            )
        dome(p, point(0.988, i, 0.025), 0.026, polish, n=16)
    for u, w, mat in [
        (0.761, 0.010, gold),
        (0.797, 0.020, gold),
        (0.902, 0.009, polish),
        (0.988, 0.019, gold),
    ]:
        path = [
            point(u - 0.018 * sin(pi * j / 18) ** 2 if u in (0.761, 0.797) else u, j / 18)
            for j in range(181)
        ]
        line(p, path, w, mat, "Scalloped piping")
    for i in range(10):
        for sense in (1, -1):
            path = [
                point(0.797 + 0.108 * j / 24, i + 0.5 + sense * 0.485 * (1 - j / 24) ** 1.9)
                for j in range(25)
            ]
            line(p, path, 0.010, gold, "Pierced arch")
        center = point(0.939, i + 0.5, 0.028)
        size = (0.07 if front else 0.058) * (0.68 + 0.34 * sin(tau * (i + 1) / 11) ** 2)
        dome(p, center, (size, size * 0.89, size * 0.56), polish, n=20)
        dome(
            p,
            center + Vector((0, 0, 0.014)),
            (size * 0.8, size * 0.71, size * 0.49),
            bead if i < 4 else opal,
            n=18,
        )
        for f in (0.20, 0.80):
            dome(p, point(0.948, i + f, 0.023), 0.017, bead, n=12)
        if i % 2:
            line(
                p,
                [point(0.17 + j * 0.55 / 35, i + 0.48 * sin(pi * j / 35) ** 1.6, 0.024) for j in range(36)],
                0.0075,
                gold,
                "Leaf vein",
            )
    if not front:
        # The pendants follow the rear pair, with a small lag behind the front.
        idx = 5
        t = point(0.96, idx, 0.02)
        a = cubic(
            [
                t,
                t + Vector((-0.04, -0.35, 0.01)),
                t + Vector((0.09, -0.57, 0.045)),
                t + Vector((0.30, -0.67, 0.09)),
            ]
        )
        b = cubic(
            [
                point(0.99, idx - 0.55),
                t + Vector((0.055, -0.40, 0.0)),
                t + Vector((0.36, -0.44, 0.11)),
                a[-1],
            ]
        )
        line(p, a, 0.024, gold, "Swallowtail")
        line(p, b, 0.019, polish, "Swallowtail")
        pos = a[32].lerp(b[32], 0.5)
        drop = dome(p, pos, (0.069, 0.166, 0.052), opal)
        drop.rotation_euler.z = 0.61
        dome(p, a[-1], 0.032, polish, n=16)
    return p


def pair(ob, front):
    left = obj(ob.name.replace("/ R", "/ L"), at=(-ob.location.x, ob.location.y, ob.location.z))
    left.scale.x = -1
    for child in list(ob.children):
        twin = child.copy()
        group.objects.link(twin)
        twin.parent = left
    for sign, pivot in ((1, ob), (-1, left)):
        for f in range(FRAMES + 1):
            a = tau * f / FRAMES - (0 if front else 0.16)
            lift = (1 - cos(a)) * 0.5
            angle = (8 if front else 5) + (39 if front else 37) * lift**1.65
            angle += 2.1 * sin(3 * a) + 1.0 * sign * sin(a)
            pivot.rotation_euler.y = -sign * radians(angle)
            pivot.rotation_euler.z = sign * radians(2.6 * lift)
            key(pivot, "rotation_euler", f + 1)


def rod(p, start, end, thickness, mat, name="Link"):
    a, b = Vector(start), Vector(end)
    segment = dome(p, (a + b) * 0.5, (thickness, thickness, (b - a).length / 2 + 0.007), mat, name, 20)
    segment.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()


def barrel(p, pos, r, h, mat):
    x, y, z = pos
    part = rim(p, (0, 0, 0), r, r * 0.4, h, mat, "Hinge", 36)
    part.location = (x, y, z)
    part.rotation_euler.x = pi / 2


def automaton():
    p = obj("Carapace")
    dome(p, (0, 0.10, 1.06), (0.341, 0.642, 0.268), ink, "Thorax")
    dome(p, (0, -0.5, 1.03), (0.229, 0.425, 0.18), gun, "Waist")
    dome(p, (0, 0.87, 1.123), (0.223, 0.234, 0.211), gold, "Head")
    barrel(p, (0, 0.673, 1.12), 0.179, 0.091, steel)
    for side in (-1, 1):
        x = side
        dome(p, (x * 0.155, 0.936, 1.184), (0.102, 0.143, 0.119), ink, "Compound eye")
        dome(p, (x * 0.167, 0.958, 1.242), (0.074, 0.103, 0.07), opal, "Eye / lens")
        # Tension wires, pins and two coaxial wing hinges.
        for i in range(9):
            barrel(
                p,
                (x * 0.32, 0.492 - 0.088 * i, 1.19 - 0.021 * i),
                0.083 if i in (0, 4, 8) else 0.063,
                0.077,
                gold if i % 2 == 0 else gun,
            )
        line(
            p,
            cubic(
                [
                    (x * 0.105, 0.758, 1.205),
                    (x * 0.535, 0.55, 1.25),
                    (x * 0.467, -0.13, 1.21),
                    (x * 0.2, -0.66, 1.04),
                ]
            ),
            0.037,
            gold,
        )
        arc = cubic(
            [
                (x * 0.078, 1.03, 1.218),
                (x * 0.264, 1.63, 1.51),
                (x * 0.746, 1.95, 1.45),
                (x * 1.04, 2.05, 1.58),
            ],
            58,
        )
        line(p, arc, 0.026, gold, "Feeler", [1.3 - 0.77 * i / 58 for i in range(59)])
        for i in [4, 8, 11, 45, 48, 51]:
            dome(p, arc[i], 0.03 if i < 20 else 0.023, polish, n=16)
        for i in (1, -1):
            line(
                p,
                cubic(
                    [
                        arc[-1],
                        (x * 1.15, 2.12 + 0.18 * i, 1.59),
                        (x * 1.36, 2.185 + 0.05 * i, 1.62),
                        (x * 1.43, 2.22, 1.61),
                    ]
                ),
                0.014,
                polish,
                "Antenna club",
            )
        rod(p, arc[-1], (x * 1.405, 2.214, 1.62), 0.060, opal)
        dome(p, (x * 1.43, 2.22, 1.61), 0.032, bead, n=16)
        # The three folded legs touch the deck below the automaton.
        joints = [
            ((0.109, 0.59, 1.04), (0.39, 1.16, 0.94), (0.46, 1.56, 0.29), (0.71, 1.74, 0.24)),
            ((0.19, 0.05, 1.03), (0.81, 0.39, 0.69), (1.31, 0.15, 0.28), (1.51, 0.10, 0.24)),
            ((0.135, -0.25, 0.975), (0.47, -0.92, 0.73), (0.51, -1.37, 0.30), (0.65, -1.57, 0.24)),
        ]
        for leg in joints:
            pts = [(x * a, b, c) for a, b, c in leg]
            for i in range(3):
                rod(p, pts[i], pts[i + 1], [0.048, 0.031, 0.021][i], gold if i != 1 else steel)
                dome(p, pts[i + 1], [0.056, 0.037, 0.028][i], bronze, n=16)
    for i in range(7):
        r = 0.212 - 0.019 * i
        y, z = -0.67 - 0.164 * i, 1.04 - 0.046 * i
        dome(p, (0, y, z), (r, 0.193 - 0.01 * i, r * 0.91), ink, "Articulated abdomen")
        barrel(p, (0, y - 0.028, z), r * 1.022, 0.034, gold)
        barrel(p, (0, y - 0.066, z - 0.01), r * 0.975, 0.011, polish)
        jewel(p, (0, y + 0.025, z + r * 0.892), 0.059 - 0.004 * i, opal)
    dome(p, (0, -1.774, 0.735), (0.055, 0.13, 0.058), gold)
    jewel(p, (0, 0.91, 1.325), 0.078, opal)
    # A small escapement occupies the open thorax.
    cx, cy = 0, 0.236
    rim(p, (cx, cy, 1.272), 0.42, 0.34, 0.113, bronze, "Balance seat")
    wire(p, (cx, cy, 1.332), 0.394, 0.025, polish)
    rim(p, (cx, cy, 1.325), 0.36, 0.002, 0.066, ink, "Balance well")
    wire(p, (cx, cy, 1.368), 0.361, 0.009, gold)
    bars(p, (cx, cy, 1.356), 56, 0.372, 0.395, 0.01, 0.013, gold)
    balance = obj("Balance", parent=p, at=(cx, cy, 1.434))
    spin(balance, 9, rock=1.78)
    rim(balance, (0, 0, 0), 0.318, 0.279, 0.047, gold, "Balance wheel")
    bars(balance, (0, 0, 0), 3, 0.03, 0.294, 0.041, 0.032, gold)
    for i in range(12):
        a = tau * i / 12
        dome(balance, (0.301 * cos(a), 0.301 * sin(a), 0.022), 0.019, steel, n=16)
    hairspring = [
        (r * cos(t), r * sin(t), -0.047)
        for t, r in [(tau * 6 * i / 280, 0.038 + 0.225 * i / 280) for i in range(281)]
    ]
    line(balance, hairspring, 0.0083, steel, "Hairspring")
    jewel(p, (cx, cy, 1.484), 0.095)
    cog(p, (0.015, -0.334, 1.276), 0.219, 30, 5, gold, -1)
    cog(p, (-0.085, -0.604, 1.244), 0.094, 13, 4, steel, 2)
    fork = obj("Lever", parent=p, at=(0.025, -0.177, 1.413))
    spin(fork, 9, phase=pi / 2, rock=0.31)
    for y in (-0.054, 0.054):
        rod(fork, (-0.115, y, 0), (0.084, -y * 0.45, 0), 0.019, polish)
        dome(fork, (-0.104, y, 0), 0.024, ruby, n=16)
    jewel(fork, (0, 0, 0.015), 0.036)


def movement():
    deck = obj("Main plate")
    rim(deck, (0, 0, -0.46), 20, 0.01, 0.25, iron, "Ground", 220)
    rim(deck, (0, 0, -0.08), 4.29, 0.015, 0.28, iron, "Dial", 256)
    rim(deck, (0, 0, 0.09), 2.75, 0.012, 0.22, iron, "Escutcheon", 256)
    for r, wd, mat in [
        (2.63, 0.009, bronze),
        (2.73, 0.018, gold),
        (2.87, 0.033, gun),
        (3.87, 0.015, bronze),
        (4.08, 0.034, gold),
        (4.23, 0.056, gun),
    ]:
        wire(deck, (0, 0, 0.194 if r < 2.8 else 0.07), r, wd, mat, n=320)
    bars(deck, (0, 0, 0.068), 240, 3.97, 4.03, 0.014, 0.019, bronze)
    bars(deck, (0, 0, 0.08), 60, 3.91, 4.05, 0.029, 0.022, gold)
    bars(deck, (0, 0, 0.09), 12, 3.82, 4.055, 0.07, 0.05, polish)
    rim(deck, (0, 0, 0.061), 3.776, 2.952, 0.04, gun, "Milled chapter ring", 256)
    for j in range(4):
        path = []
        for i in range(1120):
            a = i * tau / 1120
            r = 3.377 + (0.36 - 0.014 * j) * sin(20 * a + j * pi / 2)
            path.append((r * cos(a), r * sin(a), 0.082))
        line(deck, path, 0.0053, bronze if j == 1 else gun, "Rose engine turning", cyclic=True)
    for i in range(12):
        a = tau * i / 12
        x, y = 3.34 * cos(a), 3.34 * sin(a)
        wire(deck, (x, y, 0.11), 0.14, 0.012, bronze, n=36)
        rim(deck, (x, y, 0.12), 0.118, 0.001, 0.10, gun, "Screw", 40)
        bars(deck, (x, y, 0.171), 2, 0, 0.093, 0.022, 0.008, iron, i * 1.25, "Slot")
    for i in range(2):
        side = 1 if not i else -1
        bridge = obj("Barrel carrier", parent=deck, at=(side * 5.32, side * 0.19, 0.03))
        bridge.rotation_euler.z = i * pi
        rim(bridge, (0, 0, -0.20), 1.07, 0.04, 0.06, gun, "Barrel", 120)
        cog(bridge, (0, 0, 0), 0.966, 84, 7, bronze, 1 / 7)
        cog(bridge, (0, 1.449, 0), 0.483, 42, 7, gold, -2 / 7)
        cog(bridge, (-0.3, -1.665, 0), 0.726, 63, 6, gun, phase=0.04)
        cog(bridge, (-0.3, -1.665, 0.15), 0.435, 44, 4, bronze, -0.25)
        cog(bridge, (-1.12, -2.573, -0.11), 0.566, 58, 6, gold, 1 / 2)
        cog(bridge, (-0.72, 2.24, -0.105), 0.583, 60, 6, bronze, 1 / 3)
        for x, y, r in [
            (0, 1.449, 0.483),
            (-0.3, -1.665, 0.726),
            (-1.12, -2.573, 0.566),
            (-0.72, 2.24, 0.583),
        ]:
            rim(bridge, (x, y, -0.234), r * 1.19, 0.02, 0.118, gun, "Main plate well")
            wire(bridge, (x, y, -0.169), 1.063 * r, 0.012, gold)
            rim(bridge, (x, y, -0.11), r * 0.15, r * 0.03, 0.295, steel, "Pivot bearing", 36)
        rim(bridge, (0, 0, -0.015), 0.106, 0.025, 0.39, steel, "Drum arbor")
        for k in (-1, 1):
            arm = cubic(
                [(0, 0, 0.15), (0.53, k * 0.26, 0.15), (0.751, k * 0.854, 0.128), (0.62, k * 1.445, 0.123)]
            )
            line(bridge, arm, 0.117, gun, "Bridge")
            line(bridge, [v + Vector((0, 0, 0.106)) for v in arm], 0.015, bronze, "Bridge inlay")
            rim(bridge, (0.62, k * 1.445, -0.07), 0.161, 0.06, 0.548, gun, "Bridge foot", 32)
            jewel(bridge, (0.62, k * 1.445, 0.217), 0.126, steel)
        wire(bridge, (0, 0, 0.04), 0.613, 0.016, gold)
        wire(bridge, (0, 0, 0.05), 0.708, 0.029, gun)
        rim(bridge, (0, 0, 0.16), 0.316, 0.156, 0.136, gun, "Barrel bearing")
        jewel(bridge, (0, 0, 0.253), 0.151, ruby)
        for off in (-1, 1):
            x, y = 0.31, off * 2.91
            wire(bridge, (x, y, 0.1), 0.86, 0.036, gold, n=110)
            rim(bridge, (x, y, 0.081), 0.94, 0.852, 0.094, gun, "Bearing")
            cog(bridge, (x, y, 0.04), 0.754, 72, 6, gun, off / 3)
    wire(deck, (0, 0, -0.14), 6.51, 0.056, gold, n=360)
    rim(deck, (0, 0, -0.19), 7.51, 6.56, 0.26, iron, "Case", 320)
    bars(deck, (0, 0, -0.052), 440, 6.59, 6.85, 0.032, 0.024, gun)

    # Darker finishes on the movement keep the wing silhouette legible.
    finishes = {}
    for ob in group.objects:
        if ob.type not in ("MESH", "CURVE"):
            continue
        src = ob.data.materials[0]
        if src not in finishes:
            mat = src.copy()
            mat.name = "Patina / " + src.name
            bsdf = mat.node_tree.nodes.get("Principled BSDF")
            col = bsdf.inputs["Base Color"].default_value
            gain = 0.39 if src in (gun, iron) else 0.21
            bsdf.inputs["Base Color"].default_value = (*(v * gain for v in col[:3]), 1)
            bsdf.inputs["Coat Weight"].default_value = 0
            bsdf.inputs["Metallic"].default_value = 0.985
            bsdf.inputs["Roughness"].default_value += 0.047
            finishes[src] = mat
        ob.data.materials[0] = finishes[src]


def light(name, at, target, power, size, length, color):
    data = bpy.data.lights.new(name, "AREA")
    data.shape = "RECTANGLE"
    data.energy, data.color = power, color
    data.size, data.size_y = size, length
    ob = obj(name, data, at=at)
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat("-Z", "Y").to_euler()
    return ob


def studio():
    scene.world = bpy.data.worlds.new("Night")
    scene.world.color = (0.056, 0.075, 0.109)
    aim = (0, 0, 1.2)
    light("Silk / key", (-4, -3.5, 7.5), aim, 485, 4.6, 2.3, (0.80, 0.935, 1))
    light("Ribbon / gold", (5, 2.1, 5), aim, 388, 1.05, 6, (1, 0.69, 0.40))
    light("Cyan rim", (-4.1, 5, 3), aim, 540, 5.5, 0.65, (0.28, 0.69, 1))
    light("Belly fill", (3.5, -5.1, 2.5), aim, 183, 4.5, 1.5, (0.42, 0.61, 1))
    strip = light("Moving glint", (0, 6, 8), aim, 395, 4.2, 0.53, (1, 0.91, 0.75))
    data = bpy.data.cameras.new("Macro")
    cam = obj("Macro", data)
    scene.camera = cam
    data.lens = 78
    data.dof.use_dof = True
    data.dof.aperture_fstop = 0.139
    data.dof.aperture_blades = 9
    for f in range(FRAMES + 1):
        a = tau * f / FRAMES
        strip.location.x = 6 * sin(a + 0.61)
        strip.rotation_euler = (Vector(aim) - strip.location).to_track_quat("-Z", "Y").to_euler()
        key(strip, "location", f + 1)
        key(strip, "rotation_euler", f + 1)
        lift = (1 - cos(a)) * 0.5
        target = Vector((0, 0.018 + 0.59 * lift, 1.32 + 0.95 * lift))
        view = Vector((0.32 * sin(a - 0.05), -0.52 - 0.24 * lift, 1)).normalized()
        right = Vector((0, 1, 0)).cross(view).normalized()
        up = view.cross(right)
        orientation = Matrix((right, up, view)).transposed()
        cam.rotation_euler = (
            orientation @ Matrix.Rotation(radians(7.15 * sin(a - 0.14)), 3, "Z")
        ).to_euler()
        cam.location = target + view * (24.25 + 2.8 * lift + 0.85 * sin(a) ** 2)
        data.dof.focus_distance = (cam.location - Vector((0, 0, 1.33 + 0.28 * lift))).length
        data.dof.keyframe_insert(data_path="focus_distance", frame=f + 1)
        for channel in ("location", "rotation_euler"):
            key(cam, channel, f + 1)


def camera_layout():
    # Keep the editable scene lightweight on opening, even on machines without a GPU.
    scene.timeline_markers.new("Spread", frame=1)
    scene.timeline_markers.new("Lift", frame=61)
    scene.render.filepath = "//renders/morpho_"
    # Keep the Shading workspace portable when sharing the file.
    for screen in bpy.data.screens:
        for area in screen.areas:
            for space in area.spaces:
                if space.type == "FILE_BROWSER" and space.params:
                    space.params.directory = b"//"
    for area in bpy.data.screens["Layout"].areas:
        if area.type == "VIEW_3D":
            view = area.spaces.active
            view.region_3d.view_perspective = "CAMERA"
            view.region_3d.view_camera_zoom = 12
            view.region_3d.view_location = (0.0, 0.0, 1.0)
            view.region_3d.view_distance = 10
            view.overlay.show_overlays = False
            view.shading.type = "SOLID"
            view.shading.color_type = "MATERIAL"
            view.shading.show_cavity = True
            view.shading.cavity_type = "WORLD"


def detail_camera():
    # A second photographic setup for the balance, using the same lights and model.
    camera = scene.camera
    camera.animation_data_clear()
    camera.data.animation_data_clear()
    target = Vector((0.0, 0.17, 1.37))
    camera.location = (2.05, -3.05, 4.96)
    delta = target - camera.location
    camera.rotation_euler = delta.to_track_quat("-Z", "Y").to_euler()
    camera.data.dof.focus_distance = delta.length
    camera.data.dof.aperture_fstop = 1.15


group = collection("01 | Cloisonne / forewings")
pair(wing(True), True)
group = collection("02 | Cloisonne / hindwings")
pair(wing(False), False)
group = collection("03 | Movement")
movement()
group = collection("04 | Automaton")
automaton()
group = collection("05 | Studio")
studio()
scene.frame_set(args.frame)
camera_layout()
if args.detail:
    detail_camera()
if args.clay:
    scene.view_layers[0].material_override = material("Maquette", (0.34, 0.38, 0.40), 0.10, 0.42)
if args.blend:
    bpy.ops.wm.save_as_mainfile(filepath=str(args.blend.resolve()), compress=True)
if args.preview:
    scene.render.filepath = str(args.preview.resolve())
    bpy.ops.render.render(write_still=True)
