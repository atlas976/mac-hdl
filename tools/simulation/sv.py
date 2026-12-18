import tempfile
from pathlib import Path


def build(flow, sources, bench, *, lint=False, run=False):
    top = bench.top if bench else flow.top
    # Verilator's Makefiles reject spaces in the build directory.
    with tempfile.TemporaryDirectory() as obj:
        mode = ["--lint-only"] if lint else ["--binary", "--trace", "-j", "2"]
        flow.run("verilator", *mode, "--Mdir", obj, "--timing", "--assert",
                 "--language", "1800-2017", "--top-module", top,
                 *sources, *(bench.sources if bench else []))
        if run:
            flow.run(Path(obj) / ("V" + top))
    if run:
        trace = flow.stage / "trace.vcd"
        if not trace.is_file():
            raise ValueError('Add $dumpfile("trace.vcd"); $dumpvars(0, tb); to the testbench')
        trace.rename(flow.stage / (flow.stage.name + ".vcd"))
