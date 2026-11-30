"""Conservative statistical repair gate, not a semantic quality judgment."""
from PIL import Image
from . import evaluate as ev
from .util import StudioError
import numpy as np


def select_repair(base, candidate, mask=None, refs=None):
    base = base.convert("RGB")
    candidate = candidate.convert("RGB")
    if base.size != candidate.size:
        return base, {"decision":"keep_original","reason":"size_mismatch"}
    if mask is not None:
        if mask.size != base.size:
            raise StudioError("BAD_INPUT","repair mask size mismatch")
        mask = mask.convert("L")
        candidate = Image.composite(candidate,base,mask)
        protected = np.asarray(mask)==0
        if not np.array_equal(np.asarray(candidate)[protected],np.asarray(base)[protected]):
            raise StudioError("BAD_OUTPUT","protected pixels changed")
    # Compare the same two metrics under identical references.
    metrics = ["artifacts","composition"]
    before = ev.evaluate(base,refs,metrics=metrics)
    after = ev.evaluate(candidate,refs,metrics=metrics)
    delta = ev.compare(before,after)
    accept = all(v >= -0.0001 for v in delta["metric_delta"].values()) and bool(delta["metric_delta"])
    return (candidate if accept else base), {
        "decision":"keep_candidate" if accept else "keep_original",
        "reason":"no_statistical_regression" if accept else "statistical_regression",
        "before":before,"after":after,"comparison":delta,
        "protected_outside_mask":mask is not None,
        "limitations":"Proxy metrics only; equal scores do not prove artistic improvement or approval."}
