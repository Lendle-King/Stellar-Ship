"""Download only the pinned CC0 source sets needed to rebuild the surface bakes."""

from pathlib import Path
import hashlib, json, urllib.request

folder = Path(__file__).resolve().parents[1] / "Saved" / "PBR"
manifest = json.loads(Path(__file__).with_name("cc0_inputs.json").read_text())


def verify(path, metadata):
    if hashlib.sha256(path.read_bytes()).hexdigest() != metadata["sha256"]:
        raise ValueError("Source digest mismatch: " + str(path))


if __name__ == "__main__":
    folder.mkdir(exist_ok=True, parents=True)
    for name, metadata in manifest.items():
        dest = folder / name
        if not dest.exists():
            partial = dest.with_suffix(".part")
            with urllib.request.urlopen(metadata["url"], timeout=120) as stream:
                partial.write_bytes(stream.read())
            verify(partial, metadata)
            partial.replace(dest)
        verify(dest, metadata)
        print("OK", name)
