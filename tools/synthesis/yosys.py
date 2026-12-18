from simulation import vhdl
from analysis import schematic


def generate(flow, rtl=False, vhdl_netlist=False):
    if flow.language == "vhdl":
        vhdl.compile_design(flow, None)
        plugin = "ghdl"
        read = "ghdl --std=08 -P. " + flow.top
    else:
        plugin = "slang"
        # Keep user paths out of Yosys command syntax.
        names = []
        for index, source in enumerate(flow.sources):
            name = f"source{index}.sv"
            (flow.stage / name).symlink_to(source)
            names.append(name)
        read = "read_slang --top " + flow.top + " " + " ".join(names)

    name = "rtl" if rtl else "synthesis"
    commands = [read]
    if rtl:
        commands.append("prep -top " + flow.top)
    else:
        commands += ["synth -flatten -top " + flow.top, "check -assert",
                     "tee -o utilization.txt stat", "write_verilog -noattr netlist.v"]
    if vhdl_netlist:
        commands += ["write_json netlist.json", "write_vhdl -std 2008 -noattr -work mac_hdl_netlist netlist.vhd"]
    commands.append(f"show -format dot -prefix {name} {flow.top}")
    flow.run("yosys", "-Q", "-m", plugin, "-p", "; ".join(commands))
    schematic.render(flow, name)
