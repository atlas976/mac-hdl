def compile_design(flow, bench):
    for name, files in flow.libraries.items():
        flow.run("ghdl", "-i", "--std=08", "--work=" + name, *files)
    flow.run("ghdl", "-i", "--std=08", *flow.sources, *(bench.sources if bench else []))
    flow.run("ghdl", "-m", "--std=08", "-P.", bench.top if bench else flow.top)


def simulate(flow, bench):
    compile_design(flow, bench)
    flow.run("ghdl", "-r", "--std=08", "-P.", bench.top,
             "--assert-level=error", "--vcd=rtl.vcd")
