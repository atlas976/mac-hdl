"""Simulate the Yosys gate-level VHDL export using the original VHDL bench."""
import json
import re
import shutil
from pathlib import Path

from simulation.vhdl import import_sources, run_bench

NETLIST_LIBRARY = "mac_hdl_netlist"


def selected_architecture(stage, top):
    # GHDL's work index records analysis order. The most recently analyzed
    # architecture is the default binding used by GHDL synthesis.
    index = (stage / "work-obj08.cf").read_text()
    matches = re.findall(r"^  architecture (\w+) of " + re.escape(top) +
                         r" .* on (\d+);$", index, re.MULTILINE | re.IGNORECASE)
    if not matches:
        raise ValueError(f"Cannot identify the synthesized architecture of {top}")
    return max(matches, key=lambda match: int(match[1]))[0]


def generic_assertions(entity):
    match = re.search(r"^  generic\s*\(\s*\n(.*?)^  \);", entity,
                      re.MULTILINE | re.DOTALL | re.IGNORECASE)
    if not match:
        if re.search(r"^\s*generic\s*\(", entity, re.MULTILINE | re.IGNORECASE):
            raise ValueError("Cannot verify synthesized generic defaults; use netlistTestbench")
        return []
    assertions = []
    for declaration in match[1].strip().split(";"):
        parsed = re.fullmatch(r"\s*([\w,\s]+):.*?:=\s*(.*?)\s*", declaration, re.DOTALL)
        if not parsed:
            raise ValueError("Cannot verify synthesized generic defaults; use netlistTestbench")
        names, default = parsed.groups()
        for name in names.split(","):
            name = name.strip()
            assertions.append(
                f'  assert {name} = ({default}) report "Netlist uses the default value of {name}" severity failure;')
    return assertions


def create_wrapper(flow, architecture):
    """Reuse GHDL's elaborated interface conversions, not its RTL logic."""
    flow.run("ghdl", "--synth", "--std=08", "-P.", "--out=vhdl", flow.top,
             capture=flow.stage / "interface.vhd")
    interface = (flow.stage / "interface.vhd").read_text()
    top = flow.top.lower()
    entity_match = re.search(r"\A.*?^entity\s+" + re.escape(top) +
                             r"\s+is\b.*?^end(?:\s+entity)?(?:\s+" + re.escape(top) +
                             r")?\s*;", interface, re.MULTILINE | re.DOTALL | re.IGNORECASE)
    arch_match = re.search(r"^architecture\s+rtl\s+of\s+" + re.escape(top) +
                           r"\s+is\s*\n(.*?)^begin\s*\n(.*?)^end\s+rtl\s*;",
                           interface, re.MULTILINE | re.DOTALL | re.IGNORECASE)
    if not entity_match or not arch_match:
        raise ValueError("Cannot adapt the GHDL netlist interface; use netlistTestbench")

    entity = entity_match[0]
    declarations, statements = arch_match.groups()
    ports = json.loads((flow.stage / "netlist.json").read_text())["modules"][top]["ports"]
    wrapper_declarations = re.findall(
        r"^\s*(?:subtype typ_wrap_\w+\s+is[^;]+;|signal wrap_\w+\s*:[^;]+;)",
        declarations, re.MULTILINE | re.IGNORECASE)
    connections, assignments = [], []
    for port, info in ports.items():
        if not re.fullmatch(r"[a-zA-Z_]\w*", port):
            raise ValueError(f"Unsupported netlist port name: {port}")
        signal = "wrap_" + port
        direction = info["direction"]
        if direction == "input":
            lhs = signal
        elif direction == "output":
            lhs = port
        else:
            raise ValueError(f"Unsupported bidirectional port: {port}; use netlistTestbench")
        bridge = re.search(r"^\s*" + re.escape(lhs) + r"\s*<=\s*[^;]+;", statements,
                           re.MULTILINE | re.IGNORECASE)
        declaration = re.search(r"\bsignal\s+" + re.escape(signal) + r"\s*:\s*([^;]+);",
                                declarations, re.IGNORECASE)
        if not bridge or not declaration:
            raise ValueError(f"Cannot adapt VHDL port {port}; use netlistTestbench")
        assignments.append(bridge[0].strip())
        # Yosys represents a one-bit vector as a scalar port.
        actual = signal
        if len(info["bits"]) == 1 and declaration[1].strip().lower() != "std_logic":
            actual += "(0)"
        connections.append(f"    {port} => {actual}")

    lines = [entity, "", "library ieee;", "use ieee.std_logic_1164.all;",
             "use ieee.numeric_std.all;", f"library {NETLIST_LIBRARY};",
             f"architecture {architecture} of {top} is"]
    lines.extend("  " + item.strip() for item in wrapper_declarations)
    lines.append("begin")
    lines.extend(generic_assertions(entity))
    lines.extend("  " + item for item in assignments)
    instance = f"  synthesized: entity {NETLIST_LIBRARY}.{top}(rtl)"
    if connections:
        lines.extend([instance + " port map (", ",\n".join(connections), "  );"])
    else:
        lines.append(instance + ";")
    lines.append(f"end architecture {architecture};")
    wrapper = flow.stage / "netlist_wrapper.vhd"
    wrapper.write_text("\n".join(lines) + "\n")
    return wrapper


def simulation_sources(flow, bench, directory):
    # GHDL's import index gives the byte offsets of complete design units,
    # including their context clauses. Mask the original DUT in temporary
    # copies so packages in the same file remain available without duplicate
    # symbols or accidental binding to the original architecture.
    sources = list(dict.fromkeys([*flow.sources, *bench.sources]))
    discovery = directory / "source_index"
    discovery.mkdir()
    flow.run("ghdl", "-i", "--std=08", *sources, directory=discovery)
    units = {}
    current = None
    for line in (discovery / "work-obj08.cf").read_text().splitlines():
        if line.startswith("file "):
            match = re.match(r'^file .*?"([^"]+)" ', line)
            if match:
                current = Path(match[1]).resolve()
                units[current] = []
        else:
            match = re.match(r"^  (.+?) at \d+\(\s*(\d+)\) \+ (\d+) on \d+;", line)
            if current is not None and match:
                units[current].append((int(match[2]) + int(match[3]), match[1].lower()))

    top = flow.top.lower()
    result = []
    removed = False
    for number, source in enumerate(sources):
        definitions = sorted(units.get(source.resolve(), []))
        data = bytearray(source.read_bytes())
        masked = 0
        for index, (offset, unit) in enumerate(definitions):
            if unit == f"entity {top}" or re.fullmatch(r"architecture \w+ of " + re.escape(top), unit):
                end = definitions[index + 1][0] if index + 1 < len(definitions) else len(data)
                data[offset:end] = bytes(byte if byte in (10, 13) else 32 for byte in data[offset:end])
                masked += 1
        if masked:
            removed = True
            # A Vivado header may leave comments even after the last unit is gone.
            if masked < len(definitions):
                filtered = directory / f"source_{number}.vhd"
                filtered.write_bytes(data)
                result.append(filtered)
        else:
            result.append(source)
    if not removed:
        raise ValueError(f"Cannot isolate the original design entity {top} from simulation sources")
    return result


def simulate(flow, bench):
    architecture = selected_architecture(flow.stage, flow.top)
    wrapper = create_wrapper(flow, architecture)
    directory = flow.stage / "netlist_sim"
    directory.mkdir()
    sources = simulation_sources(flow, bench, directory)
    if any(name.lower() == NETLIST_LIBRARY for name in flow.libraries):
        raise ValueError(f"Netlist simulation library collides with project library {NETLIST_LIBRARY}")
    netlist = directory / "mac_hdl_yosys_netlist.vhd"
    shutil.copyfile(flow.stage / "netlist.vhd", netlist)
    flow.run("ghdl", "-a", "--std=08", "--work=" + NETLIST_LIBRARY,
             netlist, directory=directory)
    import_sources(flow, None, directory=directory, extra_sources=[wrapper], sources=sources)
    print(f"Simulating synthesized {flow.top}({architecture})", flush=True)
    # The pinned macOS GHDL LLVM backend links with clang. Inspect the
    # actual linker map (which also works for paths containing spaces).
    flow.run("ghdl", "-m", "--std=08", "-P.", "-Wl,-Wl,-map,link.map",
             bench.top, directory=directory, simulation_top=True)
    link_map = (directory / "link.map").read_text()
    if not re.search(r"^\[\s*\d+\]\s+.*\bmac_hdl_yosys_netlist\.o$", link_map, re.MULTILINE):
        raise ValueError(f"The simulation bench {bench.top} does not instantiate the synthesized design "
                         f"{flow.top}. Check Set Simulation Top and the DUT binding.")
    run_bench(flow, bench, directory=directory)
