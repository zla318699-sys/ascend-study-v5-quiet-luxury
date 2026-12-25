"""Renders the Living World for all twelve appearances and cuts it into one image per subject and stage.

    <blender-env>/bin/python art/render_world.py [--only heritage-light ...]

Finished files are kept, so an interrupted run continues where it stopped. Needs `bpy` and `pillow` in a separate
environment: neither is a dependency of the product.
"""

import argparse
import tempfile
import time
from pathlib import Path

import arcade
from kit import ROOT, THEMES, shoot
from PIL import Image

OUT = ROOT / "web/public/art/v1/world"
HEIGHT, SAMPLES = 840, 16

parser = argparse.ArgumentParser()
parser.add_argument("--only", nargs="*", default=[])
looks = parser.parse_args().only or [f"{theme}-{mode}" for theme in THEMES for mode in ("light", "dark")]
codes = list(arcade.OBJECTS)
for look in looks:
    theme, mode = look.split("-")
    for stage in range(5):
        targets = [OUT / look / f"{code}-{stage}.avif" for code in codes]
        if all(target.exists() for target in targets):
            continue
        began = time.time()
        arcade.build(theme, mode, [stage] * len(codes), height=HEIGHT, samples=SAMPLES)
        with tempfile.TemporaryDirectory() as folder:
            whole = Path(folder) / "whole.png"
            shoot(whole)
            picture = Image.open(whole).convert("RGB")
        unit = picture.width / (len(codes) * arcade.BAY + 2 * arcade.OVERLAP)
        for index, target in enumerate(targets):
            left = round((len(codes) - 1 - index) * arcade.BAY * unit)
            right = left + round((arcade.BAY + 2 * arcade.OVERLAP) * unit)
            target.parent.mkdir(parents=True, exist_ok=True)
            picture.crop((left, 0, right, picture.height)).save(target, quality=58, speed=4)
        print(f"{look} stage {stage}: {time.time() - began:.0f} s", flush=True)
