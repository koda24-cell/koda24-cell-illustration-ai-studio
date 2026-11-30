"""One-time explicitly authorized model registration draft. Only public HF metadata and small JSON configs."""
import hashlib
import re
import subprocess
import tempfile
from pathlib import Path
import requests
import yaml

from studio.allowlist import Allowlist
from studio.util import REPO_ROOT

# User authorized these five entries in chat 2026-11-30. No automatic discovery or updates.
SPECS = [
    ("controlnet-openpose-sdxl-xinsir","controlnet","xinsir/controlnet-openpose-sdxl-1.0",
     "apache-2.0", ["config.json","diffusion_pytorch_model.safetensors"]),
    ("controlnet-depth-sdxl-small","controlnet","diffusers/controlnet-depth-sdxl-1.0-small",
     "openrail++",["config.json","diffusion_pytorch_model.safetensors"]),
    ("controlnet-canny-sdxl-small","controlnet","diffusers/controlnet-canny-sdxl-1.0-small",
     "openrail++",["config.json","diffusion_pytorch_model.safetensors"]),
    ("ip-adapter-plus-sdxl-vit-h","ip_adapter","h94/IP-Adapter",
     "apache-2.0",["sdxl_models/ip-adapter-plus_sdxl_vit-h.safetensors"]),
    ("ip-adapter-vit-h-encoder","image_encoder","h94/IP-Adapter",
     "apache-2.0",["models/image_encoder/config.json","models/image_encoder/model.safetensors"]),
]
SESSION = requests.Session()
SESSION.headers["User-Agent"] = "illustration-ai-studio/conditioning-registration"
INFO = {}
def get_json(url):
    r = SESSION.get(url, timeout=60)
    r.raise_for_status()
    return r.json()

def model_info(repo, expected):
    if repo not in INFO:
        url = f"https://huggingface.co/api/models/{repo}"
        main = get_json(url)
        rev = main["sha"]
        if not re.fullmatch(r"[0-9a-f]{40}", rev):
            raise ValueError("HF revision is not a commit")
        pinned = get_json(f"{url}/revision/{rev}?blobs=true")
        if pinned["sha"] != rev:
            raise ValueError("revision mismatch")
        if pinned.get("cardData",{}).get("license") != expected:
            raise ValueError(f"license mismatch: {repo}")
        INFO[repo] = (rev,{f["rfilename"]:f for f in pinned["siblings"]})
    return INFO[repo]

def file_entry(repo,rev,meta,path):
    f = meta[path]
    if path.endswith(".safetensors"):
        lfs = f.get("lfs") or {}
        sha = lfs.get("sha256")
        size = lfs.get("size") or f.get("size")
        if not isinstance(sha,str) or not re.fullmatch(r"[0-9a-f]{64}",sha) or not isinstance(size,int) or size<=0:
            raise ValueError(f"missing official LFS SHA256/size: {repo}/{path}")
    elif path.endswith(".json"):
        with SESSION.get(f"https://huggingface.co/{repo}/resolve/{rev}/{path}",timeout=60,stream=True) as response:
            response.raise_for_status()
            with tempfile.TemporaryDirectory() as td:
                dest=Path(td)/"config.json"
                size=0
                with dest.open("wb") as out:
                    for chunk in response.iter_content(8192):
                        size+=len(chunk)
                        if size>1024*1024:
                            raise ValueError("unexpected config size")
                        out.write(chunk)
                subprocess.run(["clamscan","--no-summary",str(dest)],check=True)
                sha=hashlib.sha256(dest.read_bytes()).hexdigest()
    else:
        raise ValueError("unexpected file type")
    # Encoder folder must resolve to config.json / model.safetensors at directory root.
    return {"filename":path.rsplit("/",1)[-1],"repo_path":path,"sha256":sha,"size_bytes":size}

def main():
    file = REPO_ROOT/"allowlist/models.yaml"
    original = file.read_text()
    existing = yaml.safe_load(original)
    ids = {e["id"] for e in existing["models"]}
    rows=[]
    for mid,kind,repo,license_id,paths in SPECS:
        if mid in ids:
            raise ValueError(f"already registered: {mid}")
        rev,meta=model_info(repo,license_id)
        files=[file_entry(repo,rev,meta,p) for p in paths]
        entry={"id":mid,"kind":kind,"source":"huggingface",
               "url":f"https://huggingface.co/{repo}/tree/{rev}",
               "huggingface":{"repo":repo,"revision":rev},
               "name":repo,"base_model":"SDXL 1.0","license":{"id":license_id,
               "note":"Source model card; use restrictions and base checkpoint terms still apply."},
               "files":files,
               "added_by_user_instruction":"2026-11-30 ChatGPT: user authorized OpenPose, Depth, Canny, IP-Adapter Plus and compatible CLIP Vision encoder: そこも今回は許可するので導入して",
               "added_at":"2026-11-30"}
        if kind=="ip_adapter":
            entry["image_encoder"]="ip-adapter-vit-h-encoder"
        # materialize_dir places paths at repo_path. Backend will use the encoder subfolder.
        if kind=="image_encoder":
            entry["model_subfolder"]="models/image_encoder"
        rows.append(entry)
        print(mid,rev,sum(x["size_bytes"] for x in files),flush=True)
    # Append only, preserve comments and all previous entries.
    file.write_text(original.rstrip()+"\n"+yaml.safe_dump(rows,allow_unicode=True,sort_keys=False))
    Allowlist.load()
    Path("conditioning-model-draft.yaml").write_text(yaml.safe_dump(rows,allow_unicode=True,sort_keys=False))
if __name__=="__main__":
    main()
