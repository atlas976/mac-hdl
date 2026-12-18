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
        self.assertNotIn("simulation stopped by --stop-time", self.run_flow("simulate"))
        self.trace("rtl")

    def test_project_errors_point_to_the_field_and_action(self):
        self.project("vhdl")
        manifest = self.root / "hdl.json"
        original = json.loads(manifest.read_text())
        manifest.rename(self.root / "other.json")
        self.assertIn("Project Settings", self.run_flow("simulate", False))
        manifest.write_text('{\n  "top": }')
        self.assertIn("hdl.json:2:", self.run_flow("simulate", False))
        for update, expected in [
                ({"top": ""}, "Set Design Top"), ({"sources": []}, "Add Sources"),
                ({"testbench": {}}, "Set Simulation Top"),
                ({"testbench": {"top": "tb", "sources": []}}, "Add Simulation Sources"),
                ({"libraries": []}, "libraries"), ({"sources": ["gone.vhd"]}, "sources[0]"),
                ({"testbench": "tb"}, "testbench"), ({"buildDir": 1}, "buildDir")]:
            with self.subTest(update=update):
                manifest.write_text(json.dumps({**original, **update}))
                result = self.run_flow("simulate", False)
                self.assertIn(expected, result)
                self.assertNotIn("Traceback", result)

    def test_error_summary_preserves_the_cause(self):
        self.project("vhdl")
        manifest = self.root / "hdl.json"
        config = json.loads(manifest.read_text())
        def summary(action):
            manifest.write_text(json.dumps(config))
            return self.run_flow(action, False).splitlines()[-1]

        config["testbench"]["top"] = "missing_tb"
        self.assertIn("Set Simulation Top", summary("simulate"))
        config["top"] = "missing_design"
        self.assertIn("Set Design Top", summary("synth"))
        config["testbench"]["top"] = "tb"
        config["top"] = "counter"
        config["sources"].remove("widths.vhd")
        missing = summary("synth")
        for part in ["counter.vhd:4", "widths", "Add Sources"]:
            self.assertIn(part, missing)
        config["sources"].append("widths.vhd")
        tb = self.root / "tb.vhd"
        tb.write_text(tb.read_text().replace("i mod 16", "7"))
        failure = summary("post-sim")
        for part in ["tb.vhd:19", "counter mismatch", "10ns"]:
            self.assertIn(part, failure)
        self.assertIn(failure, (self.root / "build/run.log").read_text())

    def test_verilog_diagnostic_paths_and_top(self):
        self.project("verilog")
        manifest = self.root / "hdl.json"
        original = manifest.read_text()
        config = json.loads(original)
        config["top"] = "missing_design"
        config["testbench"]["top"] = "missing_bench"
        manifest.write_text(json.dumps(config))
        self.assertIn("Set Simulation Top", self.run_flow("compile", False).splitlines()[-1])
        self.assertIn("Set Design Top", self.run_flow("synth", False).splitlines()[-1])
        manifest.write_text(original)
        source = self.root / "full_adder.v"
        source.write_text("module full_adder( input );endmodule")
        for action in ("compile", "synth"):
            result = self.run_flow(action, False)
            self.assertIn("full_adder.v:1", result.splitlines()[-1])
            self.assertNotIn("../../../full_adder.v:", result)

    def test_verilog_example(self):
        self.project("verilog")
        self.run_flow("rtl")
        for action, stage in [("simulate", "rtl"), ("post-sim", "synthesis")]:
            self.run_flow(action)
            trace = (self.root / f"build/{stage}/{stage}.vcd").read_text()
            self.assertIn("cout", trace)
            self.assertIn("#80", trace)

    def test_vhdl_clock_and_commented_design_header(self):
        self.project("vhdl")
        design = self.root / "counter.vhd"
        design.write_text("-- Vivado design source\n" + design.read_text())
        bench = self.root / "tb.vhd"
        # Fail after the default limit so a regression cannot fill the disk.
        bench.write_text(bench.read_text().replace(
            "std.env.finish;", 'wait for 105 us; assert false report "missing stop time" severity failure;'))
        manifest = self.root / "hdl.json"
        config = json.loads(manifest.read_text())
        for duration, end_fs in [(None, 100_000_000_000), ("2 us", 2_000_000_000)]:
            if duration:
                config["testbench"]["stopTime"] = duration
                manifest.write_text(json.dumps(config))
                self.run_flow("check-rtl", False)
                self.run_flow("check-synthesis", False)
            for action, stage in [("simulate", "rtl"), ("post-sim", "synthesis")]:
                with self.subTest(duration=duration, stage=stage):
                    self.assertIn("simulation stopped by --stop-time", self.run_flow(action))
                    data = (self.root / f"build/{stage}/{stage}.vcd").read_text()
                    self.assertEqual(int(re.findall(r"^#(\d+)", data, re.MULTILINE)[-1]), end_fs)
        config["testbench"]["stopTime"] = "-1ns"
        manifest.write_text(json.dumps(config))
        self.assertIn("testbench.stopTime", self.run_flow("simulate", False))

    def test_sv_simulation(self):
        self.project("systemverilog")
        self.assertNotIn("simulation stopped by --stop-time", self.run_flow("simulate"))
        self.trace("rtl")

    def test_simulator_guards(self):
        self.project("vhdl")
        def guarded(action, seconds, size, message):
            result = subprocess.run([ROOT / "tools/hdl", action, "--timeout-seconds", str(seconds),
                                     "--max-waveform-mb", str(size)], cwd=self.root,
                                    capture_output=True, text=True, timeout=20)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(message, result.stderr)
            self.assertIn(message, (self.root / "build/run.log").read_text())
            self.assertFalse(list((self.root / "build").glob("tmp*")))
            self.assertFalse(list((self.root / "build").rglob("*.vcd")))

        bench = self.root / "tb.vhd"
        bench.write_text(bench.read_text().replace("after 5 ns", "after 1 ns")
                         .replace("std.env.finish;", "wait;"))
        guarded("post-sim", 10, 1, "file size limit reached (1 MB)")
        # Keep the clock running for many events between simulated nanoseconds.
        bench.write_text(bench.read_text().replace("after 1 ns", "after 1 fs"))
        guarded("simulate", 1, 500, "wall-clock timeout after 1 s")

    def test_invalid_simulator_limits(self):
        self.project("systemverilog")
        for flag in ["--timeout-seconds", "--max-waveform-mb"]:
            for value in ["0", "-1", "1.5", "NaN", "99999999999999999999999"]:
                with self.subTest(flag=flag, value=value):
                    result = subprocess.run([ROOT / "tools/hdl", "simulate", flag, value],
                                            cwd=self.root, capture_output=True, text=True)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("positive integer", result.stderr)
                    self.assertFalse((self.root / "build").exists())

    def test_sv_simulation_time(self):
        self.project("systemverilog")
        bench = self.root / "tb.sv"
        # A clock with a finite fallback keeps the regression test bounded.
        bench.write_text(bench.read_text().replace("always #5", "always #5000")
                         .replace("$finish;", '#105000000; $fatal(1, "missing stop time");'))
        manifest = self.root / "hdl.json"
        config = json.loads(manifest.read_text())
        for action, stage, duration, unit, end in [
                ("simulate", "rtl", None, "1ps", 100_000_000),
                ("post-sim", "synthesis", "2 us", "1ns", 2000)]:
            with self.subTest(stage=stage):
                if duration:
                    bench.write_text("`timescale 1ns/1ns\n" + bench.read_text().replace("#5000", "#5"))
                    config["testbench"]["stopTime"] = duration
                    manifest.write_text(json.dumps(config))
                output = self.run_flow(action)
                self.assertIn("simulation stopped by --stop-time", output)
                data = (self.root / f"build/{stage}/{stage}.vcd").read_text()
                self.assertRegex(data, r"\$timescale\s+" + unit)
                self.assertEqual(int(re.findall(r"^#(\d+)", data, re.MULTILINE)[-1]), end)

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
        self.run_flow("post-sim")
        self.assertTrue((self.root / "out/synthesis/netlist.v").exists())
        self.assertTrue((self.root / "out/synthesis/synthesis.vcd").exists())

    def test_refuse_symlinked_build(self):
        self.project("vhdl")
        (self.root / "build").symlink_to(self.root, target_is_directory=True)
        self.run_flow("clean", False)
        self.assertTrue((self.root / "hdl.json").exists())

    def test_vhdl_post_synthesis_reuses_testbench(self):
        self.project("vhdl")
        manifest = self.root / "hdl.json"
        config = json.loads(manifest.read_text())
        config.pop("netlistTestbench", None)
        manifest.write_text(json.dumps(config))
        self.run_flow("simulate")
        self.run_flow("post-sim")
        self.assertEqual(self.trace("synthesis"), self.trace("rtl"))
        stage = self.root / "build/synthesis"
        self.assertIn("Generated by Yosys", (stage / "netlist.vhd").read_text())
        self.assertIn("entity mac_hdl_netlist.counter(rtl)",
                      (stage / "netlist_wrapper.vhd").read_text())
        self.run_flow("check-synthesis")
        bench = self.root / "tb.vhd"
        bench.write_text(bench.read_text().replace("i mod 16", "7"))
        self.run_flow("check-synthesis", False)
        self.assertIn("counter mismatch", self.run_flow("post-sim", False))
        self.assertFalse((stage / "synthesis.vcd").exists())

    def typed_project(self, bench, extra_architecture=""):
        self.project("vhdl")
        (self.root / "hdl.json").write_text(json.dumps({
            "language": "vhdl", "top": "DEMO", "sources": ["demo.vhd"],
            "testbench": {"top": "tb", "sources": ["typed_tb.vhd"]}
        }))
        (self.root / "demo.vhd").write_text("""
library ieee; use ieee.std_logic_1164.all; use ieee.numeric_std.all;
entity demo is generic (N : positive := 4); port (
    b : in bit; bb : out bit;
    v : in bit_vector(2 to N+1); vv : out bit_vector(2 to N+1);
    x : in unsigned(N-1 downto 0); xx : out unsigned(N-1 downto 0);
    num : in natural range 0 to 15; nn : out natural range 0 to 15
); end entity;
architecture structure of demo is
begin bb <= b; vv <= v; xx <= x; nn <= num; end architecture;
""" + extra_architecture)
        (self.root / "typed_tb.vhd").write_text("""
library ieee; use ieee.std_logic_1164.all; use ieee.numeric_std.all;
entity tb is end;
architecture test of tb is
    signal bb : bit;
    signal vv : bit_vector(2 to 5);
    signal xx : unsigned(3 downto 0);
    signal nn : natural range 0 to 15;
begin
""" + bench + """
    process begin
        wait for 1 ns;
        assert bb = '1' and vv = "1010" and xx = 7 and nn = 10
            report "typed ports mismatch" severity failure;
        std.env.finish;
    end process;
end architecture;
""")

    def test_vhdl_post_synthesis_typed_ports_and_explicit_architecture(self):
        self.typed_project("""
    dut : entity work.demo(structure)
        port map ('1', bb, "1010", vv, to_unsigned(7, 4), xx, 10, nn);
""")
        self.run_flow("simulate")
        self.run_flow("post-sim")
        self.run_flow("clean")
        self.assertFalse((self.root / "build/synthesis/netlist.vhd").exists())

    def test_vhdl_post_synthesis_rejects_unsynthesized_architecture(self):
        self.typed_project("""
    dut : entity work.demo(structure)
        port map ('1', bb, "1010", vv, to_unsigned(7, 4), xx, 10, nn);
""", """
architecture other of demo is
begin bb <= not b; vv <= v; xx <= x; nn <= num; end architecture;
""")
        self.run_flow("simulate")
        result = self.run_flow("post-sim", False)
        self.assertIn("architecture", result.lower())
        self.assertFalse((self.root / "build/synthesis/synthesis.vcd").exists())

    def test_vhdl_post_synthesis_legacy_verilog_bench(self):
        self.project("vhdl")
        manifest = self.root / "hdl.json"
        config = json.loads(manifest.read_text())
        config["netlistTestbench"] = {"top": "tb", "sources": ["tb.sv"]}
        manifest.write_text(json.dumps(config))
        self.run_flow("post-sim")
        self.trace("synthesis")
        self.assertFalse((self.root / "build/synthesis/netlist.vhd").exists())

    def test_vhdl_post_synthesis_rejects_nondefault_generics(self):
        self.typed_project("""
    dut : entity work.demo(structure)
        generic map (invert => true)
        port map ('1', bb, "1010", vv, to_unsigned(7, 4), xx, 10, nn);
""")
        design = self.root / "demo.vhd"
        design.write_text(design.read_text()
                          .replace("N : positive := 4", "N : positive := 4; invert : boolean := false")
                          .replace("bb <= b;", "bb <= not b when invert else b;"))
        # A same-width generic override must not simulate the default behavior.
        self.assertIn("Netlist uses the default value of invert",
                      self.run_flow("post-sim", False))
        self.assertFalse((self.root / "build/synthesis/synthesis.vcd").exists())

    def test_vhdl_post_synthesis_package_in_design_file(self):
        self.project("vhdl")
        source = self.root / "counter.vhd"
        source.write_text((self.root / "widths.vhd").read_text() + "\n" + source.read_text())
        manifest = self.root / "hdl.json"
        config = json.loads(manifest.read_text())
        config["sources"] = ["counter.vhd"]
        config.pop("netlistTestbench", None)
        manifest.write_text(json.dumps(config))
        self.run_flow("post-sim")
        self.trace("synthesis")

    def test_vhdl_post_synthesis_requires_netlist_instance(self):
        self.project("vhdl")
        (self.root / "tb.vhd").write_text("""
entity tb is end;
architecture test of tb is
begin
    process begin wait for 1 ns; std.env.finish; end process;
end architecture;
""")
        result = self.run_flow("post-sim", False)
        self.assertIn("does not instantiate the synthesized design", result)
        self.assertFalse((self.root / "build/synthesis/synthesis.vcd").exists())
