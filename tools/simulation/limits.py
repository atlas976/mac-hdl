"""Limits shared by behavioral and netlist simulations."""
import argparse
import contextlib
from dataclasses import dataclass
import os
import re
import resource
import signal


UNITS_FS = {"fs": 1, "ps": 10**3, "ns": 10**6, "us": 10**9, "ms": 10**12}


def positive_integer(value):
    if not re.fullmatch(r"[1-9][0-9]{0,9}", value) or int(value) > 2**31 - 1:
        raise argparse.ArgumentTypeError("Expected a positive integer up to 2147483647")
    return int(value)


def stop_time(config):
    bench = config.get("testbench", {})
    if not isinstance(bench, dict):
        raise ValueError("hdl.json testbench must be an object with top and sources.")
    value = bench.get("stopTime", "100us")
    if not isinstance(value, str) or not re.fullmatch(r"[1-9][0-9]*\s*(fs|ps|ns|us|ms)", value.strip(), re.I):
        raise ValueError("Expected a positive testbench.stopTime such as 2us or 500ns")
    duration = "".join(value.lower().split())
    fs = int(duration[:-2]) * UNITS_FS[duration[-2:]]
    if fs >= 2**63:
        raise ValueError("testbench.stopTime exceeds the simulator time range")
    return duration, fs


@dataclass(frozen=True)
class SimulationLimits:
    timeout_seconds: int = 60
    max_waveform_mb: int = 500

    @property
    def max_bytes(self):
        return self.max_waveform_mb * 1_000_000

    def limit_files(self):
        # Executed only in the simulator child. A kernel limit also covers burst writes.
        _, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
        cap = self.max_bytes if hard == resource.RLIM_INFINITY else min(self.max_bytes, hard)
        resource.setrlimit(resource.RLIMIT_FSIZE, (cap, cap))
        signal.signal(signal.SIGXFSZ, signal.SIG_DFL)

    @contextlib.contextmanager
    def supervise(self, process, trace):
        def timeout(*_):
            raise ValueError(f"Simulation wall-clock timeout after {self.timeout_seconds} s. "
                             "Check for loops without waits or shorten Set Simulation Time.")

        # The CLI streams a potentially silent simulator's output on its main thread.
        previous = signal.signal(signal.SIGALRM, timeout)
        try:
            signal.setitimer(signal.ITIMER_REAL, self.timeout_seconds)
            yield
            code = process.wait()
            if code == -signal.SIGXFSZ or (trace.is_file() and trace.stat().st_size >= self.max_bytes):
                raise ValueError(f"Simulation file size limit reached ({self.max_waveform_mb} MB). "
                                 "Shorten the simulation or review Plugin Settings.")
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous)
            # Include the linked testbench launched by GHDL on timeout or cancellation.
            if process.returncode is None:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)
