"""Keep the first useful tool error while streaming the complete output."""
import os
import re
from pathlib import Path


LOCATION = re.compile(
    r"^(?P<prefix>(?:\[\d+\]\s+)?%(?:Error|Warning|Fatal)[^:]*:\s*)?"
    r"(?P<file>[^:]+?\.(?:vhdl?|svh?|vh?))(?P<position>:\d+(?::\d+)?:)", re.I)
ERROR = re.compile(r"(?:^|:)\s*(?:fatal error|error|fatal):|%(?:Error|Fatal)\b|"
                   r"\((?:assertion|report) (?:error|failure)\)|ghdl bug occurred|"
                   r"internal compiler error|segmentation fault|^make.*\*\*\*", re.I)
WARNING = re.compile(r"%Warning|(?:^|:)\s*warning:|\((?:assertion|report) warning\)", re.I)


def advice(message, simulation_top):
    text = message.lower()
    if any(s in text for s in ("cannot find entity or configuration", "not a valid top-level module",
                                "specified --top-module", "top module not found")):
        return ("Check Add Simulation Sources and Set Simulation Top." if simulation_top
                else "Check Add Sources and Set Design Top.")
    if "not found in library" in text or "cannot find resource library" in text:
        return "Add the defining file with Add Sources or check libraries in hdl.json."
    if "no declaration for" in text or "undeclared identifier" in text:
        return "Check the name, its declaration and imported packages."
    if "cannot find file containing module" in text or "unknown module" in text or "not bound" in text:
        return "Check the instance name and add the missing module or entity to the project."
    if "not allowed for synthesis" in text or "not synthesizable" in text:
        return "Check Set Design Top and keep testbench-only code in Add Simulation Sources."
    if "latch inferred" in text or "latch is inferred" in text:
        return "Check for missing assignments in combinational branches."
    if "multiple drivers" in text or "multiple conflicting drivers" in text:
        return "Check which processes or assignments drive this signal."
    if "netlist uses the default value" in text:
        return "Match the testbench generic to the value used for synthesis."
    if "assertion" in text or "%fatal" in text:
        return "Check the reported testbench condition and stimulus at the failing time."
    if "ghdl bug occurred" in text or "segmentation fault" in text or "internal compiler error" in text:
        return "The tool crashed. Check Open Logs for the failing command and tool version."
    if "cannot load module" in text or "can't load module" in text:
        return "Check the Yosys plugins in the OSS CAD Suite and run ./setup.sh again."
    return ""


class ToolDiagnostics:
    def __init__(self, directory):
        self.directory = directory
        self.error = self.warning = None

    def observe(self, line):
        # Slang resolves source symlinks relative to the temporary synthesis directory.
        match = LOCATION.match(line)
        if match:
            source = (self.directory / match['file']).resolve()
            if source.is_file():
                line = line[:match.start('file')] + os.path.relpath(source) + line[match.end('file'):]
        if not self.error and ERROR.search(line):
            self.error = line.strip()
        elif not self.warning and WARNING.search(line):
            self.warning = line.strip()
        return line

    def failure(self, command, code, simulation_top, simulating):
        tool = Path(command[0]).name
        if simulating:
            stage = "GHDL simulation" if tool == "ghdl" else "Verilator simulation"
        elif tool == "ghdl":
            stage = "GHDL synthesis" if "--synth" in command else "GHDL analysis or elaboration"
        else:
            stage = {"dot": "Graphviz schematic", "yosys": "Yosys", "verilator": "Verilator"}.get(tool, tool)
        cause = self.error
        if self.warning and cause and "exiting due to" in cause.lower() and "warning" in cause.lower():
            cause = self.warning
        if not cause:
            reason = f"signal {-code}" if code < 0 else f"exit code {code}"
            return f"{stage} failed ({reason}). See Utilities → Open Logs for the command and output."
        cause = re.sub(r"^.*?/ghdl:error:\s*|^%?error(?:-\w+)?:\s*", "", cause, flags=re.I)
        cause = re.sub(r"(:\d+:)\s*error:\s*", r"\1 ", cause, flags=re.I)
        hint = advice(cause, simulation_top)
        if len(cause) > 400:
            cause = cause[:397] + "..."
        if hint and not cause.endswith((".", "!", "?")):
            cause += "."
        return f"{stage} failed: {cause} {hint}".rstrip()
