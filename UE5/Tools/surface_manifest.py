"""Hash the original surface library, flight atlases, optics and shader template."""

import hashlib
import json
from pathlib import Path

opt = Path(__file__).resolve().parents[1] / "Optimized"
surfaces = opt / "Surfaces"


def entries():
    catalog = json.loads((surfaces / "catalog.json").read_text(encoding="utf8"))
    names = {key + ".png" for pair in catalog.values() for key in pair if key}
    names.update(k + ".npz" for k in ("Portal", "Airlock", "Shell", "Berth"))
    names.add("catalog.json")
    assert len(names) == 17
    data = {
        "Surfaces/" + name: hashlib.sha256((surfaces / name).read_bytes()).hexdigest()
        for name in sorted(names)
    }

    flight = {"MetalParts.npz", "Optics.json", "Metal.ush"}
    flight.update(f"Env{i}.png" for i in range(5))
    flight.update("Flight_" + key + ".png" for key in catalog if key != "Fabric")
    assert len(flight) == 15
    for name in sorted(flight):
        key = "Flight/" + name
        data[key] = hashlib.sha256((opt / key).read_bytes()).hexdigest()
    return data


if __name__ == "__main__":
    path = opt / "checksums.json"
    data = json.loads(path.read_text(encoding="utf8"))
    data.update(entries())
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8", newline="\n")
