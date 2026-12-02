"""Run one production candidate, with at most three fresh-process memory retries.

Only explicitly seeded single-stage txt2img jobs are eligible. Preserve each
attempt's separate run ID and diagnostics. Never retry security/validation errors
or overwrite an existing candidate. Host/runner disappearance still requires an
external rerun; this supervisor cannot execute after its own host is gone.
"""
import json
import os
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from studio.recovery import retryable


def load(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}


def final_diagnostic(rid):
    records = []
    for f in Path(".studio-diagnostics").glob("*/*-end.json"):
        v = load(f)
        if v.get("production_run_id") == rid:
            records.append(v)
    return records[-1] if records else {}


def run(job, time_budget=""):
    v = load("validate.json")
    name = v.get("job_id", "")
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,79}", name):
        return 2
    requested = float(time_budget or v.get("time_budget_minutes", 30))
    budget = min(345.0, requested)
    if budget <= 0:
        return 2
    eligible = bool(v.get("host_recovery"))
    retries = min(3, max(0, int(v.get("max_error_retries", 3)))) if eligible else 0
    prefix = name + "-" + time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
    t0 = time.monotonic()
    output = ""
    rc = 1
    for tier in range(retries + 1):
        remaining = budget - (time.monotonic() - t0) / 60
        if tier and remaining < 45:
            print("STUDIO_RECOVERY stop: insufficient remaining budget", file=sys.stderr, flush=True)
            break
        rid = prefix + (f"-retry{tier}" if tier else "")
        env = dict(os.environ, STUDIO_RECOVERY_TIER=str(tier),
                   STUDIO_HOST_RECOVERY="1" if eligible else "0", STUDIO_DIAG_RUN_ID=rid)
        command = [sys.executable, "scripts/production_diagnostics.py", "bash", "scripts/in_image.sh",
                   "python", "-m", "studio", "run", job, "--run-id", rid, "--time-budget", str(max(1, remaining))]
        print("STUDIO_RECOVERY " + json.dumps({"tier": tier, "run_id": rid, "remaining_min": round(remaining, 2)}),
              file=sys.stderr, flush=True)
        p = subprocess.run(command, env=env, stdout=subprocess.PIPE, text=True)
        output, rc = p.stdout, p.returncode
        root = Path("runs-branch/runs") / rid
        state = load(root / "state.json")
        diagnosis = final_diagnostic(rid).get("classification")
        fatal = (state.get("fatal_error") or {}).get("code")
        has_image = any((root / "stages").rglob("*.png"))
        done = state.get("status") in ("completed", "time_budget_exhausted")
        if rc == 0 or tier == retries or not retryable(rc, diagnosis, fatal, has_image, done):
            break
        # The initial state/checkpoint may be absent if a process died before
        # creating it; validation already established the job is safe to retry.
        print("STUDIO_RECOVERY retry: " + json.dumps({"exit_code": rc, "diagnosis": diagnosis,
              "fatal_code": fatal, "next_tier": tier + 1}), file=sys.stderr, flush=True)
    if output:
        sys.stdout.write(output)
    return rc


if __name__ == "__main__":
    raise SystemExit(run(*sys.argv[1:]))
