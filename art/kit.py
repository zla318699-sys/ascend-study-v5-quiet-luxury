"""Shared materials, shapes and render settings for the product's own artwork.

Blender is an offline authoring tool here (GPL, free, never shipped). Every shape below is procedural, so the
images carry no third-party asset, photo or texture. Colours come from web/src/ds/tokens.json.
"""

import json
import math
import random
from pathlib import Path

import bpy  # loads the modules below, so it comes first

# isort: split
import bmesh
from mathutils import Euler, Matrix, Vector

ROOT = Path(__file__).resolve().parents[1]
THEMES = json.loads((ROOT / "web/src/ds/tokens.json").read_text())


def linear(value: str) -> tuple[float, float, float, float]:
    channel = [int(value[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return (*[c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channel], 1.0)


def mix(a: str, b: str, part: float) -> str:
    pairs = zip((int(a[i : i + 2], 16) for i in (1, 3, 5)), (int(b[i : i + 2], 16) for i in (1, 3, 5)), strict=True)
    return "#" + "".join(f"{round(x * (1 - part) + y * part):02X}" for x, y in pairs)


# ---------------------------------------------------------------- scene
def reset(width: int, height: int, samples: int, *, transparent: bool = False) -> bpy.types.Scene:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    render = scene.render
    render.engine, render.film_transparent = "CYCLES", transparent
    render.resolution_x, render.resolution_y = width, height
    render.image_settings.file_format = "PNG"
    render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    cycles = scene.cycles
    cycles.device, cycles.samples, cycles.use_denoising = "CPU", samples, True
    cycles.max_bounces, cycles.transmission_bounces, cycles.transparent_max_bounces = 6, 6, 6
    cycles.adaptive_min_samples = 12
    cycles.sample_clamp_indirect, cycles.caustics_reflective, cycles.caustics_refractive = 4, False, False
    cycles.adaptive_threshold = 0.05
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    return scene


def sky(colour: str, strength: float) -> None:
    world = bpy.data.worlds.new("sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs[0].default_value, background.inputs[1].default_value = linear(colour), strength


def lamp(kind: str, where, energy: float, colour: str, *, aim=None, **options) -> bpy.types.Object:
    data = bpy.data.lights.new(kind, kind)
    data.energy, data.color = energy, linear(colour)[:3]
    for name, value in options.items():
        setattr(data, name, value)
    item = add(kind, data)
    item.location = where
    if aim is not None:
        item.rotation_euler = (Vector(aim) - Vector(where)).to_track_quat("-Z", "Y").to_euler()
    return item


def camera(where, aim, *, ortho: float | None = None, lens: float = 50) -> bpy.types.Object:
    data = bpy.data.cameras.new("camera")
    if ortho:
        data.type, data.ortho_scale = "ORTHO", ortho
    else:
        data.lens = lens
    item = add("camera", data)
    item.location = where
    item.rotation_euler = (Vector(aim) - Vector(where)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = item
    return item


def shoot(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def add(name: str, data) -> bpy.types.Object:
    item = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(item)
    return item


# ---------------------------------------------------------------- materials
class Paint:
    """Materials for one appearance, created once and reused."""

    def __init__(self, theme: str, mode: str) -> None:
        entry = THEMES[theme]
        self.theme, self.mode, self.night = theme, mode, mode == "dark"
        self.source, self.glow = entry["source"], entry["glow"]
        self.tokens = entry[mode]["tokens"]
        self.base = entry["materials"]
        self.made: dict[str, bpy.types.Material] = {}

    def _new(self, name: str, colour: str, **values) -> tuple[bpy.types.Material, bpy.types.Node]:
        material = bpy.data.materials.new(name)
        material.use_nodes = True
        shader = material.node_tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = linear(colour)
        for key, value in values.items():
            shader.inputs[key.replace("_", " ")].default_value = value
        self.made[name] = material
        return material, shader

    def _noise(self, material, shader, scale: float, low: str, high: str, bump: float, stretch=(1, 1, 1), detail=6.0):
        tree = material.node_tree
        place = tree.nodes.new("ShaderNodeTexCoord")
        mapping = tree.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = stretch
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = scale, detail
        ramp = tree.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.3, 0.72
        ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = linear(low), linear(high)
        tree.links.new(place.outputs["Object"], mapping.inputs["Vector"])
        tree.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
        tree.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        tree.links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
        if bump:
            node = tree.nodes.new("ShaderNodeBump")
            node.inputs["Strength"].default_value, node.inputs["Distance"].default_value = bump, 0.01
            tree.links.new(noise.outputs["Fac"], node.inputs["Height"])
            tree.links.new(node.outputs["Normal"], shader.inputs["Normal"])

    def __getitem__(self, name: str) -> bpy.types.Material:
        if name in self.made:
            return self.made[name]
        base = self.base
        match name:
            case "stone":
                material, shader = self._new(name, base["stone"], Roughness=0.62)
                self._noise(material, shader, 3.2, mix(base["stone"], base["wood"], 0.12), base["stone"], 0.18)
            case "plaster":
                tone = mix(base["stone"], self.source[2 if self.theme == "golden" else 0], 0.06)
                material, shader = self._new(name, tone, Roughness=0.86)
                self._noise(material, shader, 1.4, mix(tone, base["wood"], 0.1), tone, 0.3)
            case "deep":
                material, shader = self._new(name, base["paint"], Roughness=0.7)
                self._noise(material, shader, 2.1, mix(base["paint"], "#000000", 0.18), base["paint"], 0.12)
            case "wood":
                material, shader = self._new(name, base["wood"], Roughness=0.42, Coat_Weight=0.25, Coat_Roughness=0.3)
                dark, pale = mix(base["wood"], "#000000", 0.28), mix(base["wood"], base["stone"], 0.18)
                self._noise(material, shader, 2.6, dark, pale, 0.1, stretch=(1.2, 1.2, 14), detail=9)
            case "plank":
                material, shader = self._new(name, base["wood"], Roughness=0.4, Coat_Weight=0.3, Coat_Roughness=0.25)
                dark, pale = mix(base["wood"], "#000000", 0.22), mix(base["wood"], base["stone"], 0.2)
                self._noise(material, shader, 2.2, dark, pale, 0.08, stretch=(0.9, 14, 1.2), detail=9)
            case "metal":
                material, _ = self._new(name, mix(base["metal"], base["stone"], 0.22), Metallic=1.0, Roughness=0.24)
            case "satin":
                tone = mix(mix(base["metal"], base["stone"], 0.2), base["wood"], 0.18)
                material, _ = self._new(name, tone, Metallic=1.0, Roughness=0.4)
            case "ceramic":
                tone = mix(base["stone"], "#FFFFFF", 0.35)
                material, _ = self._new(name, tone, Roughness=0.22, Coat_Weight=0.5, Coat_Roughness=0.12)
            case "glaze":
                material, _ = self._new(name, base["paint"], Roughness=0.2, Coat_Weight=0.6, Coat_Roughness=0.1)
            case "linen":
                material, shader = self._new(name, base["linen"], Roughness=0.92, Sheen_Weight=0.4)
                self._noise(material, shader, 60, mix(base["linen"], "#000000", 0.1), base["linen"], 0.25)
            case "paper":
                material, _ = self._new(name, "#F6F0E2", Roughness=0.8)
            case "dark":
                material, _ = self._new(name, mix(base["wood"], "#101010", 0.7), Roughness=0.35)
            case "glass":
                material, _ = self._new(
                    name, mix(base["glass"], "#FFFFFF", 0.35), Transmission_Weight=1.0, Roughness=0.05, IOR=1.42
                )
            case "water":
                # A still pool: it only mirrors, so the sun's pattern lies on the stone and never on the water.
                tone = mix(mix(base["paint"], base["glass"], 0.5), base["stone"], 0.3)
                material, shader = self._new(name, tone, Metallic=1.0, Roughness=0.05)
                self._noise(material, shader, 5, tone, mix(tone, "#000000", 0.12), 0.012, stretch=(0.35, 1.2, 1))
            case "leaf":
                material, _ = self._new(name, base["leaf"], Roughness=0.5, Subsurface_Weight=0.12)
            case "bloom":
                material, _ = self._new(name, self.source[2], Roughness=0.6, Subsurface_Weight=0.2)
            case "clay":
                material, _ = self._new(name, mix(base["wood"], self.source[1], 0.5), Roughness=0.75)
            case _:
                raise KeyError(name)
        return material

    def light(self, name: str, strength: float, colour: str | None = None) -> bpy.types.Material:
        key = f"light-{name}-{strength:.2f}"
        if key not in self.made:
            material, shader = self._new(key, colour or self.glow, Roughness=0.4)
            shader.inputs["Emission Color"].default_value = linear(colour or self.glow)
            shader.inputs["Emission Strength"].default_value = strength
        return self.made[key]


# ---------------------------------------------------------------- shapes
def _finish(item, material, parent=None, bevel: float = 0.0, smooth: bool = True, segments: int = 3):
    if material is not None:
        item.data.materials.append(material)
    if bevel:
        modifier = item.modifiers.new("edge", "BEVEL")
        modifier.width, modifier.segments, modifier.limit_method = bevel, segments, "ANGLE"
    if smooth and hasattr(item.data, "polygons"):
        for face in item.data.polygons:
            face.use_smooth = True
        if bevel:
            item.modifiers.new("shade", "WEIGHTED_NORMAL")
    if parent is not None:
        item.parent = parent
    return item


def box(size, where, material, *, bevel=0.015, turn=(0, 0, 0), parent=None):
    mesh = bpy.data.meshes.new("box")
    shape = bmesh.new()
    bmesh.ops.create_cube(shape, size=1, matrix=Matrix.Diagonal((*size, 1)))
    shape.to_mesh(mesh)
    item = add("box", mesh)
    item.location, item.rotation_euler = where, Euler(turn)
    return _finish(item, material, parent, bevel, smooth=bevel > 0)


def cylinder(radius, height, where, material, *, top=None, sides=64, bevel=0.0, turn=(0, 0, 0), parent=None):
    mesh = bpy.data.meshes.new("cylinder")
    shape = bmesh.new()
    bmesh.ops.create_cone(
        shape, cap_ends=True, segments=sides, radius1=radius, radius2=radius if top is None else top, depth=height
    )
    shape.to_mesh(mesh)
    item = add("cylinder", mesh)
    item.location, item.rotation_euler = where, Euler(turn)
    return _finish(item, material, parent, bevel, smooth=sides > 12)


def ball(radius, where, material, *, parent=None, scale=(1, 1, 1), rings=24):
    mesh = bpy.data.meshes.new("ball")
    shape = bmesh.new()
    bmesh.ops.create_uvsphere(shape, u_segments=rings * 2, v_segments=rings, radius=radius)
    shape.to_mesh(mesh)
    item = add("ball", mesh)
    item.location, item.scale = where, scale
    return _finish(item, material, parent)


def ring(radius, thick, where, material, *, turn=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=radius, minor_radius=thick, major_segments=96, minor_segments=16, location=where, rotation=turn
    )
    return _finish(bpy.context.object, material, parent)


def tube(points, radius, material, *, parent=None, closed=False):
    """A smooth cord through the points."""
    data = bpy.data.curves.new("tube", "CURVE")
    data.dimensions, data.bevel_depth, data.bevel_resolution, data.resolution_u = "3D", radius, 5, 16
    spline = data.splines.new("NURBS")
    spline.points.add(len(points) - 1)
    for target, point in zip(spline.points, points, strict=True):
        target.co = (*point, 1)
    spline.use_endpoint_u, spline.order_u, spline.use_cyclic_u = not closed, min(4, len(points)), closed
    return _finish(add("tube", data), material, parent, smooth=False)


def plate(outline, depth, where, material, *, holes=(), bevel=0.0, turn=(math.pi / 2, 0, 0), parent=None):
    """A flat outline with optional holes, given depth. By default it stands up and faces the viewer."""
    data = bpy.data.curves.new("plate", "CURVE")
    data.dimensions, data.fill_mode, data.extrude, data.bevel_depth = "2D", "BOTH", depth / 2, bevel
    data.bevel_resolution = 3
    for points in (outline, *holes):
        spline = data.splines.new("POLY")
        spline.points.add(len(points) - 1)
        for target, (x, y) in zip(spline.points, points, strict=True):
            target.co = (x, y, 0, 1)
        spline.use_cyclic_u = True
    item = add("plate", data)
    item.location, item.rotation_euler = where, Euler(turn)
    return _finish(item, material, parent, smooth=False)


def rounded(width, height, radius, steps=8):
    """Outline of a rounded rectangle centred on the origin."""
    x, y = width / 2 - radius, height / 2 - radius
    corners = [(x, y, 0), (-x, y, 90), (-x, -y, 180), (x, -y, 270)]
    return [
        (cx + radius * math.cos(math.radians(a + 90 * k / steps)), cy + radius * math.sin(math.radians(a + 90 * k / steps)))
        for cx, cy, a in corners
        for k in range(steps + 1)
    ]


def star(outer, inner, points=8, turn=0.0):
    return [
        ((outer if k % 2 == 0 else inner) * math.cos(turn + math.pi * k / points),
         (outer if k % 2 == 0 else inner) * math.sin(turn + math.pi * k / points))
        for k in range(points * 2)
    ]  # fmt: skip


class Arch:
    """A pointed arch: straight sides to `spring`, then two arcs meeting `rise` above it."""

    def __init__(self, half: float, spring: float, rise: float) -> None:
        self.half, self.spring, self.rise = half, spring, rise
        self.offset = (rise**2 - half**2) / (2 * half)
        self.radius = half + self.offset

    def top(self, x: float) -> float:
        return self.spring + math.sqrt(max(self.radius**2 - (abs(x) + self.offset) ** 2, 0))

    def reach(self, z: float) -> float:
        if z <= self.spring:
            return self.half
        return max(math.sqrt(max(self.radius**2 - (z - self.spring) ** 2, 0)) - self.offset, 0)

    def outline(self, floor: float = 0.0, steps: int = 28):
        limit = math.asin(min(self.rise / self.radius, 1))
        right = [
            (self.radius * math.cos(limit * k / steps) - self.offset, self.spring + self.radius * math.sin(limit * k / steps))
            for k in range(steps + 1)
        ]
        return [(self.half, floor), *right, *[(-x, z) for x, z in reversed(right[:-1])], (-self.half, floor)]

    def grown(self, by: float) -> "Arch":
        rise = math.sqrt((self.radius + by) ** 2 - self.offset**2)
        return Arch(self.half + by, self.spring, rise)


def lattice(arch: Arch, where, material, *, floor=0.0, gap=0.105, thick=0.011, parent=None):
    """A turned-wood screen (mashrabiya) that fills an arch: bars, beads and small diagonals."""
    shape = bmesh.new()

    def bar(a, b, radius):
        a, b = Vector(a), Vector(b)
        turn = (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
        bmesh.ops.create_cone(
            shape, cap_ends=True, segments=8, radius1=radius, radius2=radius, depth=(b - a).length,
            matrix=Matrix.Translation((a + b) / 2) @ turn,
        )  # fmt: skip

    columns = [k * gap for k in range(-int(arch.half / gap), int(arch.half / gap) + 1)]
    rows = [floor + gap * (k + 0.5) for k in range(int((arch.spring + arch.rise - floor) / gap))]
    for x in columns:
        bar((x, 0, floor), (x, 0, arch.top(x)), thick)
    for z in rows:
        if arch.reach(z) > 0.03:
            bar((-arch.reach(z), 0, z), (arch.reach(z), 0, z), thick)
    for x in columns:
        for z in rows:
            if abs(x) < arch.reach(z) - 0.02:
                bmesh.ops.create_uvsphere(
                    shape, u_segments=12, v_segments=8, radius=thick * 2.5, matrix=Matrix.Translation((x, 0, z))
                )
                ring_size = gap * 0.27
                for k in range(4):
                    a, b = math.pi / 2 * k, math.pi / 2 * (k + 1)
                    bar(
                        (x + ring_size * math.cos(a), 0, z + ring_size * math.sin(a)),
                        (x + ring_size * math.cos(b), 0, z + ring_size * math.sin(b)), thick * 0.7,
                    )  # fmt: skip
    mesh = bpy.data.meshes.new("lattice")
    shape.to_mesh(mesh)
    item = add("lattice", mesh)
    item.location = where
    return _finish(item, material, parent)


def plant(where, size: float, paint: Paint, *, seed: int = 1, blooms: int = 0, parent=None):
    """A potted plant grown from a seed: arching stems with folded leaves."""
    rng = random.Random(seed)
    pot = size * 0.2
    x, y, z = where
    cylinder(pot * 0.72, pot * 1.3, (x, y, z + pot * 0.65), paint["clay"], top=pot, bevel=pot * 0.06, parent=parent)
    ring(pot * 0.98, pot * 0.07, (x, y, z + pot * 1.3), paint["satin"], parent=parent)
    shape = bmesh.new()
    for _ in range(int(9 + 11 * size)):
        angle, lean = rng.uniform(0, math.tau), rng.uniform(0.12, 0.62)
        length = size * rng.uniform(0.5, 0.95)
        points = [
            Vector((math.cos(angle) * lean * length * t**1.6, math.sin(angle) * lean * length * t**1.6, length * t * (1 - 0.18 * t)))
            for t in (0, 0.25, 0.5, 0.75, 1)
        ]
        for k, point in enumerate(points[1:], 1):
            for side in (-1, 1) if k < 4 else (0,):
                heading = angle + side * rng.uniform(0.7, 1.3)
                blade = size * rng.uniform(0.13, 0.21)
                forward = Vector((math.cos(heading), math.sin(heading), rng.uniform(0.0, 0.7))).normalized()
                across = forward.cross(Vector((0, 0, 1))).normalized() * blade * 0.3
                droop = Vector((0, 0, -blade * 0.18))
                rim = [point, point + forward * blade * 0.45 + across, point + forward * blade + droop,
                       point + forward * blade * 0.45 - across]  # fmt: skip
                spine = shape.verts.new(point + forward * blade * 0.5 + Vector((0, 0, -blade * 0.06)))
                verts = [shape.verts.new(v) for v in rim]
                for i in range(4):
                    shape.faces.new((verts[i], verts[(i + 1) % 4], spine))
        tube([point + Vector((x, y, z + pot * 1.25)) for point in points], size * 0.006, paint["leaf"], parent=parent)
    mesh = bpy.data.meshes.new("leaves")
    shape.to_mesh(mesh)
    leaves = add("leaves", mesh)
    leaves.location = (x, y, z + pot * 1.25)
    _finish(leaves, paint["leaf"], parent)
    leaves.modifiers.new("soft", "SUBSURF").render_levels = 2
    for _ in range(blooms):
        angle, far = rng.uniform(0, math.tau), rng.uniform(0.1, 0.4) * size
        spot = (x + math.cos(angle) * far, y + math.sin(angle) * far, z + pot + size * rng.uniform(0.6, 0.95))
        ball(size * 0.05, spot, paint["bloom"], scale=(1, 1, 0.8), rings=10, parent=parent)
    return leaves
