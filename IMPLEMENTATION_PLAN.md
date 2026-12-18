# mac-hdl implementation plan

**Status** — Reviewed scope recorded below. Only local Git initialization and this plan are complete.

## Goal

Set up a VHDL-2008 and SystemVerilog development environment on Apple Silicon with one command, `./setup.sh`. Provide a Vivado-style Flow Navigator in VS Code. Every build action should also work from the terminal.

## Proposed layout

```text
mac-hdl/
├── setup.sh
├── plugin/
│   ├── src/
│   │   ├── views/
│   │   ├── commands/
│   │   └── project/
│   ├── resources/
│   └── package.json
├── tools/
│   ├── install/
│   ├── simulation/
│   ├── synthesis/
│   └── analysis/
├── examples/
│   ├── vhdl/
│   └── systemverilog/
├── tests/
└── README.md
```

## Delivery phases

### 1. Bootstrap

- [ ] Create the directory structure and central setup script.
- [ ] Check macOS version and CPU architecture. Install missing dependencies and a pinned [OSS CAD Suite](https://github.com/YosysHQ/oss-cad-suite-build) darwin-arm64 release.
- [ ] Detect or install VS Code and its CLI. Configure VHDL LS and [Surfer](https://marketplace.visualstudio.com/items?itemName=surfer-project.surfer).
- [ ] Build and install the local extension as a VSIX once available.
- [ ] Run both example projects at the end of setup. Verify repeated setup preserves user settings and reports failures in the terminal.

### 2. Shared command-line flow

- [ ] Define a per-project `hdl.json` for language, standard, sources, libraries, design top, testbench top and build directory. Resolve VHDL dependency order and report missing dependencies.
- [ ] Compile and simulate VHDL-2008 with GHDL and SystemVerilog with Verilator and tracing enabled. Generate waveform files and capture logs per project.
- [ ] Synthesize with Yosys, loading its GHDL plugin for VHDL and evaluating the Slang frontend for SystemVerilog. Document supported subsets. Save the netlist and cell statistics.
- [ ] Add Verilator linting for SystemVerilog and GHDL analysis for VHDL. Return meaningful exit codes for all commands.

### 3. VS Code Flow Navigator

- [ ] Add a native Activity Bar view with collapsible groups. Invoke the shared CLI and show running, passed and failed states. Link diagnostics to source locations in the Problems panel.

| Group | Actions |
| --- | --- |
| Project Manager | Project Settings, Add Sources, Add Testbench, Set Top Module |
| Simulation | Compile, Run Behavioral Simulation, Open Waveforms |
| RTL Analysis | Run RTL Analysis, Open RTL Schematic, Run Linting |
| Synthesis | Run Synthesis, Open Synthesized Design, Report Utilization, Run Post-Synthesis Simulation, Open Synthesis Waveforms |
| Implementation | Select Board, Run Place & Route, Report Timing, Run Post-Implementation Simulation, Open Implementation Waveforms |
| Utilities | Clean Build, Open Logs |

### 4. Inspect results

- [ ] Each simulation action runs missing or stale prerequisites and its testbench. Keep distinct traces under build/rtl, build/synthesis and build/implementation with stage-specific filenames.
- [ ] Automatically open the new trace in Surfer beside the source in a pinned editor tab. Each Open Waveforms action reopens only its own stage. Offer to simulate if missing, flag stale results and never show an earlier trace as a new result after failure.
- [ ] Verify on macOS that RTL and synthesis tabs can stay open together, reruns refresh the trace, and users can add clock, reset and outputs and zoom to transitions. Repeat for each supported board.
- [ ] For VHDL designs exported as Verilog netlists, replay the same test vectors through a compatible harness and compare observed outputs with RTL.
- [ ] Render RTL and synthesized schematics with Yosys and netlistsvg. Show generic cell counts separately from device utilization.
- [ ] Test functional netlist simulation against the behavioral examples. Verify simulator compatibility for each emitted netlist and testbench language.

### 5. Verification and documentation

- [ ] Add self-checking examples for both languages. Check expected outputs, nonempty waveforms, netlists and reports. Test syntax errors and failing assertions.
- [ ] Exercise the extension on an Apple Silicon Mac, including waveform viewing, diagnostic navigation and project-scoped cleanup.
- [ ] Add CI for supported automated checks. Document installation, project configuration, CLI commands, GUI workflow and limitations.

### 6. Optional FPGA implementation

- [ ] Select a supported board, device, constraints format and backend before adding place and route or timing reports. Validate results on the chosen target. Generic synthesis alone cannot establish device timing or Vivado compatibility.

- [ ] Add Select Board to the sidebar in this phase. Keep board definitions, constraints and backend capabilities separate from the generic flow.
- [ ] Enable functional post-route simulation only with a routed netlist and compatible cell models. Offer timing simulation separately only with verified delay annotation and simulator support. Explain unavailable actions in the UI.

## Reviewed scope

- Start with generic VHDL-2008 and SystemVerilog designs, including functional post-synthesis simulation. Defer board selection and implementation to phase 6.
- Use native VS Code controls with Vivado-style grouping.
- Repository name is `mac-hdl`. The GitHub repository is public. Keep the README factual and concise, with commands, supported features and limitations.
