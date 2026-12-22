"""Run heavy work without taking over the computer: one job at a time, at most 2 cores.

Why (2026-12-22): experiments were launched side by side in several scripts, up to 11 training
processes at once on a laptop with 6 fast cores. It overheated, and every run was 2-4 times
slower than alone. The rules below are enforced here so no script can repeat that:

- One heavy script at a time: `ExperimentLock` (a file lock the system frees if we die).
- One job at a time: `run_jobs` is a loop, there is no "number of workers" option.
- At most MAX_CORES threads. NumPy's BLAS reads its limit once, when it is first imported, so
  each job runs in a fresh child process that gets the limits before importing anything.
- Low priority (`nice`), so the apps in use always go first.
- CPU and memory are measured while a job runs (`ResourceGuard`): the job is stopped if it uses
  more than MAX_CORES over a minute or if macOS reports memory pressure.
- A time limit per job: a job that exceeds it is stopped and the script ends with an error.
- No orphans: if the parent dies, the child notices within seconds and exits.
Finished jobs are saved by the job itself (`write_atomically`), so rerunning the same command
continues with the unfinished ones.
"""

import fcntl
import multiprocessing
import os
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path

MAX_CORES = 2
THREAD_VARIABLES = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "POLARS_MAX_THREADS",
)
HEARTBEAT_SECONDS = 60  # one progress line, and the window the CPU limit is averaged over
SAMPLE_SECONDS = 5
NORMAL_PRESSURE = 1  # macOS levels: 1 normal, 2 warning, 4 critical


class ExperimentLock:
    """Only one heavy script may run at a time; a second one stops with a clear message."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def __enter__(self) -> "ExperimentLock":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._file = self.path.open("a+")
        try:
            fcntl.flock(self._file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self._file.seek(0)
            owner = self._file.read().strip()
            self._file.close()
            raise SystemExit(f"Another experiment is running ({owner}). Wait or stop it.") from None
        self._file.truncate(0)
        self._file.write(f"process {os.getpid()}")
        self._file.flush()
        return self

    def __exit__(self, *_: object) -> None:
        self._file.close()


class ResourceGuard:
    """Measures one process from outside; `check` says what is wrong, or None."""

    def __init__(self, pid: int) -> None:
        self.pid = pid
        self.samples = [(time.monotonic(), 0.0)]  # (time, CPU seconds used so far)
        self.start = self.samples[0][0]
        self.peak_cores = self.peak_memory = 0.0
        self.pressure_samples = 0

    def check(self) -> str | None:
        usage = _cpu_seconds_and_memory(self.pid)
        if usage is None:  # just ended
            return None
        now = time.monotonic()
        self.samples.append((now, usage[0]))
        self.peak_memory = max(self.peak_memory, usage[1])
        # Two samples in a row, so a moment of pressure from another app does not stop the job.
        self.pressure_samples = (
            self.pressure_samples + 1 if memory_pressure_level() > NORMAL_PRESSURE else 0
        )
        if self.pressure_samples >= 2:
            return "macOS reports memory pressure"
        while now - self.samples[1][0] >= HEARTBEAT_SECONDS:
            self.samples.pop(0)
        before = self.samples[0]
        if now - before[0] >= HEARTBEAT_SECONDS:
            cores = (usage[0] - before[1]) / (now - before[0])
            self.peak_cores = max(self.peak_cores, cores)
            if cores > MAX_CORES + 0.1:  # 0.1: resolution of the measurement
                return f"used {cores:.1f} cores over the last minute, limit {MAX_CORES}"
        return None

    def summary(self) -> str:
        now, cpu = self.samples[-1]
        average = cpu / max(now - self.start, 1e-9)
        return (
            f"{average:.2f} cores on average, busiest minute {self.peak_cores:.2f}, "
            f"peak memory {self.peak_memory:.1f} GB"
        )


def _cpu_seconds_and_memory(pid: int) -> tuple[float, float] | None:
    output = subprocess.run(
        ["ps", "-o", "time=,rss=", "-p", str(pid)], capture_output=True, text=True
    ).stdout.split()
    if len(output) != 2:
        return None
    days, _, clock = output[0].rpartition("-")
    seconds = 0.0
    for part in clock.split(":"):  # [hours:]minutes:seconds
        seconds = 60 * seconds + float(part)
    return seconds + 86400 * int(days or 0), int(output[1]) / 1e6


def memory_pressure_level() -> int:
    """macOS only; other systems have no such number and count as normal."""
    try:
        output = subprocess.run(
            ["sysctl", "-n", "kern.memorystatus_vm_pressure_level"], capture_output=True, text=True
        ).stdout.strip()
    except FileNotFoundError:
        return NORMAL_PRESSURE
    return int(output) if output.isdigit() else NORMAL_PRESSURE


def run_jobs(jobs: dict[str, tuple[Callable, tuple]], timeout_minutes: float) -> None:
    """Run name -> (function, arguments) one after the other, each in its own limited process.

    Stops at the first job that fails or runs out of time: what finished before it is saved.
    """
    context = multiprocessing.get_context("spawn")
    durations: list[float] = []
    for number, (name, (function, arguments)) in enumerate(jobs.items(), start=1):
        left = len(jobs) - number + 1
        estimate = f", about {left * _mean(durations) / 60:.0f} min left" if durations else ""
        _log(f"[{number}/{len(jobs)}] {name}: started{estimate}")
        start = time.monotonic()
        process = context.Process(
            target=_limited, args=(os.getpid(), function, arguments), daemon=True
        )
        previous = {v: os.environ.get(v) for v in THREAD_VARIABLES}
        os.environ.update(dict.fromkeys(THREAD_VARIABLES, str(MAX_CORES)))
        try:
            process.start()  # the child inherits the limits before it imports NumPy
        finally:
            _restore(previous)
        try:
            _wait(process, name, start, timeout_minutes)
        finally:
            _stop(process)
        durations.append(time.monotonic() - start)
        _log(f"[{number}/{len(jobs)}] {name}: finished in {durations[-1]:.0f} s")


def _wait(process, name: str, start: float, timeout_minutes: float) -> None:
    deadline = start + 60 * timeout_minutes
    next_message = start + HEARTBEAT_SECONDS
    guard = ResourceGuard(process.pid)
    while process.is_alive():
        process.join(min(SAMPLE_SECONDS, max(0.0, deadline - time.monotonic())))
        if not process.is_alive():
            break
        if time.monotonic() >= deadline:
            raise SystemExit(f"{name}: stopped after the {timeout_minutes:g} minute limit")
        if problem := guard.check():
            raise SystemExit(f"{name}: stopped, {problem}; finished jobs are saved")
        if time.monotonic() >= next_message:
            next_message += HEARTBEAT_SECONDS
            _log(f"    {name}: {time.monotonic() - start:.0f} s, {guard.summary()}")
    _log(f"    {name}: {guard.summary()}")
    if process.exitcode != 0:
        raise SystemExit(f"{name}: failed (exit code {process.exitcode}); finished jobs are saved")


def _stop(process) -> None:
    if process.is_alive():
        process.terminate()
        process.join(5)
    if process.is_alive():
        process.kill()
        process.join()


def _limited(parent: int, function: Callable, arguments: tuple) -> None:
    """Child process: lower priority, cap PyTorch, watch the parent, then do the job."""
    os.nice(10)
    threading.Thread(target=_exit_with_parent, args=(parent,), daemon=True).start()
    import torch

    torch.set_num_threads(MAX_CORES)
    torch.set_num_interop_threads(1)
    message = function(*arguments)
    if message:
        _log(f"    {message}")


def _exit_with_parent(parent: int) -> None:
    while os.getppid() == parent:
        time.sleep(2)
    os._exit(1)


def write_atomically(path: Path, write: Callable[[Path], object]) -> None:
    """Write to a temporary name, then rename: a stopped job never leaves half a file that a
    later run would take for a finished one."""
    temporary = path.with_name(f"unfinished_{path.name}")
    write(temporary)
    temporary.replace(path)


def _restore(previous: dict[str, str | None]) -> None:
    for variable, value in previous.items():
        if value is None:
            os.environ.pop(variable, None)
        else:
            os.environ[variable] = value


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def _log(message: str) -> None:
    print(f"{time.strftime('%H:%M:%S')} {message}", flush=True)
