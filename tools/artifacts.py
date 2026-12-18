"""Publish only files produced by a successful tool run."""
import hashlib
import json


class Artifacts:
    def __init__(self, build):
        self.build = build
        self.index = build / ".mac-hdl.json"
        if self.index.is_symlink():
            raise ValueError("Invalid build index")
        self.records = json.loads(self.index.read_text()) if self.index.exists() else {}
        for folder in ("rtl", "synthesis"):
            if (build / folder).is_symlink():
                raise ValueError("Refusing symlinked output directory")

    def save(self):
        if self.records:
            self.index.write_text(json.dumps(self.records, indent=2))
        else:
            self.index.unlink(missing_ok=True)

    def remove(self, name):
        path = self.build / name
        if name in self.records:
            path.unlink(missing_ok=True)
            del self.records[name]
            self.save()
        elif path.exists() or path.is_symlink():
            raise ValueError(f"Refusing to overwrite an unmanaged file: {path}. "
                             "Choose a separate buildDir in Project Settings.")

    def publish(self, source, name, stamp):
        self.remove(name)
        path = self.build / name
        path.parent.mkdir(parents=True, exist_ok=True)
        source.replace(path)
        self.records[name] = stamp
        self.save()

    def clean(self):
        for name in ("run.log", "rtl/rtl.svg", "rtl/rtl.vcd", "synthesis/synthesis.svg",
                     "synthesis/netlist.v", "synthesis/netlist.vhd", "synthesis/netlist_wrapper.vhd",
                     "synthesis/utilization.txt", "synthesis/synthesis.vcd"):
            if name in self.records:
                self.remove(name)

    def check(self, name, stamp):
        path = self.build / name
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Missing waveform: {name}. Run the simulation to generate it.")
        if self.records.get(name) != stamp:
            raise ValueError(f"Stale waveform: {name}. Run the simulation again for the current sources.")
        print(path)


def fingerprint(paths):
    digest = hashlib.sha256()
    for path in paths:
        digest.update(str(path).encode())
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()
