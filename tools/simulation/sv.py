import shutil
import tempfile
from pathlib import Path


def build(flow, sources, bench, *, lint=False, run=False):
    top = bench.top if bench else flow.top
    # Verilator's Makefiles reject spaces in the build directory.
    with tempfile.TemporaryDirectory() as obj:
        mode = ["--lint-only"] if lint else ["--binary", "--trace", "-j", "2"]
        if run:
            driver = Path(obj) / "simulation.cpp"
            shutil.copyfile(Path(__file__).with_name("simulation.cpp"), driver)
            mode = ["--cc", "--exe", "--build", "--trace", "-j", "2",
                    "--prefix", "VmacHdl", driver]
            if flow.stage.name == "synthesis":
                # The delay-free Yosys netlist omits timescales. Keep the bench's precision.
                mode.append("-Wno-TIMESCALEMOD")
        flow.run("verilator", *mode, "--Mdir", obj, "--timing", "--assert",
                 "--language", "1800-2017", "--top-module", top,
                 *sources, *(bench.sources if bench else []), simulation_top=bool(bench))
        if run:
            trace = flow.stage / "trace.vcd"
            flow.run(Path(obj) / "VmacHdl", str(flow.stop_fs), flow.stop_time, trace=trace)
    if run:
        if not trace.is_file():
            raise ValueError(f'No trace.vcd produced. Add $dumpfile("trace.vcd"); $dumpvars(0, {top}); '
                             'inside an initial block in the testbench.')
        trace.rename(flow.stage / (flow.stage.name + ".vcd"))
