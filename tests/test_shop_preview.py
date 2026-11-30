"""Regression checks for the non-approved shop preview publication gate."""
from studio.shop_preview import catalog, write_shop_preview


def _run(run_id, item="sword", version=1, status="completed", public=True, approved="未承認"):
    return {
        "run_id": run_id, "job_id": "shop-" + item + "-v" + str(version) + "-20261130",
        "title": item, "status": status, "finished_at": "2026-11-30T01:00:00+00:00",
        "assign_to": {"project": "kotama-no-bouken", "targets": ["shop:item:" + item]},
        "stages": [{"name": "cutout", "status": "done", "publishable": public,
                    "approval": approved, "best": {"image": "stages/cutout/r00_c0.png"}}],
    }


def test_only_finished_public_not_rejected(tmp_path):
    runs = tmp_path / "runs"
    for name in ("good", "private", "unfinished", "rejected"):
        path = runs / name / "stages" / "cutout"
        path.mkdir(parents=True)
        (path / "r00_c0.png").write_bytes(b"test")
    data = {"generated_at": "2026-11-30", "runs": [
        _run("good"), _run("private", public=False),
        _run("unfinished", status="running"),
        _run("rejected", approved="却下"),
        _run("missing"),
    ]}
    got = catalog(data, runs)
    assert len(got["items"]) == 1
    assert got["items"][0]["run_id"] == "good"
    assert got["items"][0]["provisional"] is True
    assert got["items"][0]["approval"] == "未承認"


def test_lowest_version_preferred_and_gallery_written(tmp_path):
    runs = tmp_path / "runs"
    for name in ("v2", "v1"):
        path = runs / name / "stages" / "cutout"
        path.mkdir(parents=True)
        (path / "r00_c0.png").write_bytes(b"test")
    data = {"runs": [_run("v2", version=2), _run("v1", version=1)]}
    out = tmp_path / "site"
    out.mkdir()
    got = write_shop_preview(data, runs, out)
    assert got["items"][0]["run_id"] == "v1"
    assert len(got["items"][0]["variants"]) == 2
    assert (out / "shop.html").exists()
    assert (out / "shop-assignments.json").exists()
