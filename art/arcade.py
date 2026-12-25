"""The Living World: a riwaq of seven niches. Each stage shows what verified mastery has lit so far.

stage 0  the carved screen is closed          stage 3  lantern lit, planting grown, screen glows behind
stage 1  open, the object waits in shade      stage 4  full light, blooms, brass star and water catch it
stage 2  lantern kindled, first plant
"""

import argparse
import math
from pathlib import Path

import bpy  # loads the modules below, so it comes first

# isort: split
import bmesh
from kit import (Arch, Paint, add, ball, box, camera, cylinder, lamp, lattice, mix, plant, plate, reset, ring, shoot, sky,
                 star, tube)  # fmt: skip
from mathutils import Matrix, Vector
from subjects import OBJECTS

BAY = 2.0
OVERLAP = 0.2  # of wall on both sides of a bay, where the client cross-fades two different stages
OPENING = Arch(half=0.66, spring=1.5, rise=0.86)
GLOW = (0.0, 0.0, 9.0, 22.0, 34.0)


def tunnel(arch: Arch, x: float, front: float, back: float, material) -> None:
    """The inside of a niche: the arch outline swept backwards."""
    shape = bmesh.new()
    rims = [[shape.verts.new((px, y, z)) for px, z in arch.outline()] for y in (front, back)]
    for k in range(len(rims[0]) - 1):
        shape.faces.new((rims[0][k], rims[1][k], rims[1][k + 1], rims[0][k + 1]))
    mesh = bpy.data.meshes.new("tunnel")
    shape.to_mesh(mesh)
    item = add("tunnel", mesh)
    item.location.x = x
    item.data.materials.append(material)
    for face in mesh.polygons:
        face.use_smooth = True


def lantern(paint: Paint, x: float, stage: int) -> None:
    y, z = 0.12, 1.93
    tube([(x, y, z + 0.13), (x, y, OPENING.spring + OPENING.rise - 0.01)], 0.005, paint["metal"])
    ring(0.018, 0.005, (x, y, z + 0.14), paint["metal"], turn=(math.pi / 2, 0, 0))
    cylinder(0.075, 0.075, (x, y, z + 0.09), paint["metal"], top=0.016, sides=8)
    cylinder(0.082, 0.014, (x, y, z + 0.048), paint["metal"], sides=8, bevel=0.003)
    cylinder(0.05, 0.014, (x, y, z - 0.14), paint["metal"], sides=8, bevel=0.003)
    cylinder(0.05, 0.05, (x, y, z - 0.165), paint["metal"], top=0.012, sides=8, turn=(math.pi, 0, 0))
    for k in range(8):
        angle = math.tau * (k + 0.5) / 8
        a = Vector((x + math.cos(angle) * 0.074, y + math.sin(angle) * 0.074, z + 0.045))
        b = Vector((x + math.cos(angle) * 0.047, y + math.sin(angle) * 0.047, z - 0.135))
        tube([a, b], 0.0042, paint["metal"])
    ball(0.034, (x, y, z - 0.045), paint.light("flame", (0.0, 0.05, 14, 30, 42)[stage]), scale=(1, 1, 1.35), rings=16)
    if GLOW[stage]:
        light = lamp("POINT", (x, y - 0.02, z - 0.05), GLOW[stage] * (1.7 if paint.night else 0.9), paint.glow)
        light.data.shadow_soft_size = 0.05


def band(paint: Paint, x: float, stage: int) -> None:
    """The quiet frieze and cornice that tie every bay together and run on past the frame."""
    for k in range(5):
        spot = (x - BAY / 2 + (k + 0.5) * BAY / 5, -0.012, 2.72)
        plate(star(0.125, 0.096), 0.024, spot, paint["stone"], bevel=0.006)
        plate(star(0.074, 0.057, turn=math.pi / 8), 0.02, (spot[0], -0.03, spot[2]), paint["satin" if stage >= 3 else "wood"], bevel=0.004)
    for height, thick, deep in ((2.55, 0.035, 0.05), (2.89, 0.035, 0.05), (3.02, 0.07, 0.1)):
        box((BAY + 0.02, deep, thick), (x, -deep / 2, height), paint["stone"], bevel=0.008)


def bay(paint: Paint, index: int, code: str, stage: int) -> None:
    x = index * BAY
    niche = OPENING
    wall = [(-BAY / 2, 0), (BAY / 2, 0), (BAY / 2, 3.5), (-BAY / 2, 3.5)]
    plate(wall, 0.16, (x, 0.08, 0), paint["plaster"], holes=[niche.outline(-0.01)])
    for grow, deep, tone in ((0.1, 0.05, "stone"), (0.125, 0.03, "satin")):
        outer = niche.grown(grow).outline()
        inner = niche.grown(grow - 0.1 if tone == "stone" else grow - 0.014).outline()
        plate([*outer, *reversed(inner)], deep, (x, -deep / 2, 0), paint[tone], bevel=0.006)
    tunnel(niche, x, 0.1, 0.95, paint["plaster"])
    plate(niche.outline(), 0.02, (x, 0.96, 0), paint["deep"])
    band(paint, x, stage)
    if stage == 0:
        lattice(OPENING.grown(-0.03), (x, 0.03, 0), paint["wood"], floor=0.03)
        plate([*OPENING.outline(), *reversed(OPENING.grown(-0.04).outline())], 0.05, (x, 0.03, 0), paint["wood"], bevel=0.006)
        box((0.02, 0.05, 2.3), (x, 0.0, 1.16), paint["wood"], bevel=0.006)
        for side in (-1, 1):
            ring(0.03, 0.006, (x + side * 0.05, -0.03, 1.0), paint["metal"], turn=(math.pi / 2, 0, 0))
        return
    lantern(paint, x, stage)
    if stage >= 2:  # what the lantern gives back to the wall, the plinth and the water
        spill = lamp("AREA", (x, -1.5, 2.1), (7.0 if paint.night else 2.0) * (stage - 1), paint.glow, aim=(x, 0.3, 0.5))
        spill.data.size, spill.visible_glossy = 0.9, False
    wash = lamp("AREA", (x, 0.25, 2.2), (3.2 if paint.night else 6.0) + 2.4 * stage, mix(paint.glow, "#FFFFFF", 0.35), aim=(x, 0.95, 0.9))
    wash.data.size, wash.visible_glossy = 0.7, False
    cylinder(0.43, 0.06, (x, 0.42, 0.03), paint["stone"], sides=8, bevel=0.012, turn=(0, 0, math.pi / 8))
    cylinder(0.36, 0.42, (x, 0.42, 0.26), paint["stone"], sides=8, bevel=0.014, turn=(0, 0, math.pi / 8))
    cylinder(0.4, 0.05, (x, 0.42, 0.49), paint["wood"], sides=8, bevel=0.01, turn=(0, 0, math.pi / 8))
    OBJECTS[code](paint, Vector((x, 0.4, 0.515)), (0, 0.0, 0.35, 0.7, 1.0)[stage])
    if stage >= 2:
        plant((x - 0.5, 0.24, 0), 0.42 if stage == 2 else 0.62, paint, seed=index * 7 + 3)
    if stage >= 3:
        plant((x + 0.5, 0.26, 0), 0.5, paint, seed=index * 7 + 5, blooms=6 if stage == 4 else 0)
        fill = lamp("AREA", (x, 0.88, 1.62), 2.2 * (stage - 2), paint.glow, aim=(x, 0.2, 0.7))
        fill.data.size = 0.5
    if stage == 4:
        plate(star(0.085, 0.046, turn=math.pi / 8), 0.024, (x, -0.07, 2.465), paint.light("crown", 1.5 if paint.night else 0.35), bevel=0.006)
        ball(0.018, (x, -0.09, 2.465), paint.light("crown", 6), rings=12)


def column(paint: Paint, x: float) -> None:
    """Slender columns stand on the seam between bays, so any two stages meet cleanly."""
    y = -0.14
    cylinder(0.07, 1.24, (x, y, 0.8), paint["stone"])
    cylinder(0.1, 0.06, (x, y, 0.15), paint["stone"], top=0.078, bevel=0.01)
    box((0.24, 0.24, 0.12), (x, y, 0.06), paint["stone"], bevel=0.015)
    ring(0.073, 0.011, (x, y, 0.2), paint["metal"])
    ring(0.073, 0.011, (x, y, 1.41), paint["metal"])
    cylinder(0.075, 0.13, (x, y, 1.49), paint["stone"], top=0.13, bevel=0.012)
    box((0.29, 0.29, 0.05), (x, y, 1.58), paint["stone"], bevel=0.01)


def ground(paint: Paint, first: float, last: float) -> None:
    wide, middle = last - first + 6, (first + last) / 2
    box((wide, 0.62, 0.4), (middle, -0.13, -0.2), paint["stone"], bevel=0.02)
    box((wide, 1.12, 0.06), (middle, 0.5, -0.029), paint["stone"], bevel=0.0)
    box((wide, 0.05, 0.05), (middle, -0.455, -0.02), paint["satin"], bevel=0.008)
    box((wide, 9, 0.02), (middle, -4.9, -0.17), paint["water"], bevel=0.0)
    for x in (k * 0.5 for k in range(int(first * 2) - 6, int(last * 2) + 7)):
        box((0.008, 0.5, 0.004), (x, -0.12, 0.001), paint["wood"], bevel=0)


def daylight(paint: Paint, middle: float) -> None:
    """Morning sun through an unseen screen, or a blue hour in which the lanterns lead."""
    if paint.night:
        sky(mix(paint.tokens["surface"], "#8FA3C4", 0.3), 0.62)
        sun = lamp("SUN", (0, 0, 9), 0.8, mix(paint.tokens["muted"], "#A9BCE0", 0.5), aim=(5.5, 6.5, 0))
        sun.data.angle = 0.05
        return
    sky(mix(paint.tokens["surface"], "#FFFFFF", 0.5), 0.72)
    sun = lamp("SUN", (0, 0, 9), 3.4, "#FFE3B8", aim=(6.4, 5.6, 1.8))
    sun.data.angle = 0.012
    # The gobo: slats and crossings far outside the frame, only their pattern of light arrives.
    toward = Vector((6.4, 5.6, -7.2)).normalized()
    turn = toward.to_track_quat("Z", "Y").to_matrix().to_4x4()
    shape = bmesh.new()
    for k in range(-60, 61):
        for along in (Matrix.Identity(4), Matrix.Rotation(math.pi / 2, 4, "Z")):
            bmesh.ops.create_cube(
                shape, size=1, matrix=turn @ along @ Matrix.Translation((k * 0.34, 0, 0)) @ Matrix.Diagonal((0.1, 26, 0.01, 1))
            )
    mesh = bpy.data.meshes.new("gobo")
    shape.to_mesh(mesh)
    gobo = add("gobo", mesh)
    gobo.location = Vector((middle, 0, 1.4)) - toward * 9
    gobo.data.materials.append(paint["dark"])
    gobo.visible_camera = gobo.visible_glossy = gobo.visible_diffuse = gobo.visible_transmission = False


def build(theme: str, mode: str, stages: list[int], *, height: int, samples: int, bays: list[int] | None = None) -> None:
    codes = list(OBJECTS)
    chosen = bays or list(range(len(codes)))
    tall = 4.0
    wide = len(chosen) * BAY + 2 * OVERLAP
    reset(round(height * wide / tall), height, samples)
    paint = Paint(theme, mode)
    # Arabic reads from the right, so the first subject stands there and the light runs on unbroken.
    for place, (index, stage) in enumerate(zip(reversed(chosen), reversed(stages), strict=True)):
        bay(paint, place, codes[index], stage)
    for end, stage in ((-1, stages[-1]), (len(chosen), stages[0])):
        plate([(-1, 0), (1, 0), (1, 3.5), (-1, 3.5)], 0.16, (end * BAY, 0.08, 0), paint["plaster"])
        band(paint, end * BAY, stage)
    for seam in range(len(chosen) + 1):
        column(paint, (seam - 0.5) * BAY)
    ground(paint, -BAY / 2, (len(chosen) - 0.5) * BAY)
    middle = (len(chosen) - 1) * BAY / 2
    daylight(paint, middle)
    tilt = math.radians(11)
    aim = Vector((middle, 0, 0.995))
    camera(aim + Vector((0, -math.cos(tilt), math.sin(tilt))) * 12, aim, ortho=max(wide, tall))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("theme")
    parser.add_argument("mode")
    parser.add_argument("--stages", default="4")
    parser.add_argument("--bays", default="")
    parser.add_argument("--height", type=int, default=900)
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    bays = [int(k) for k in args.bays.split(",")] if args.bays else list(range(7))
    stages = [int(k) for k in args.stages.split(",")]
    build(args.theme, args.mode, stages if len(stages) == len(bays) else stages[:1] * len(bays),
          height=args.height, samples=args.samples, bays=bays)  # fmt: skip
    shoot(Path(args.out))
