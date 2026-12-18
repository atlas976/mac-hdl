# mac-hdl implementation plan

**Status** — Generic flow implemented. The CLI and VS Code tests run locally on Apple Silicon. Manual waveform interaction and hosted CI remain unverified. Board support is deferred.

## Goal

Set up a VHDL-2008 and SystemVerilog development environment on Apple Silicon with one command, `./setup.sh`. Provide a Vivado-style Flow Navigator in VS Code. Every build action should also work from the terminal.

## Layout

```text
mac-hdl/
├── setup.sh
├── plugin/
│   ├── src/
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

- [x] Create the directory structure and central setup script.
- [x] Check macOS version and CPU architecture. Install missing dependencies and a pinned [OSS CAD Suite](https://github.com/YosysHQ/oss-cad-suite-build) darwin-arm64 release.
- [x] Detect or install VS Code and its CLI. Configure VHDL LS and [Surfer](https://marketplace.visualstudio.com/items?itemName=surfer-project.surfer).
- [x] Build and install the local extension as a VSIX once available.
- [x] Run both example projects at the end of setup. Verify repeated setup preserves user settings and reports failures in the terminal.

### 2. Shared command-line flow

- [x] Define a per-project `hdl.json` for language, standard, sources, libraries, design top, testbench top and build directory. Resolve VHDL dependency order and report missing dependencies.
- [x] Compile and simulate VHDL-2008 with GHDL and SystemVerilog with Verilator and tracing enabled. Generate waveform files and capture logs per project.
- [x] Synthesize with Yosys, loading its GHDL plugin for VHDL and the Slang frontend for SystemVerilog. Document supported subsets. Save the netlist and cell statistics.
- [x] Add Verilator linting for SystemVerilog and GHDL analysis for VHDL. Return meaningful exit codes for all commands.

### 3. VS Code Flow Navigator

- [x] Add a native Activity Bar view with collapsible groups. Invoke the shared CLI and show running, passed and failed states. Link diagnostics to source locations in the Problems panel.

| Group | Actions |
| --- | --- |
| Project Manager | Project Settings, Add Sources, Add Simulation Sources, Set Design Top, Set Simulation Top |
| Simulation | Compile, Run Behavioral Simulation, Open Simulation Waveforms |
| RTL Analysis | Run RTL Analysis, Open RTL Schematic, Run Linting |
| Synthesis | Run Synthesis, Open Synthesized Design, Report Utilization, Run Post-Synthesis Functional Simulation, Open Post-Synthesis Waveforms |
| Implementation | Select Board, Run Place & Route, Report Timing, Run Post-Implementation Simulation, Open Implementation Waveforms |
| Utilities | Clean Build, Open Logs |

### 4. Inspect results

- [x] Each simulation action runs missing or stale prerequisites and its testbench. Keep distinct traces under build/rtl and build/synthesis. Reserve build/implementation for phase 6 with stage-specific filenames.
- [x] Automatically open the new trace in Surfer beside the source in a pinned editor tab. Each Open Waveforms action reopens only its own stage. Offer to simulate if missing, flag stale results and never show an earlier trace as a new result after failure.
- [x] Verify on macOS that both Surfer tabs stay open through a rerun.
- [ ] Manually check signal selection, refresh of rendered values and zoom on the waveform canvas.
- [x] Reuse the original VHDL testbench with the Yosys VHDL netlist and generated interface wrapper. Keep the optional SystemVerilog bench for compatibility and compare observed outputs with RTL.
- [x] Render RTL and synthesized schematics with Yosys and Graphviz from the pinned suite. Show generic cell counts separately from device utilization.
- [x] Test functional netlist simulation against the behavioral examples. Verify simulator compatibility for each emitted netlist and testbench language.

### 5. Verification and documentation

- [x] Add self-checking examples for both languages. Check expected outputs, nonempty waveforms, netlists and reports. Test syntax errors and failing assertions.
- [x] Exercise the extension on an Apple Silicon Mac, including waveform viewing, diagnostic navigation and project-scoped cleanup.
- [x] Add CI for supported automated checks. Document installation, project configuration, CLI commands, GUI workflow and limitations.

### 6. Optional FPGA implementation

- [ ] Select a supported board, device, constraints format and backend before adding place and route or timing reports. Validate results on the chosen target. Generic synthesis alone cannot establish device timing or Vivado compatibility.

- [ ] Add Select Board to the sidebar in this phase. Keep board definitions, constraints and backend capabilities separate from the generic flow.
- [ ] Enable functional post-route simulation only with a routed netlist and compatible cell models. Offer timing simulation separately only with verified delay annotation and simulator support. Explain unavailable actions in the UI.

## Reviewed scope

- Start with generic VHDL-2008 and SystemVerilog designs, including functional post-synthesis simulation. Defer board selection and implementation to phase 6.
- Use native VS Code controls with Vivado-style grouping.
- Repository name is `mac-hdl`. The GitHub repository is public. Keep the README factual and concise, with commands, supported features and limitations.
