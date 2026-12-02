"""Bounded recovery policy for a single, explicitly seeded text-to-image candidate."""
from __future__ import annotations

import copy


def eligible(job):
    stages = job.get("stages") or []
    if job.get("backend") != "diffusers" or len(stages) != 1 or job.get("recipe"):
        return False
    s = stages[0]
    p = {**job.get("defaults", {}), **s}
    limits = {**job.get("limits", {}), **(s.get("limits") or {})}
    return (s.get("op") == "txt2img" and limits.get("max_rounds") == 1
            and limits.get("candidates_per_round") == 1
            and isinstance(p.get("seed"), int) and not p.get("controlnet")
            and not p.get("ip_adapter") and not p.get("init"))


def params_for_tier(params, tier):
    result = copy.deepcopy(params)
    if tier not in (0, 1, 2, 3):
        raise ValueError("invalid recovery tier")
    if tier >= 2:
        result["attention_slicing"] = True
    if tier == 3:
        w, h = int(result["width"]), int(result["height"])
        if (w, h) == (832, 1216):
            result.update(width=768, height=1152)
        elif (w, h) == (1216, 832):
            result.update(width=1152, height=768)
        else:
            result.update(width=min(w, max(256, int(w * .92) // 8 * 8)),
                          height=min(h, max(256, int(h * .92) // 8 * 8)))
    return result


def retryable(rc, diagnosis, fatal_code, has_image, completed):
    if has_image or completed:
        return False
    if fatal_code not in (None, "OOM"):
        return False
    return fatal_code == "OOM" or diagnosis in ("OOM_EVIDENCE", "SIGKILL_UNCONFIRMED") or rc in (137, -9)
