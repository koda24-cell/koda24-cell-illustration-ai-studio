from studio.recovery import eligible, params_for_tier, retryable

def test_tiers_preserve_original():
    p = dict(width=832, height=1216, attention_slicing=False, seed=11, prompt="p", steps=24, dtype="float32")
    assert params_for_tier(p, 0) == params_for_tier(p, 1) == p
    assert params_for_tier(p, 2) == {**p, "attention_slicing": True}
    assert params_for_tier(p, 3) == {**p, "attention_slicing": True, "width": 768, "height": 1152}
    assert p["width"] == 832
    assert params_for_tier(dict(width=1216, height=832), 3)["width"] == 1152

def test_eligibility_and_stop():
    job = dict(backend="diffusers", defaults={"seed": 2}, limits={"max_rounds": 1, "candidates_per_round": 1},
               stages=[{"op": "txt2img"}])
    assert eligible(job)
    assert not eligible({**job, "stages": [{"op": "img2img"}]})
    assert not eligible({**job, "defaults": {"seed": "random"}})
    assert retryable(137, "SIGKILL_UNCONFIRMED", None, False, False)
    assert retryable(1, "NONZERO_EXIT", "OOM", False, False)
    assert not retryable(137, "OOM_EVIDENCE", "HASH_MISMATCH", False, False)
    assert not retryable(137, "OOM_EVIDENCE", None, True, False)
    assert not retryable(137, "OOM_EVIDENCE", None, False, True)
    assert not retryable(1, "NONZERO_EXIT", None, False, False)
