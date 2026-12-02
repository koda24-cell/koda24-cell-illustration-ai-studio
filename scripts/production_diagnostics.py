"""Capture bounded numeric production diagnostics even before the first image.

Run on the Actions host, not inside the model container. stdout belongs to the
wrapped command; diagnostics go to stderr and append-only GitHub data files.
No prompt, environment dump, process command line or secret is collected.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path
from urllib import error, request


def numbers(path, keys, separator=None):
    out = {}
    try:
        for line in Path(path).read_text().splitlines():
            parts = line.split(separator) if separator else line.split()
            if len(parts) < 2:
                continue
            key = parts[0].strip().rstrip(":")
            value = parts[1].strip().split()[0]
            if key in keys and value.isdigit():
                out[key] = int(value)
    except (OSError, ValueError, IndexError):
        pass
    return out


def read_int(path):
    try:
        return int(Path(path).read_text().strip())
    except (OSError, ValueError):
        return None


def inspect_container(name):
    try:
        p = subprocess.run(["docker", "inspect", "--format", "{{json .State}}", name],
                           capture_output=True, text=True, timeout=8, check=True)
        state = json.loads(p.stdout)
        return {k: state.get(k) for k in ("Pid", "Running", "OOMKilled", "ExitCode")}
    except (OSError, subprocess.SubprocessError, ValueError):
        return {}


def sample(name):
    host = numbers("/proc/meminfo", {"MemTotal", "MemAvailable", "SwapTotal", "SwapFree"})
    vm = numbers("/proc/vmstat", {"oom_kill", "pswpin", "pswpout"})
    state = inspect_container(name)
    cg = {}
    pid = state.get("Pid")
    if isinstance(pid, int) and pid > 0:
        try:
            line = next(x for x in Path(f"/proc/{pid}/cgroup").read_text().splitlines()
                        if x.startswith("0::"))
            root = Path("/sys/fs/cgroup").resolve()
            p = (root / line[3:].lstrip("/")).resolve()
            if p.is_relative_to(root):
                for key in ("memory.current", "memory.peak", "memory.swap.current", "memory.max"):
                    cg[key] = read_int(p / key)
                cg["events"] = numbers(p / "memory.events", {"low", "high", "max", "oom", "oom_kill", "oom_group_kill"})
        except (OSError, ValueError, StopIteration):
            pass
    return {"host_kib": host, "host_vmstat": vm, "container": state, "cgroup_v2": cg}


def classify(rc, state, oom_seen=False):
    if state.get("OOMKilled") is True or oom_seen:
        return "OOM_EVIDENCE"
    if rc in (137, -9):
        return "SIGKILL_UNCONFIRMED"
    if rc in (143, -15):
        return "SIGTERM"
    return "EXIT_OK" if rc == 0 else "NONZERO_EXIT"


def publish(record, relative):
    """Unique file per checkpoint; no force push or overwrite. Never print response."""
    token = os.environ.get("STUDIO_DIAG_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if not token or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        return False
    api = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    if api != "https://api.github.com":
        return False
    body = json.dumps({"message": "production diagnostic checkpoint",
                       "branch": "studio-runs",
                       "content": base64.b64encode(json.dumps(record, separators=(",", ":")).encode()).decode()}).encode()
    url = f"{api}/repos/{repo}/contents/{relative}"
    for attempt in range(2):
        try:
            req = request.Request(url, data=body, method="PUT", headers={
                "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                "Content-Type": "application/json", "User-Agent": "illustration-studio-diagnostics",
                "X-GitHub-Api-Version": "2022-11-28"})
            with request.urlopen(req, timeout=12):
                return True
        except (OSError, error.URLError):
            if attempt == 0:
                time.sleep(2)
    return False


def run(command):
    if not command:
        return 2
    nonce = uuid.uuid4().hex[:12]
    run_id = os.environ.get("GITHUB_RUN_ID", "local")
    attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "1")
    if not run_id.isdigit():
        run_id = "local"
    if not attempt.isdigit():
        attempt = "1"
    job_key = hashlib.sha256(os.environ.get("STUDIO_DIAG_JOB", "").encode()).hexdigest()[:12]
    prefix = f"diagnostics/{run_id}/{attempt}/{job_key}-{nonce}"
    local = Path(".studio-diagnostics") / (job_key + "-" + nonce)
    local.mkdir(parents=True, exist_ok=True)
    name = "studio-diag-" + nonce
    env = os.environ.copy()
    env["STUDIO_DIAG_CONTAINER"] = name
    env.pop("STUDIO_DIAG_TOKEN", None)
    started = time.monotonic()
    seq = 0
    min_available = None
    max_cgroup = 0
    oom_seen = False
    last = {}
    def capture():
        nonlocal min_available, max_cgroup, oom_seen, last
        last = sample(name)
        avail = last["host_kib"].get("MemAvailable")
        if avail is not None:
            min_available = avail if min_available is None else min(min_available, avail)
        cg = last["cgroup_v2"]
        max_cgroup = max(max_cgroup, cg.get("memory.current") or 0, cg.get("memory.peak") or 0)
        oom_seen = oom_seen or bool(cg.get("events", {}).get("oom_kill", 0))
        return last
    def save(event, rc=None):
        nonlocal seq
        record = {"production_run_id": os.environ.get("STUDIO_DIAG_RUN_ID", ""),
                  "recovery_tier": os.environ.get("STUDIO_RECOVERY_TIER", "0"), "event": event, "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                  "elapsed_seconds": round(time.monotonic() - started, 1),
                  "sample": last, "min_host_available_kib": min_available,
                  "max_cgroup_bytes": max_cgroup, "cgroup_oom_kill_seen": oom_seen}
        if rc is not None:
            record.update(exit_code=rc, classification=classify(rc, last.get("container", {}), oom_seen))
        filename = f"{seq:04d}-{event}.json"
        seq += 1
        try:
            (local / filename).write_text(json.dumps(record, indent=2) + "\n")
            ok = publish(record, prefix + "/" + filename)
        except (OSError, ValueError):
            ok = False
        print("STUDIO_DIAGNOSTIC " + json.dumps({"path": prefix + "/" + filename,
              "published": ok, "record": record}), file=sys.stderr, flush=True)
    capture()
    save("start")
    rc = 1
    try:
        proc = subprocess.Popen(command, env=env)
        next_save = time.monotonic() + 300
        while True:
            try:
                rc = proc.wait(timeout=30)
                break
            except subprocess.TimeoutExpired:
                capture()
                if time.monotonic() >= next_save:
                    save("heartbeat")
                    next_save = time.monotonic() + 300
        capture()
        save("end", rc)
    except OSError:
        capture()
        save("launch_error", rc)
    finally:
        # The diagnostic container is unique to this invocation. Retain it until
        # inspection, then remove it. Never touch other containers.
        try:
            subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            pass
    return rc if rc >= 0 else 128 - rc


if __name__ == "__main__":
    raise SystemExit(run(sys.argv[1:]))
