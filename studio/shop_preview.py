"""Public, unapproved shop illustration catalog for temporary game previews."""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

ITEM_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")
RUN_ID = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]*$")
CUTOUT = re.compile(r"^stages/cutout/[a-zA-Z0-9_-]+\\.png$")
VERSION = re.compile(r"-v([1-9][0-9]*)-(?:20[0-9]{6})$")


def catalog(data: dict, runs_dir: Path) -> dict:
    """List only actually persisted, public, finished cutout images.

    A preview is NOT an approval, and never promotes images into game assets.
    The lowest completed variant number is temporarily selected for each item;
    later versions remain visible for manual review.
    """
    groups = {}
    for run in data.get("runs", []):
        if run.get("status") != "completed":
            continue
        assignment = run.get("assign_to") or {}
        if assignment.get("project") != "kotama-no-bouken":
            continue
        run_id = run.get("run_id", "")
        if not RUN_ID.fullmatch(run_id):
            continue
        cutout = next((s for s in run.get("stages", [])
                       if s.get("name") == "cutout"
                       and s.get("status") == "done"
                       and s.get("publishable")
                       and s.get("approval") not in ("却下", "rejected")), None)
        if not cutout:
            continue
        path = (cutout.get("best") or {}).get("image", "")
        if not CUTOUT.fullmatch(path):
            continue
        source = runs_dir / run_id / path
        if not source.is_file():
            continue
        job_id = run.get("job_id", "")
        m = VERSION.search(job_id)
        version = int(m.group(1)) if m else 999
        variant = {
            "run_id": run_id,
            "job_id": job_id,
            "title": run.get("title", ""),
            "version": version,
            "finished_at": run.get("finished_at", ""),
            "image": "runs/" + run_id + "/" + path,
            "stage": "cutout",
            "approval": cutout.get("approval", "未承認"),
            "source_url": "https://github.com/koda24-cell/koda24-cell-illustration-ai-studio/tree/studio-runs/runs/" + run_id,
        }
        for target in assignment.get("targets") or []:
            if not isinstance(target, str) or not target.startswith("shop:item:"):
                continue
            item_id = target[len("shop:item:"):]
            if ITEM_ID.fullmatch(item_id):
                groups.setdefault(item_id, []).append(variant)
    items = []
    for item_id, variants in sorted(groups.items()):
        # Stable preference: v1 before v2..., most recent finished if duplicates.
        variants.sort(key=lambda v: (v["version"], v["finished_at"], v["run_id"]))
        chosen = variants[0]
        items.append({"item_id": item_id, "image": chosen["image"],
                      "run_id": chosen["run_id"], "job_id": chosen["job_id"],
                      "approval": "未承認", "provisional": True,
                      "variants": variants})
    return {"schema": 1, "generated_at": data.get("generated_at"),
            "note": "制作済み公開画像の仮表示。正式採用・美術品質承認ではありません。",
            "items": items}


def write_shop_preview(data: dict, runs_dir: Path, out: Path) -> dict:
    result = catalog(data, runs_dir)
    (out / "shop-assignments.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    parts = []
    for item in result["items"]:
        title = html.escape(item["item_id"])
        chosen = html.escape(item["image"], quote=True)
        versions = []
        for v in item["variants"]:
            src = html.escape(v["image"], quote=True)
            run = html.escape(v["run_id"], quote=True)
            versions.append(
                '<a href="' + src + '" target="_blank" rel="noopener">'
                '<img loading="lazy" src="' + src + '" alt="候補画像">'
                '<span>v' + str(v["version"]) + ' / ' + run + '</span></a>')
        parts.append('<article class="item"><h2>' + title
                     + '</h2><img class="hero" loading="lazy" src="' + chosen
                     + '" alt="' + title + '">'
                     + '<p>仮割当・未承認 / 候補 ' + str(len(versions)) + '点</p>'
                     + '<details><summary>候補を比較する</summary><div class="versions">'
                     + "".join(versions) + '</div></details></article>')
    page = """<!doctype html><html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ショップ画像 仮割当確認 | Illustration AI Studio</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#14151a;color:#eee;font:15px/1.6 system-ui,sans-serif}
header{padding:18px 24px;background:#20222c;position:sticky;top:0;z-index:1}
a{color:#9bd6ff}h1{font-size:22px;margin:0}h2{font-size:16px;overflow-wrap:anywhere}
small,p{color:#bbb}main{padding:24px;display:grid;grid-template-columns:repeat(auto-fill,minmax(205px,1fr));gap:16px}
.item{background:#22242d;border:1px solid #454654;border-radius:12px;padding:14px;min-width:0}
.hero{display:block;width:100%;aspect-ratio:1;object-fit:contain;border-radius:8px;background:#333}
details{font-size:12px}summary{cursor:pointer}.versions{display:grid;gap:6px;margin-top:10px}
.versions a{display:flex;align-items:center;gap:10px}.versions img{width:58px;height:58px;object-fit:contain;background:#333}
.versions span{overflow-wrap:anywhere}input{padding:8px;color:#eee;background:#14151a;border:1px solid #777}
</style></head><body><header><h1>ショップ画像・仮割当一覧</h1>
<p>完成済み候補のみ表示。商用ゲームへの正式採用・品質承認ではありません。</p>
<a href="./">全制作履歴へ戻る</a>　 <small id="count"></small>
<label>　アイテム検索 <input id="search" type="search"></label></header>
<main id="items">__ITEMS__</main>
<script>
const cards=[...document.querySelectorAll(".item")];
document.getElementById("count").textContent=cards.length+"種類";
document.getElementById("search").addEventListener("input",e=>{
const q=e.target.value.toLowerCase();
cards.forEach(card=>card.hidden=!card.querySelector("h2").textContent.toLowerCase().includes(q));
});
</script></body></html>""".replace("__ITEMS__", "".join(parts))
    (out / "shop.html").write_text(page, encoding="utf-8")
    return result
