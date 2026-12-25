"""One object per subject, about 0.8 wide and 0.75 tall, standing on z = 0. `lit` is 0 to 1."""

import math
from collections.abc import Callable

from kit import Paint, ball, box, cylinder, plate, ring, rounded, tube
from mathutils import Vector


def switching(paint: Paint, at: Vector, lit: float) -> None:
    """A walnut switch, its cords rising to glass hosts."""
    x, y, z = at
    box((0.66, 0.36, 0.17), (x, y, z + 0.1), paint["wood"], bevel=0.03)
    box((0.58, 0.02, 0.1), (x, y - 0.18, z + 0.1), paint["satin"], bevel=0.006)
    for k in (-1, 1):
        cylinder(0.022, 0.03, (x + k * 0.26, y - 0.05, z + 0.012), paint["metal"])
    hosts = [(-0.3, 0.05, 0.52, 0.085), (0.0, 0.1, 0.68, 0.105), (0.31, 0.04, 0.47, 0.085)]
    for k in range(5):
        port = Vector((x - 0.22 + k * 0.11, y - 0.195, z + 0.1))
        box((0.062, 0.02, 0.052), port, paint["dark"], bevel=0.004)
        ball(0.009, port + Vector((0, -0.006, 0.042)), paint.light("port", 1 + 7 * lit), rings=8)
    for k, (dx, dy, dz, size) in zip((0, 2, 4), hosts, strict=True):
        start = Vector((x - 0.22 + k * 0.11, y - 0.2, z + 0.1))
        end = Vector((x + dx, y + dy, z + dz - size))
        tube([start, start + Vector((0, -0.09, 0.0)), start + Vector((dx * 0.2, -0.12, 0.13)),
              end + Vector((0, -0.05, -0.16)), end + Vector((0, 0, -0.05)), end], 0.013, paint["linen"])  # fmt: skip
        cylinder(size * 0.5, 0.03, end + Vector((0, 0, 0.0)), paint["metal"], bevel=0.006)
        ball(size, (x + dx, y + dy, z + dz), paint["glass"], rings=32)
        ball(size * 0.42, (x + dx, y + dy, z + dz), paint.light("host", 0.4 + 3.2 * lit), rings=16)


def processors(paint: Paint, at: Vector, lit: float) -> None:
    """A processor stood on edge: ceramic body, brass legs, a lit glass core."""
    x, y, z = at
    size = 0.56
    centre = Vector((x, y, z + 0.4))
    plate(rounded(size, size, 0.05), 0.09, centre, paint["glaze"], bevel=0.012)
    plate(rounded(size * 0.8, size * 0.8, 0.035), 0.02, centre + Vector((0, -0.06, 0)), paint["satin"], bevel=0.004)
    plate(rounded(size * 0.7, size * 0.7, 0.03), 0.03, centre + Vector((0, -0.07, 0)), paint["ceramic"], bevel=0.006)
    for k in range(7):
        step = (k - 3) * 0.066
        for side in (-1, 1):
            box((0.075, 0.022, 0.026), centre + Vector((side * (size / 2 + 0.035), 0, step)), paint["metal"], bevel=0.005)
            box((0.026, 0.022, 0.075), centre + Vector((step, 0, side * (size / 2 + 0.035))), paint["metal"], bevel=0.005)
    for k in range(3):
        for turn in range(4):
            angle = math.pi / 2 * turn
            offset = (k - 1) * 0.05
            a = Vector((math.cos(angle) * 0.12 - math.sin(angle) * offset, 0, math.sin(angle) * 0.12 + math.cos(angle) * offset))
            b = Vector((math.cos(angle) * 0.185 - math.sin(angle) * offset * 1.5, 0, math.sin(angle) * 0.185 + math.cos(angle) * offset * 1.5))
            tube([centre + a + Vector((0, -0.088, 0)), centre + b + Vector((0, -0.088, 0))], 0.004, paint["metal"])
    plate(rounded(0.2, 0.2, 0.03), 0.06, centre + Vector((0, -0.1, 0)), paint.light("core", 0.3 + 1.7 * lit), bevel=0.01)
    plate(rounded(0.24, 0.24, 0.04), 0.09, centre + Vector((0, -0.1, 0)), paint["glass"], bevel=0.014)
    box((0.34, 0.2, 0.05), (x, y, z + 0.025), paint["wood"], bevel=0.015)


def workshop(paint: Paint, at: Vector, lit: float) -> None:
    """An open computer case with its fan and board, and a brass screwdriver leaning on it."""
    x, y, z = at
    box((0.5, 0.36, 0.035), (x - 0.03, y, z + 0.035), paint["glaze"], bevel=0.012)
    box((0.5, 0.36, 0.03), (x - 0.03, y, z + 0.665), paint["glaze"], bevel=0.012)
    box((0.03, 0.36, 0.62), (x - 0.265, y, z + 0.35), paint["glaze"], bevel=0.012)
    box((0.5, 0.025, 0.62), (x - 0.03, y + 0.17, z + 0.35), paint["glaze"], bevel=0.01)
    box((0.03, 0.36, 0.62), (x + 0.205, y, z + 0.35), paint["glaze"], bevel=0.012)
    box((0.36, 0.02, 0.44), (x - 0.03, y + 0.145, z + 0.4), paint["deep"], bevel=0.006)
    hub = Vector((x - 0.05, y + 0.06, z + 0.44))
    ring(0.125, 0.014, hub, paint["metal"], turn=(math.pi / 2, 0, 0))
    ball(0.034, hub, paint.light("hub", 0.6 + 6 * lit), rings=16)
    for k in range(7):
        angle = math.tau * k / 7
        box((0.088, 0.008, 0.05), hub + Vector((math.cos(angle) * 0.073, 0, math.sin(angle) * 0.073)), paint["ceramic"],
            bevel=0.004, turn=(0.5, -angle, 0))  # fmt: skip
    for k in range(4):
        box((0.018, 0.05, 0.26), (x + 0.1 + k * 0.027, y + 0.1, z + 0.46), paint["satin" if k % 2 else "ceramic"], bevel=0.003)
    box((0.3, 0.13, 0.1), (x - 0.06, y + 0.05, z + 0.125), paint["satin"], bevel=0.012)
    for k in range(3):
        ball(0.011, (x - 0.15 + k * 0.05, y - 0.02, z + 0.125), paint.light("lamp", 1 + 6 * lit), rings=8)
    tilt = 0.22
    foot = Vector((x + 0.37, y - 0.1, z + 0.02))
    axis = Vector((-math.sin(tilt), 0, math.cos(tilt)))
    cylinder(0.012, 0.3, foot + axis * 0.15, paint["metal"], turn=(0, -tilt, 0), sides=24)
    cylinder(0.036, 0.23, foot + axis * 0.4, paint["wood"], top=0.03, turn=(0, -tilt, 0), bevel=0.012, sides=32)
    cylinder(0.038, 0.02, foot + axis * 0.285, paint["metal"], turn=(0, -tilt, 0), bevel=0.004, sides=32)


def databases(paint: Paint, at: Vector, lit: float) -> None:
    """Three stored tables as ceramic drums between brass bands, the newest one lit."""
    x, y, z = at
    for k in range(3):
        base = z + 0.02 + k * 0.215
        cylinder(0.3, 0.165, (x, y, base + 0.0825), paint["glaze" if k == 1 else "ceramic"], bevel=0.022, sides=96)
        ring(0.299, 0.011, (x, y, base + 0.028), paint["metal"])
        for column in range(3):
            angle = -math.pi / 2 + (column - 1) * 0.52
            spot = Vector((x + math.cos(angle) * 0.299, y + math.sin(angle) * 0.299, base + 0.095))
            ball(0.018, spot, paint.light("cell", 0.7 + 7 * lit if column <= k else 0.25), rings=10)
        if k < 2:
            cylinder(0.24, 0.05, (x, y, base + 0.19), paint["satin"], sides=64)
    cylinder(0.2, 0.012, (x, y, z + 0.62), paint.light("lid", 0.2 + 1.6 * lit), sides=64)


def basic(paint: Paint, at: Vector, lit: float) -> None:
    """A form with a title bar, a field and two buttons, and the loop that runs behind it."""
    x, y, z = at
    ring(0.3, 0.018, (x + 0.1, y + 0.13, z + 0.42), paint["metal"], turn=(math.pi / 2, 0, 0))
    for k in range(5):
        angle = 0.5 + k * 0.5
        glow = 6 * lit * (k + 1) / 5 + 0.4
        spot = (x + 0.1 + math.cos(angle) * 0.3, y + 0.13, z + 0.42 + math.sin(angle) * 0.3)
        ball(0.026 + 0.004 * k, spot, paint.light("bead", glow), rings=12)
    tilt = (math.pi / 2 - 0.1, 0, 0)
    face = Vector((x - 0.05, y - 0.02, z + 0.33))
    up, out = Vector((0, 0.1, 0.995)), Vector((0, -0.995, 0.1))

    def on(px: float, pz: float, lift: float) -> Vector:
        return face + Vector((px, 0, 0)) + up * pz + out * lift

    plate(rounded(0.6, 0.46, 0.045), 0.05, face, paint["ceramic"], bevel=0.01, turn=tilt)
    plate(rounded(0.54, 0.075, 0.02), 0.012, on(0, 0.17, 0.034), paint["glaze"], bevel=0.003, turn=tilt)
    for k in range(3):
        ball(0.012, on(0.22 - k * 0.04, 0.17, 0.046), paint["metal"], rings=10)
    plate(rounded(0.5, 0.085, 0.016), 0.008, on(0, 0.055, 0.034), paint["linen"], bevel=0.002, turn=tilt)
    plate(rounded(0.3, 0.03, 0.01), 0.006, on(0.08, -0.03, 0.034), paint["satin"], bevel=0.002, turn=tilt)
    plate(rounded(0.21, 0.085, 0.03), 0.03, on(0.13, -0.135, 0.045), paint.light("key", 0.25 + 1.6 * lit), bevel=0.008, turn=tilt)
    plate(rounded(0.21, 0.085, 0.03), 0.03, on(-0.13, -0.135, 0.045), paint["wood"], bevel=0.008, turn=tilt)
    box((0.42, 0.2, 0.05), (x - 0.05, y + 0.02, z + 0.025), paint["wood"], bevel=0.015)


def systems(paint: Paint, at: Vector, lit: float) -> None:
    """A filing chest: folders are drawers, and the open one shows its papers."""
    x, y, z = at
    box((0.62, 0.36, 0.62), (x, y + 0.03, z + 0.34), paint["wood"], bevel=0.02)
    box((0.68, 0.42, 0.03), (x, y + 0.03, z + 0.665), paint["wood"], bevel=0.01)
    for row in range(3):
        for column in range(2):
            opened = 0.15 if (row, column) == (1, 1) else 0.0
            spot = Vector((x - 0.145 + column * 0.29, y - 0.155 - opened, z + 0.15 + row * 0.19))
            box((0.265, 0.03, 0.165), spot, paint["glaze" if (row + column) % 2 else "ceramic"], bevel=0.01)
            ball(0.02, spot + Vector((0, -0.03, 0)), paint["metal"], rings=14)
            box((0.09, 0.006, 0.035), spot + Vector((0, -0.017, 0.045)), paint["satin"], bevel=0.002)
            if opened:
                box((0.245, opened + 0.03, 0.012), spot + Vector((0, opened / 2, -0.07)), paint["wood"], bevel=0.003)
                for k in range(5):
                    tone = paint.light("file", 0.4 + 3 * lit) if k == 2 else paint["paper"]
                    box((0.2, 0.007, 0.13 + 0.012 * (k % 3)), spot + Vector((0, 0.028 + k * 0.024, 0.015)), tone, bevel=0.002)
    for k in (-1, 1):
        cylinder(0.03, 0.04, (x + k * 0.27, y - 0.1, z + 0.015), paint["metal"], top=0.036)


def reports(paint: Paint, at: Vector, lit: float) -> None:
    """Bound reports, one standing open on its pages, with a brass pen."""
    x, y, z = at
    for k, (tone, width) in enumerate((("glaze", 0.62), ("linen", 0.56))):
        base = z + 0.05 + k * 0.105
        box((width, 0.4, 0.075), (x + 0.02 * k, y + 0.02, base), paint["paper"], bevel=0.006)
        for side in (-1, 1):
            box((width + 0.02, 0.42, 0.013), (x + 0.02 * k, y + 0.02, base + side * 0.044), paint[tone], bevel=0.005)
        box((width + 0.02, 0.014, 0.1), (x + 0.02 * k, y - 0.19, base), paint[tone], bevel=0.005)
        for band in (-0.18, 0.18):
            box((0.018, 0.017, 0.1), (x + 0.02 * k + band, y - 0.193, base), paint["metal"], bevel=0.003)
    for side in (-1, 1):
        leaf = Vector((x + side * 0.152, y + 0.05, z + 0.445))
        turn = (math.pi / 2 - 0.2, 0, side * 0.24)
        plate(rounded(0.32, 0.42, 0.012), 0.028, leaf + Vector((0, 0.02, 0)), paint["glaze"], bevel=0.004, turn=turn)
        plate(rounded(0.29, 0.39, 0.01), 0.03, leaf + Vector((0, -0.012, 0.004)), paint["paper"], bevel=0.004, turn=turn)
        for row in range(6):
            tone = paint.light("line", 0.5 + 4 * lit) if (row, side) == (0, 1) else paint["satin"]
            width = 0.21 if row % 3 != 2 else 0.13
            height = 0.135 - row * 0.052
            spot = leaf + Vector((side * -0.004 * row, -0.034 - 0.02 * (0.2 - height), height))
            plate(rounded(width, 0.011, 0.004), 0.003, spot + Vector((0, height * 0.2, 0)), tone, turn=turn)
    tube([(x + 0.33, y - 0.16, z + 0.012), (x + 0.36, y - 0.06, z + 0.3)], 0.013, paint["metal"])
    cylinder(0.0135, 0.05, (x + 0.327, y - 0.17, z + 0.0), paint["dark"], top=0.002, turn=(math.pi - 0.35, 0.1, 0))


OBJECTS: dict[str, Callable[[Paint, Vector, float], None]] = {
    "switching": switching,
    "processors": processors,
    "computer-services": workshop,
    "databases": databases,
    "visual-basic": basic,
    "windows-systems": systems,
    "technical-reports": reports,
}
