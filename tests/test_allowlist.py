import pytest
from conftest import ROOT, image_entry, write_allowlist

from studio import jobspec
from studio.allowlist import Allowlist, NotAllowed, parse_civitai_url
from studio.util import StudioError

GOOD = {"id": "test-ckpt", "kind": "checkpoint", "source": "civitai",
        "civitai": {"model_id": 1, "version_id": 2, "file_id": 3}, "filename": "a.safetensors",
        "sha256": "a" * 64, "base_model": "SD 1.5", "added_by_user_instruction": "pytest"}


def test_repository_allowlist_is_valid_and_user_instructed():
    """リポジトリの許可リストは検証を通り、全エントリにユーザー指示の記録があること（初期状態は空）。"""
    al = Allowlist.load()
    for e in list(al.models.values()) + list(al.images.values()):
        assert str(e.raw.get("added_by_user_instruction", "")).strip()


def test_valid_entry(tmp_path):
    m, i = write_allowlist(tmp_path, [GOOD])
    al = Allowlist.load(m, i)
    assert al.require_model("test-ckpt", {"checkpoint"}).id == "test-ckpt"


@pytest.mark.parametrize("patch,needle", [
    ({"sha256": ""}, "sha256"),
    ({"added_by_user_instruction": ""}, "added_by_user_instruction"),
    ({"filename": "x.ckpt"}, "pickle"),
    ({"civitai": {"model_id": 1}}, "version_id"),
    ({"kind": "magic"}, "kind"),
    ({"filename": "../evil.safetensors"}, "パス移動"),
])
def test_invalid_entries_rejected(tmp_path, patch, needle):
    m, i = write_allowlist(tmp_path, [{**GOOD, **patch}])
    with pytest.raises(StudioError) as e:
        Allowlist.load(m, i)
    assert needle in str(e.value)


def test_not_allowed(tmp_path):
    m, i = write_allowlist(tmp_path, [GOOD])
    al = Allowlist.load(m, i)
    with pytest.raises(NotAllowed):
        al.require_model("unknown")
    with pytest.raises(NotAllowed):
        al.require_model("test-ckpt", {"lora"})


def test_parse_civitai_url():
    assert parse_civitai_url("https://civitai.com/models/123/foo?modelVersionId=456") == {"model_id": 123, "version_id": 456}
    assert parse_civitai_url("https://civitai.com/api/download/models/789")["version_id"] == 789
    with pytest.raises(StudioError):
        parse_civitai_url("https://example.com/models/1")


def _job(**stage):
    return jobspec.normalize({"job_id": "t", "backend": "diffusers",
                              "stages": [{"name": "a", "op": "txt2img", "prompt": "x", **stage}]})


def test_job_rejects_unlisted_models(tmp_path):
    m, i = write_allowlist(tmp_path, [GOOD])
    al = Allowlist.load(m, i)
    jobspec.validate_against_allowlist(_job(model="test-ckpt"), al)
    with pytest.raises(NotAllowed):
        jobspec.validate_against_allowlist(_job(model="popular-model"), al)
    with pytest.raises(NotAllowed):
        jobspec.validate_against_allowlist(_job(model="test-ckpt", loras=[{"id": "x", "weight": 1}]), al)


def test_job_auto_model_picks_only_allowed(tmp_path):
    m, i = write_allowlist(tmp_path, [GOOD])
    job = _job(model="auto")
    jobspec.validate_against_allowlist(job, Allowlist.load(m, i))
    assert job["stages"][0]["model"] == "test-ckpt"
    sub = tmp_path / "empty"
    sub.mkdir()
    m2, i2 = write_allowlist(sub, [])
    with pytest.raises(NotAllowed):
        jobspec.validate_against_allowlist(_job(model="auto"), Allowlist.load(m2, i2))


def test_job_rejects_url_and_unlisted_images(tmp_path, test_images):
    m, i = write_allowlist(tmp_path, [GOOD], [image_entry("ref1", test_images["ref_vivid"])])
    al = Allowlist.load(m, i)
    ok = _job(model="test-ckpt")
    ok["evaluation"]["references"] = ["images:ref1"]
    jobspec.validate_against_allowlist(ok, al)
    for bad in ("https://example.com/a.png", "images:nope", "/etc/passwd"):
        j = _job(model="test-ckpt")
        j["evaluation"]["references"] = [bad]
        with pytest.raises(NotAllowed):
            jobspec.validate_against_allowlist(j, al)


def test_image_hash_checked(tmp_path, test_images):
    e = image_entry("ref1", test_images["ref_vivid"])
    e["sha256"] = "0" * 64
    m, i = write_allowlist(tmp_path, [], [e])
    with pytest.raises(StudioError) as ex:
        jobspec.load_allowed_image(Allowlist.load(m, i), "ref1")
    assert ex.value.code == "HASH_MISMATCH"


def test_time_budget_and_retry_limits():
    with pytest.raises(StudioError):
        jobspec.normalize({"job_id": "t", "time_budget_minutes": 400, "stages": [{"name": "a", "op": "txt2img"}]})
    with pytest.raises(StudioError):
        jobspec.normalize({"job_id": "t", "limits": {"max_error_retries": 5}, "stages": [{"name": "a", "op": "txt2img"}]})


def test_private_derivative_sources_reported(tmp_path, test_images):
    m, i = write_allowlist(tmp_path, [GOOD], [image_entry("priv", test_images["private_ref"], False)])
    j = _job(model="test-ckpt")
    j["stages"][0].update(op="img2img", init="images:priv")
    j["evaluation"]["references"] = ["images:priv"]
    v = jobspec.validate_against_allowlist(j, Allowlist.load(m, i))
    assert v["private_derivative_sources"] == ["priv"]


def test_control_dependencies_and_ip_reference_privacy(tmp_path, test_images):
    cn = {**GOOD, "id":"cn", "kind":"controlnet", "config_entry":"cfg"}
    ip = {**GOOD, "id":"ip", "kind":"ip_adapter", "image_encoder":"enc"}
    cfg = {**GOOD, "id":"cfg", "kind":"pipeline_config"}
    enc = {**GOOD, "id":"enc", "kind":"image_encoder"}
    priv = image_entry("priv", test_images["private_ref"], False, roles=("reference","control"))
    m,i = write_allowlist(tmp_path,[GOOD,cn,ip,cfg,enc],[priv])
    al = Allowlist.load(m,i)
    j = _job(model="test-ckpt",controlnet={"id":"cn","image":"images:priv"},
             ip_adapter={"id":"ip","image":"images:priv"})
    v = jobspec.validate_against_allowlist(j,al)
    assert set(v["models"]) == {"test-ckpt","cn","ip","cfg","enc"}
    assert v["private_derivative_sources"] == ["priv"]
    m,i = write_allowlist(tmp_path,[GOOD,cn,ip],[priv])
    with pytest.raises(NotAllowed):
        jobspec.validate_against_allowlist(j,Allowlist.load(m,i))


def test_vision_review_model_must_be_approved(tmp_path):
    m,i = write_allowlist(tmp_path,[GOOD])
    j = _job(model="test-ckpt")
    j["evaluation"]["vision_review"] = {"model":"smolvlm2-500m-artcraft","checks":["anatomy"]}
    with pytest.raises(NotAllowed):
        jobspec.validate_against_allowlist(j,Allowlist.load(m,i))
