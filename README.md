# mac-hdl

VHDL-2008 and SystemVerilog simulation and generic synthesis on Apple Silicon.
The VS Code extension and the terminal use the same Python CLI.

## Setup

Use an arm64 terminal on macOS 13 or later with Xcode Command Line Tools
(`xcode-select --install`). Setup uses Homebrew if Node.js 22+ with npm or
VS Code is missing. Alternatively, install those prerequisites yourself.

```sh
./setup.sh
```

Setup verifies the SHA-256 of the OSS CAD Suite archive, installs it under
`~/.local/share/mac-hdl/20261218/`, and builds `build/mac-hdl.vsix` using
the npm lockfile. It installs VHDL LS, Surfer and mac-hdl in VS Code and
runs the CLI tests on temporary copies of both examples. It does not edit
your shell profile or VS Code settings. Re-run setup to install local changes.
Reload existing VS Code windows after installation.

## First simulation

1. Open `examples/vhdl` or `examples/systemverilog` as a folder in VS Code.
2. Select the chip icon in the Activity Bar. Choose **Simulation → Run Behavioral Simulation**.
3. In Surfer, expand `tb` and add `clk`, `reset` and `count`. Zoom to fit the trace.
4. Choose **Synthesis → Run Post-Synthesis Functional Simulation**. The second tab shows
   the synthesized counter using the same reset and clock sequence.
   Both examples check the count through wraparound.

The command palette also provides **HDL: Run Flow Action**. Save changes before
running actions. Only run trusted projects. Testbenches execute local code.

## Terminal

From the repository root, run `cd examples/vhdl`, then `../../tools/hdl simulate`.
Each command reads `hdl.json` in the current directory.

| Action | Result |
| --- | --- |
| `lint` | Analyze the design top with GHDL or Verilator |
| `compile` | Analyze and elaborate with the configured testbench if present |
| `simulate` | Run the RTL testbench and write `build/rtl/rtl.vcd` |
| `rtl` | Generate `build/rtl/rtl.svg` with Yosys and Graphviz |
| `synth` | Generate `netlist.v`, `synthesis.svg` and `utilization.txt` under `build/synthesis` |
| `post-sim` | Synthesize and simulate the optimized netlist using the project testbench, writing `build/synthesis/synthesis.vcd` |
| `check-rtl`, `check-synthesis` | Check the waveform against declared inputs |
| `clean` | Remove tracked flow outputs and the last run log |

The latest tool output is in `build/run.log`. Simulations rebuild their inputs.
Waveform checks track the manifest and listed sources. List dependencies explicitly.

## Project file

Use Project Settings to create or open `hdl.json`. Add Sources selects design
files. Add Simulation Sources selects the testbench and any simulation-only
wrappers or packages. Add Sources offers a design top if the current selection is missing or invalid.
Add Simulation Sources offers a simulation top. Set Design Top and Set Simulation Top allow changing
the selection at any time.

The picker lists declared VHDL entities or SystemVerilog modules, prioritizing
units that are not instantiated by other scanned sources. This is a source-based
suggestion; the compiler still validates the selected hierarchy. For example,

```json
{
  "language": "vhdl",
  "standard": "08",
  "top": "counter",
  "sources": ["counter.vhd", "widths.vhd"],
  "testbench": {"top": "tb", "sources": ["tb.vhd"]},
  "buildDir": "build"
}
```

Paths are relative to the project. Use a dedicated, non-hidden child directory
for outputs. GHDL resolves VHDL dependencies. Additional VHDL libraries use
`"libraries": {"common": ["common.vhd"]}`. Configure editor library mappings
separately in `vhdl_ls.toml` as in the VHDL example.

VHDL, Verilog and SystemVerilog simulations stop after 100 µs of simulated
time by default. Use **Simulation → Set Simulation Time** or set
`"stopTime": "2ms"` inside `testbench` in `hdl.json`. Use a positive integer
with `fs`, `ps`, `ns`, `us` or `ms`. The limit applies to both behavioral and
post-synthesis functional simulations, including a separate `netlistTestbench`.
**Time limit** means the waveform is available and checks scheduled beyond
the limit have not run. Use `std.env.finish` or `$finish` to end a bench earlier.

Open **Utilities → Plugin Settings** or **HDL: Plugin Settings** to change
the 60-second wall-clock timeout and 500 MB limit per simulator output file.
Use positive whole numbers. **Save Changes** applies to future simulations
across projects in this VS Code profile. **Restore Defaults** resets both limits.
The timeout excludes compilation and synthesis.

**Warning** — Higher limits can keep the CPU busy or fill the disk. The plugin
asks for confirmation when raising a limit above its default. Hitting either
limit fails the run and discards the incomplete waveform. See `build/run.log`
for the applied limits and the reason.

Terminal runs use the defaults unless you pass flags for that run, e.g.
`../../tools/hdl simulate --timeout-seconds 30 --max-waveform-mb 100`.
The same options work with `post-sim`.

For Verilog and SystemVerilog use `"language": "systemverilog"` and `"standard": "1800-2017"`.
Verilator testbenches must call `$dumpfile("trace.vcd"); $dumpvars(0, tb);`
with their own scope. VHDL tracing is automatic.

Post-synthesis functional simulation checks the generic Yosys netlist without
FPGA-specific timing delays. It reuses the configured testbench by default.
For VHDL, Yosys exports the optimized design as `netlist.vhd` and the
flow generates `netlist_wrapper.vhd` to preserve the original flat port
interface. GHDL links the synthesized design in a separate library and
runs the existing VHDL simulation sources. Explicit architecture bindings
must select the synthesized architecture. Generics use their synthesis
defaults; non-default overrides and unsupported interfaces fail explicitly.
A SystemVerilog project uses Verilator. The optional `netlistTestbench`
continues to select a separate SystemVerilog bench for either language
when needed. Remove that field to reuse the original VHDL bench.

## Limits

Yosys uses the GHDL and Slang frontends for synthesizable designs. Use
self-contained sources with ordinary identifiers and flat top-level ports.
Verilator uses mostly two-state simulation. Vendor primitives, mixed-language
elaboration, board selection, place and route and timing simulation are outside
this release. Cell counts describe generic logic. Large schematics can be slow.

## Checks

```sh
node --test tests/top-levels.test.js
python3 -m unittest discover -s tests -v
bash tests/vscode.sh --package
```

The VS Code test uses the `code` CLI and a temporary VS Code profile with
a copy of the locally installed Surfer extension.
