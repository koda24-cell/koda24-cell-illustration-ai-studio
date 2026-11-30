import numpy as np
import pytest
from studio.pose_reference import joints, project, render_pose, NEUTRAL, EDGES
from studio import recipes, jobspec
from studio.session import Session
from studio.allowlist import Allowlist
from studio.util import StudioError, load_json


def test_fixed_orthographic_turnaround_scale():
    p = joints()
    front, _, _ = project(p, azimuth=0)
    side, _, _ = project(p, azimuth=90)
    back, _, visible = project(p, azimuth=180)
    assert np.allclose(front[:,1], side[:,1])
    assert np.allclose(front[:,1], back[:,1])
    assert not visible[0] and visible[1]
    assert abs(side[2,0]-side[5,0]) < 1e-6
    assert np.allclose(front[:,0]+back[:,0],768)


def test_reach_preserves_arm_lengths():
    p = joints("reach")
    for a,b in [(2,3),(3,4),(5,6),(6,7)]:
        assert np.isclose(np.linalg.norm(p[a]-p[b]),np.linalg.norm(NEUTRAL[a]-NEUTRAL[b]))
    assert not np.allclose(p,NEUTRAL)


def test_camera_and_render():
    img, meta = render_pose({"preset":"guard"},{"azimuth":35,"elevation":-15,
                            "projection":"perspective"},256,384)
    assert img.size == (256,384) and img.getbbox()
    assert len(meta["pose_keypoints_2d"]) == 54
    with pytest.raises(StudioError):
        project(joints(), elevation=90)


def test_pose_stage_and_recipe(tmp_path):
    job = jobspec.normalize({"job_id":"pose-test","backend":"procedural","publish":False,
        "defaults":{"width":256,"height":384},
        "stages":[{"name":"pose","op":"pose_reference","pose":{"preset":"reach"}}]})
    state = Session(job,Allowlist.load(),runs_dir=tmp_path,run_id="r").run()
    assert state["status"] == "completed"
    assert (tmp_path/"r/stages/pose/best.png").exists()
    assert len(load_json(tmp_path/"r/stages/pose/pose.json")["joints_3d"]) == 18
    stages = recipes.expand({"type":"quality_character","prompt":"character",
                "controlnet":{"id":"cn"},"pose_reference":{"pose":{"preset":"reach"}}})
    assert stages[0]["op"] == "pose_reference"
    assert stages[1]["controlnet"]["image"] == "stage:pose_guide"
    with pytest.raises(StudioError):
        recipes.expand({"type":"quality_character","pose_reference":{ "pose":{"preset":"guard"}}})
