def import_sources(flow, bench, *, directory=None, extra_sources=(), sources=None):
    for name, files in flow.libraries.items():
        flow.run("ghdl", "-i", "--std=08", "--work=" + name, *files, directory=directory)
    design_sources = flow.sources if sources is None else sources
    flow.run("ghdl", "-i", "--std=08", *design_sources, *(bench.sources if bench else []),
             *extra_sources, directory=directory)


def compile_design(flow, bench):
    import_sources(flow, bench)
    flow.run("ghdl", "-m", "--std=08", "-P.", bench.top if bench else flow.top,
             simulation_top=bool(bench))


def run_bench(flow, bench, *, directory=None):
    trace = flow.stage / (flow.stage.name + ".vcd")
    flow.run("ghdl", "-r", "--std=08", "-P.", bench.top, "--assert-level=error",
             "--stop-time=" + flow.stop_time,
             "--vcd=" + str(trace), directory=directory, trace=trace)


def simulate(flow, bench):
    compile_design(flow, bench)
    run_bench(flow, bench)
