"""One-off internal Actions output handoff. No network or executable archive input."""
import hashlib
import io
import json
import re
import sys
from pathlib import Path
from PIL import Image

def make_manifest(rid, artifact_id, digest, commit, blob, repo, action_run, action_sha, attempt):
    assert re.fullmatch(r"work-inline-gunner-i-20261202-[0-9A-Za-z_-]+", rid)
    assert repo == "koda24-cell/koda24-cell-illustration-ai-studio"
    assert artifact_id.isdigit() and action_run.isdigit() and attempt == "1"
    digest = digest.removeprefix("sha256:")
    assert re.fullmatch(r"[a-f0-9]{64}", digest)
    assert all(re.fullmatch(r"[a-f0-9]{40}", x) for x in (commit, blob, action_sha))
    root = Path("runs-branch/runs") / rid
    r = json.loads((root / "run.json").read_text(encoding="utf-8"))
    assert r["run_id"] == rid and r["job_id"] == "work-inline-gunner-i-20261202"
    assert r["status"] == "completed" and r["publish"] is True and r["has_private_inputs"] is False
    assert r["backend"] == "diffusers"
    assert r["stages"]["illustration"]["status"] == "done"
    entry = "stages/illustration/r00_c0.png"
    assert r["stages"]["illustration"]["best"]["image"] == entry
    url = f"https://github.com/{repo}/actions/runs/{action_run}"
    assert url in r["actions_runs"]
    path = root / entry
    assert path.is_file() and not path.is_symlink() and path.stat().st_size <= 16 * 1024 * 1024
    data = path.read_bytes()
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    assert hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() == blob
    with Image.open(io.BytesIO(data)) as im:
        assert im.format == "PNG" and im.size == (832, 1216)
        im.verify()
    with Image.open(io.BytesIO(data)) as im:
        im.load()
        mode = im.mode
    return {"schema":1,"experiment":"I","repository":repo,"origin":"same_actions_run",
            "workflow_run_id":int(action_run),"workflow_run_url":url,
            "workflow_head_sha":action_sha,"run_attempt":1,"studio_run_id":rid,
            "artifact_id":int(artifact_id),"artifact_sha256":digest,
            "artifact_name":f"run-{rid}-{action_run}","entry":entry,
            "source_commit":commit,"source_blob_sha1":blob,
            "source_path":f"runs/{rid}/{entry}","png_bytes":len(data),
            "png_sha256":hashlib.sha256(data).hexdigest(),"width":832,"height":1216,"mode":mode,
            "source_visibility":"public","private_inputs":False,
            "validation":"INTERNAL_VERIFIED_NO_RESCAN",
            "work_status":"REQUEST_ONLY_NOT_GENERATED"}

if __name__ == "__main__":
    print(json.dumps(make_manifest(*sys.argv[1:]), ensure_ascii=False, indent=2))
