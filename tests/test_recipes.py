import pytest

from studio import jobspec, recipes
from studio.util import StudioError


@pytest.mark.parametrize("r", [
    {"type": "character_standing", "prompt": "girl", "hires_scale": 1.5},
    {"type": "expression_variants", "prompt": "girl", "expressions": ["smile", "angry"]},
    {"type": "outfit_variants", "prompt": "girl", "outfits": ["armor"]},
    {"type": "pose_variants", "prompt": "girl", "poses": [{"prompt": "sitting"}]},
    {"type": "turnaround", "prompt": "girl"},
    {"type": "lineart", "prompt": "girl"},
    {"type": "colorize", "prompt": "girl", "lineart": "images:la"},
    {"type": "background", "prompt": "forest"},
    {"type": "event_still", "prompt": "battle"},
    {"type": "replace_background", "image": "images:x", "background_prompt": "beach"},
])
def test_recipes_expand_to_valid_jobs(r):
    stages = recipes.expand(r)
    assert stages
    jobspec.normalize({"job_id": "t", "recipe": r})


def test_unknown_recipe():
    with pytest.raises(StudioError):
        recipes.expand({"type": "nope"})


def test_pose_without_controlnet_falls_back_to_img2img():
    st = recipes.expand({"type": "pose_variants", "prompt": "g", "poses": [{"prompt": "run"}]})
    assert st[-1]["op"] == "img2img"
    st = recipes.expand({"type": "pose_variants", "prompt": "g", "controlnet": {"id": "cn"},
                         "poses": [{"prompt": "run", "control_image": "images:p"}]})
    assert st[-1]["op"] == "txt2img" and st[-1]["controlnet"]["image"] == "images:p"


def test_templates_are_structurally_valid():
    from conftest import ROOT
    files = sorted((ROOT / "jobs" / "templates").glob("*.yaml"))
    assert len(files) >= 10
    for f in files:
        jobspec.load_job(f)


def test_quality_character_preserves_order_and_explicit_mask():
    r = {"type": "quality_character", "prompt": "fully clothed character",
         "controlnet": {"id": "cn"}, "control_image": "images:pose",
         "ip_adapter": {"id": "ip", "image_encoder": "enc"},
         "character_ref": "images:face",
         "repairs": [{"mask": {"rect": [0.2, 0.1, 0.3, 0.2]}, "prompt": "clear face"}],
         "polish": True, "hires_scale": 1.25, "transparent": True}
    st = recipes.expand(r)
    assert [s["op"] for s in st] == ["txt2img", "inpaint", "img2img", "hires_upscale", "remove_bg"]
    assert st[0]["controlnet"]["image"] == "images:pose"
    assert st[0]["ip_adapter"]["image"] == "images:face"
    assert st[1]["init"] == "stage:base"
    assert st[2]["init"] == "stage:repair_0"
    assert st[-1]["init"] == "stage:hires"
    jobspec.normalize({"job_id": "quality-test", "recipe": r})


def test_quality_character_no_unrequested_repair():
    st = recipes.expand({"type": "quality_character", "prompt": "character"})
    assert len(st) == 1 and st[0]["op"] == "txt2img"
    with pytest.raises(StudioError):
        recipes.expand({"type": "quality_character", "repairs": [{"prompt": "face"}]})
    with pytest.raises(StudioError):
        recipes.expand({"type": "quality_character", "controlnet": {"id": "cn"}})


def test_guarded_repairs_chain():
    st = recipes.expand({"type":"quality_character","guard_repairs":True,"repairs":[{"mask":{"rect":[.2,.2,.3,.3]},"prompt":"repair"}],"polish":True,"transparent":True})
    assert [x["op"] for x in st]==["txt2img","inpaint","quality_select","img2img","quality_select","remove_bg"]
    assert st[3]["init"]=="stage:gate_repair_0" and st[-1]["init"]=="stage:gate_polish"
