"""Convert bounded AI requests into drafts for existing Studio/PhotoCraft jobs.

No network, model download, MCP invocation, queue write or production launch.
"""
import argparse
import copy
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,79}")
HEX = re.compile(r"#[0-9a-fA-F]{6}")
COMMON = {"schema", "request_id", "mode"}
FIELDS = {
    "illustration": COMMON | {"model", "prompt", "negative_prompt", "width", "height", "seed"},
    "photocraft_fixture": COMMON | {"color", "rect"},
}


def compile_request(plan, template=None):
    if not isinstance(plan, dict) or type(plan.get("schema")) is not int or plan["schema"] != 1:
        raise ValueError("Expected schema 1")
    mode = plan.get("mode")
    if not isinstance(mode, str) or mode not in FIELDS or set(plan) != FIELDS[mode]:
        raise ValueError("Unknown mode or fields")
    rid = plan["request_id"]
    if not isinstance(rid, str) or not ID.fullmatch(rid):
        raise ValueError("Invalid request ID")
    if mode == "illustration":
        model = plan["model"]
        if model != "obsession-illustrious-xl-v-pred-v1-1":
            raise ValueError("Initial bridge supports only the user-approved Obsession checkpoint")
        for k in ("prompt", "negative_prompt"):
            v = plan[k]
            if not isinstance(v, str) or len(v) > 4000 or any(ord(c) < 32 for c in v):
                raise ValueError("Invalid prompt")
        if not plan["prompt"].strip():
            raise ValueError("Empty prompt")
        w, h, seed = (plan[k] for k in ("width", "height", "seed"))
        if not (all(type(v) is int for v in (w, h, seed)) and 256 <= w <= 1216 and 256 <= h <= 1216 and w % 8 == h % 8 == 0 and w*h <= 1011712 and 0 <= seed < 2**32):
            raise ValueError("Unsupported size or seed")
        return {
            "job_id": rid, "title": rid, "backend": "diffusers", "publish": False,
            "time_budget_minutes": 90,
            "limits": {"max_rounds": 1, "candidates_per_round": 1, "patience": 1,
                       "target_score": 0.8, "max_error_retries": 0},
            "defaults": {"model": model, "width": w, "height": h, "steps": 20, "cfg": 7,
                         "scheduler": "euler_a", "prediction_type": "v_prediction", "zero_terminal_snr": True,
                         "guidance_rescale": 0.7, "seed": seed, "negative_prompt": plan["negative_prompt"]},
            "evaluation": {"references": [], "metrics": ["color", "composition", "artifacts"]},
            "improve": {"enabled": False},
            "stages": [{"name": "base", "op": "txt2img", "prompt": plan["prompt"], "seed": seed}],
        }

    color, rect = plan["color"], plan["rect"]
    if not isinstance(color, str) or not HEX.fullmatch(color):
        raise ValueError("Expected #RRGGBB")
    if not isinstance(rect, list) or len(rect) != 4 or not all(type(v) is int for v in rect):
        raise ValueError("Expected integer [x,y,width,height]")
    x, y, w, h = rect
    if not (0 <= x < 64 and 0 <= y < 48 and 1 <= w <= 64-x and 1 <= h <= 48-y):
        raise ValueError("Rectangle outside the 64x48 public fixture")
    job = copy.deepcopy(template)
    if not isinstance(job, dict) or job.get("engine") != "photocraft" or job.get("fixture") != "blue-square" or job.get("public_test_fixture") is not True:
        raise ValueError("Unexpected checked-in fixture")
    job.pop("quality_goal", None)
    job.pop("quality_before", None)
    edited = set()
    ops = []
    for op in job["operations"]:
        args = op["arguments"]
        command = args.get("id") if op["name"] == "command_run" else None
        if command == "layer.newAdjustmentLayer.hueSaturation":
            continue
        if command == "edit.fill":
            if command in edited:
                raise ValueError("Duplicate template command")
            args["params"] = {"color": color}
            edited.add(command)
        elif command == "select.rect":
            if command in edited:
                raise ValueError("Duplicate template command")
            args["params"] = {"x": x, "y": y, "width": w, "height": h, "ellipse": True}
            edited.add(command)
        ops.append(op)
    if edited != {"edit.fill", "select.rect"}:
        raise ValueError("Missing template command")
    job["operations"] = ops
    return job


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    args = parser.parse_args()
    raw = args.request.read_bytes()
    if len(raw) > 24000:
        raise ValueError("Request too large")
    plan = json.loads(raw)
    template = json.loads((ROOT/"jobs/artcraft/photocraft.json").read_text(encoding="utf-8"))
    job = compile_request(plan, template)
    if plan["mode"] == "illustration":
        from .allowlist import Allowlist
        from .jobspec import normalize, validate_against_allowlist
        validate_against_allowlist(normalize(job), Allowlist.load())
    out = args.out_dir.resolve()
    for forbidden in (ROOT/"jobs/queue", ROOT/"jobs/artcraft"):
        if out == forbidden.resolve() or forbidden.resolve() in out.parents:
            raise ValueError("Draft output must not be in a live queue or ArtCraft job directory")
    commit = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    encoded = (json.dumps(job, ensure_ascii=False, indent=2)+"\n").encode()
    out.mkdir(parents=True, exist_ok=False)
    (out/"job.json").write_bytes(encoded)
    receipt = {"request_sha256": hashlib.sha256(raw).hexdigest(),
               "job_sha256": hashlib.sha256(encoded).hexdigest(),
               "studio_commit": commit, "mode": plan["mode"], "approval": "NOT_APPROVED",
               "status": "DRAFT_ONLY", "execution": "NOT_RUN"}
    (out/"receipt.json").write_text(json.dumps(receipt, indent=2)+"\n", encoding="utf-8")
    print("DRAFT_ONLY: review before using the existing production workflow")


if __name__ == "__main__":
    main()
