import numpy as np
import pytest
from studio import jobspec
from studio.allowlist import Allowlist
from studio.conditioning import controls,profile,MODELS,IP,ENC
from studio.pose_reference import render_depth
from studio.util import StudioError


def test_profile_uses_only_needed_models():
    r={"type":"quality_character","prompt":"fully clothed character",
       "conditioning":{"mode":"pose_depth","guide":{"pose":{"preset":"reach"},"camera":{"azimuth":30,"elevation":-10}}}}
    job=jobspec.normalize({"job_id":"profile-test","defaults":{"model":"obsession-illustrious-xl-v-pred-v1-1","pipeline_config":"sdxl-base-1-0-config"},"recipe":r})
    assert [s["op"] for s in job["stages"]]==["pose_reference","pose_reference","txt2img"]
    assert [c["id"] for c in controls(job["stages"][-1]["controlnet"])]==[MODELS["pose"],MODELS["depth"]]
    ids=jobspec.validate_against_allowlist(job,Allowlist.load())["models"]
    assert set(ids)=={"obsession-illustrious-xl-v-pred-v1-1","sdxl-base-1-0-config",MODELS["pose"],MODELS["depth"]}


def test_outline_and_character_reference():
    stages,params=profile({"mode":"outline","outline_image":"images:line","character_ref":"images:ref"})
    assert not stages and params["controlnet"]["preprocess"]=="canny"
    assert params["ip_adapter"]["id"]==IP and params["ip_adapter"]["image_encoder"]==ENC
    assert profile({"mode":"none"})==([], {})
    with pytest.raises(StudioError):
        profile({"mode":"depth"})
    with pytest.raises(StudioError):
        controls([{"id":"x","image":"stage:one","start":.9,"end":.2}])


def test_depth_guide_has_geometric_depth_and_changes_with_camera():
    a,meta=render_depth({"preset":"reach"},{"azimuth":0},128,192)
    b,_=render_depth({"preset":"reach"},{"azimuth":45,"elevation":15,"projection":"perspective"},128,192)
    arr=np.asarray(a)
    assert arr.min()==0 and arr.max()>0 and len(np.unique(arr))>10
    assert not np.array_equal(arr,np.asarray(b))
    assert meta["guide_type"]=="depth"
