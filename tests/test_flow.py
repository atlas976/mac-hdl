import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Flow(unittest.TestCase):
    def project(self, language):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "design with spaces"
        shutil.copytree(ROOT / "examples" / language, self.root,
                        ignore=shutil.ignore_patterns("build"))

    def run_flow(self, action, success=True):
        result = subprocess.run([ROOT / "tools/hdl", action], cwd=self.root,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.assertEqual(result.returncode == 0, success, result.stdout[-3000:])
        return result.stdout

    def trace(self, stage):
        data = (self.root / f"build/{stage}/{stage}.vcd").read_text()
        self.assertIn("$enddefinitions", data)
        self.assertIn("count", data)
        symbol = re.search(r"\$var\s+\w+\s+4\s+(\S+)\s+count", data).group(1)
        values = [int(value, 2) for value in re.findall(
            r"^b([01]+) " + re.escape(symbol) + r"$", data, re.MULTILINE)]
        self.assertEqual(values, list(range(16)) + list(range(5)))
        return values

    def test_vhdl_simulation(self):
        self.project("vhdl")
        self.run_flow("simulate")
        self.trace("rtl")

    def test_sv_simulation(self):
        self.project("systemverilog")
        self.run_flow("simulate")
        self.trace("rtl")

    def test_netlist(self):
        for language in ("vhdl", "systemverilog"):
            with self.subTest(language=language):
                self.project(language)
                self.run_flow("simulate")
                self.run_flow("post-sim")
                self.assertEqual(self.trace("synthesis"), self.trace("rtl"))
                stage = self.root / "build/synthesis"
                self.assertIn("module counter", (stage / "netlist.v").read_text())
                self.assertIn("counter", (stage / "utilization.txt").read_text())
                self.assertIn("<svg", (stage / "synthesis.svg").read_text())

    def test_analysis(self):
        for language in ("vhdl", "systemverilog"):
            self.project(language)
            for action in ("lint", "compile", "rtl", "synth"):
                self.run_flow(action)
            self.assertIn("<svg", (self.root / "build/rtl/rtl.svg").read_text())

    def test_failed_or_stale_trace_and_cleanup(self):
        self.project("vhdl")
        self.run_flow("simulate")
        self.run_flow("check-rtl")
        tb = self.root / "tb.vhd"
        tb.write_text(tb.read_text().replace("i mod 16", "7"))
        self.run_flow("check-rtl", False)
        self.assertIn("counter mismatch", self.run_flow("simulate", False))
        self.run_flow("check-rtl", False)
        self.assertFalse((self.root / "build/rtl/rtl.vcd").exists())
        tb.write_text("invalid vhdl")
        self.assertIn("tb.vhd:", self.run_flow("compile", False))
        other = self.root / "build/rtl/notes.txt"
        other.write_text("keep")
        self.run_flow("clean")
        self.assertEqual(other.read_text(), "keep")
        self.assertFalse((self.root / "build/run.log").exists())

    def test_library_and_custom_build(self):
        self.project("vhdl")
        manifest = self.root / "hdl.json"
        config = json.loads(manifest.read_text())
        config.update(libraries={"common": ["widths.vhd"]}, sources=["counter.vhd"], buildDir="out")
        manifest.write_text(json.dumps(config))
        design = self.root / "counter.vhd"
        design.write_text(design.read_text().replace("use work.", "library common;\nuse common."))
        self.run_flow("simulate")
        self.run_flow("synth")
        self.assertTrue((self.root / "out/synthesis/netlist.v").exists())

    def test_refuse_symlinked_build(self):
        self.project("vhdl")
        (self.root / "build").symlink_to(self.root, target_is_directory=True)
        self.run_flow("clean", False)
        self.assertTrue((self.root / "hdl.json").exists())
