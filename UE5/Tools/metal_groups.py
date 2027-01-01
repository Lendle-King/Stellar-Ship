"""Persist authored face selection so Blender mesh builds don't require the large V2 set."""

import numpy as np
from pathlib import Path

root = Path(__file__).resolve().parents[1]
groups = {
    "Portal": (
        "Grip sleeve",
        "Grip collar",
        "Extruded jamb",
        "Handhold",
        "Handhold bush",
        "Observation grip",
        "Observation mount",
        "Keeper",
        "Pressure rim",
        "Demist",
        "Gauge body",
        "Guide shoe",
        "Trigger guard",
        "Mullion",
        "Threshold",
    ),
    "Airlock": (
        "Riser",
        "Riser union",
        "Drawer lever",
        "Entry pull",
        "Latch tooth",
        "Lock seam",
        "Dog face",
        "Dog mount",
        "Rear flange",
        "Rear retainer",
        "Locking bar",
        "Standoff",
        "Side latch",
    ),
    "Berth": (
        "Reading hinge",
        "Reading lamp",
        "Button face",
        "Grip",
        "Rail",
        "Track",
        "Hinge barrel",
        "Niche top",
        "Pocket stud",
        "Zip pull",
        "Curtain glide",
    ),
    "Details": (
        "Bearing",
        "Boom pivot",
        "Earcup",
        "Flask",
        "Flask band",
        "Flask clasp",
        "Flask latch",
        "Frame",
        "Fork",
        "Knob",
        "Lamp base",
        "Monitor arm",
        "Pen",
        "Power rail",
        "Task head",
        "Shell",
    ),
}
if __name__ == "__main__":
    selections = {}
    for key, selected in groups.items():
        with np.load(root / "Saved" / "Materials" / (key + ".npz")) as data:
            names = data["names"][data["obj"]]
            mat = data["mats"][data["obj"]]
            assert set(selected) <= set(names)
            mask = np.isin(names, selected) & np.isin(
                mat, ["Titanium", "Brass", "Alloy", "Stud"]
            )
            if key == "Portal":
                assert (
                    mask[names == "Handhold"].all()
                    and mask[names == "Observation grip"].all()
                )
            selections[key] = mask
            print(key, int(mask.sum()))
    np.savez_compressed(root / "Optimized" / "Flight" / "MetalParts.npz", **selections)
