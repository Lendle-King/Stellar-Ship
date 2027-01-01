"""Hash only the new catalog, transforms and the outputs it references."""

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
    return {
        "Surfaces/" + name: hashlib.sha256((surfaces / name).read_bytes()).hexdigest()
        for name in sorted(names)
    }


if __name__ == "__main__":
    path = opt / "checksums.json"
    data = json.loads(path.read_text(encoding="utf8"))
    data.update(entries())
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8", newline="\n")
