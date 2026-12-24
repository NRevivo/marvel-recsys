import os
import signal
import subprocess
import sys
import time

import pytest

from recsys import compute
from recsys.compute import (
    MAX_CORES,
    THREAD_VARIABLES,
    ExperimentLock,
    run_jobs,
    write_atomically,
)


def report_limits(path):
    import torch

    values = [os.environ[v] for v in THREAD_VARIABLES]
    values += [str(torch.get_num_threads()), str(os.nice(0))]
    path.write_text(" ".join(values))


def log_times(path):
    start = time.time()
    time.sleep(0.2)
    with path.open("a") as file:
        file.write(f"{start} {time.time()}\n")


def sleep_long(path):
    path.write_text(str(os.getpid()))
    time.sleep(60)


def fail():
    raise RuntimeError("broken job")


def is_running(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def test_a_job_gets_two_threads_and_low_priority(tmp_path):
    run_jobs({"job": (report_limits, (tmp_path / "limits",))}, 1)
    *threads, priority = (tmp_path / "limits").read_text().split()
    assert MAX_CORES == 2
    assert set(threads) == {"2"}
    # 10 steps below this process, wherever it starts: CI machines may start above 0. The floor is 19.
    assert int(priority) >= min(os.nice(0) + 10, 19)


def test_jobs_never_overlap(tmp_path):
    run_jobs({f"job {i}": (log_times, (tmp_path / "times",)) for i in range(3)}, 1)
    times = [tuple(map(float, line.split())) for line in (tmp_path / "times").open()]
    assert len(times) == 3
    assert all(end <= start for (_, end), (start, _) in zip(times, times[1:], strict=False))


def test_a_job_over_its_time_limit_is_stopped(tmp_path):
    with pytest.raises(SystemExit, match="limit"):
        run_jobs({"slow": (sleep_long, (tmp_path / "pid",))}, timeout_minutes=0.1)
    assert not is_running(int((tmp_path / "pid").read_text()))


def test_a_failed_job_stops_the_rest(tmp_path):
    with pytest.raises(SystemExit, match="failed"):
        run_jobs({"bad": (fail, ()), "next": (log_times, (tmp_path / "times",))}, 1)
    assert not (tmp_path / "times").exists()


def test_a_second_experiment_cannot_start(tmp_path):
    with ExperimentLock(tmp_path / "lock"), pytest.raises(SystemExit, match="Another experiment"):
        ExperimentLock(tmp_path / "lock").__enter__()
    with ExperimentLock(tmp_path / "lock"):
        pass  # free again


def test_killing_the_script_does_not_leave_its_job_running(tmp_path):
    # What happened on 2026-12-22: the parent was killed and its workers stayed.
    code = (
        "from pathlib import Path; from recsys.compute import run_jobs;"
        "from test_compute import sleep_long;"
        f"run_jobs({{'job': (sleep_long, (Path({str(tmp_path / 'pid')!r}),))}}, 1)"
    )
    environment = {**os.environ, "PYTHONPATH": os.path.dirname(__file__)}
    script = subprocess.Popen([sys.executable, "-c", code], env=environment)
    deadline = time.time() + 30
    while not (tmp_path / "pid").exists() and time.time() < deadline:
        time.sleep(0.1)
    time.sleep(0.2)
    job = int((tmp_path / "pid").read_text())
    script.send_signal(signal.SIGKILL)
    script.wait()
    deadline = time.time() + 10
    while is_running(job) and time.time() < deadline:
        time.sleep(0.2)
    assert not is_running(job)


def test_a_half_written_file_does_not_look_finished(tmp_path):
    def interrupted(path):
        path.write_text("half")
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        write_atomically(tmp_path / "result.json", interrupted)
    assert not (tmp_path / "result.json").exists()


def burn_cpu(path):
    path.write_text(str(os.getpid()))
    while True:
        pass


def test_a_job_over_the_cpu_limit_is_stopped(tmp_path, monkeypatch):
    # One busy core against a limit of half a core, over a 2 second window.
    monkeypatch.setattr(compute, "MAX_CORES", 0.5)
    monkeypatch.setattr(compute, "HEARTBEAT_SECONDS", 2)
    monkeypatch.setattr(compute, "SAMPLE_SECONDS", 0.5)
    with pytest.raises(SystemExit, match="cores over the last minute"):
        run_jobs({"busy": (burn_cpu, (tmp_path / "pid",))}, timeout_minutes=0.5)
    assert not is_running(int((tmp_path / "pid").read_text()))


def test_memory_pressure_stops_a_job(tmp_path, monkeypatch):
    monkeypatch.setattr(compute, "memory_pressure_level", lambda: 2)
    monkeypatch.setattr(compute, "SAMPLE_SECONDS", 0.5)
    with pytest.raises(SystemExit, match="memory pressure"):
        run_jobs({"job": (sleep_long, (tmp_path / "pid",))}, timeout_minutes=0.5)
