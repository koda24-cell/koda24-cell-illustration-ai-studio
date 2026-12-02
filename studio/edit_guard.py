"""Non-destructive, model-free guard for AI-edited PNGs; never calls a model."""
import argparse
import json
import shutil
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from .imageops import side_by_side
from .util import sha256_file

MAX_PIXELS = 4_194_304
MAX_FILE = 32 * 1024 * 1024


def composite(base, edited, mask):
    """White replaces; black preserves original RGBA exactly; grey blends."""
    if base.size != edited.size or base.size != mask.size:
        raise ValueError("Canvas mismatch: align explicitly; never auto-resize")
    if mask.mode != "L":
        raise ValueError("Mask must be grayscale L")
    if base.width * base.height > MAX_PIXELS:
        raise ValueError("Canvas exceeds pixel budget")
    a, b = (np.array(im.convert("RGBA")) for im in (base, edited))
    m = np.asarray(mask)
    if not np.any(m):
        raise ValueError("Empty edit mask")
    if np.all(m > 0):
        raise ValueError("No protected pixels; use an explicit full-image edit instead")
    result = a.copy()
    result[m == 255] = b[m == 255]
    soft = (m > 0) & (m < 255)
    # Premultiplied alpha avoids importing hidden RGB into translucent edges.
    if np.any(soft):
        x, y = a[soft].astype(np.float64), b[soft].astype(np.float64)
        t = m[soft, None].astype(np.float64) / 255
        alpha = x[:, 3:4] * (1-t) + y[:, 3:4] * t
        premul = x[:, :3]*x[:, 3:4]*(1-t) + y[:, :3]*y[:, 3:4]*t
        rgb = np.divide(premul, alpha, out=np.zeros_like(premul), where=alpha>0)
        result[soft] = np.rint(np.concatenate((rgb, alpha), axis=1)).clip(0,255).astype(np.uint8)
    protected = m == 0
    changed = np.any(result != a, axis=2)
    attempted = np.any(b != a, axis=2)
    if np.any(changed & protected):
        raise RuntimeError("Protected RGBA changed")
    report = {
        "size": list(base.size),
        "protected_pixels": int(protected.sum()),
        "protected_pixels_changed": int((changed & protected).sum()),
        "candidate_changes_outside_mask": int((attempted & protected).sum()),
        "changed_pixels": int(changed.sum()),
        "soft_mask_pixels": int(soft.sum()),
        "approval": "NOT_APPROVED",
        "limitations": "Pixel preservation only. Alignment, colour profile, seams and artistic quality require review."
    }
    heat = np.zeros((*m.shape, 4), dtype=np.uint8)
    heat[changed] = (255, 170, 0, 255)
    heat[attempted & protected] = (230, 40, 90, 255)
    return Image.fromarray(result), Image.fromarray(heat), report


def read_png(path, mask=False):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_FILE:
        raise ValueError("Invalid PNG path or size")
    with Image.open(path, formats=["PNG"]) as im:
        if im.width * im.height > MAX_PIXELS or getattr(im, "n_frames", 1) != 1:
            raise ValueError("Unsupported PNG dimensions or animation")
        if im.info.get("icc_profile") or im.getexif() or im.info.get("gamma") or im.info.get("srgb") is not None:
            raise ValueError("Normalize colour space/orientation explicitly before import")
        if mask and im.mode != "L":
            raise ValueError("Mask must be grayscale L")
        if not mask and im.mode not in ("RGB", "RGBA"):
            raise ValueError("Input must be RGB or RGBA")
        im.load()
        return im.copy()


def export_bundle(paths, out, fixture=False):
    """Called only with internally generated fixture or verified allowlisted files."""
    out = Path(out)
    if out.exists():
        raise ValueError("Output already exists; use a new revision directory")
    paths = [Path(p) for p in paths]
    base, edited, mask = [read_png(p, i == 2) for i, p in enumerate(paths)]
    result, heat, report = composite(base, edited, mask)
    out.mkdir(parents=True, exist_ok=False)
    for src, name in zip(paths, ("original.png", "edited.png", "mask.png")):
        shutil.copyfile(src, out/name)
    result.save(out/"candidate.png")
    heat.save(out/"changes.png")
    side_by_side([base, edited, result, heat], ["Original", "AI edit", "Protected result", "Changes / blocked"],
                 height=min(384, base.height)).save(out/"comparison.png")
    report.update({"fixture": fixture, "publish": False,
                   "files": {p.name:sha256_file(p) for p in sorted(out.glob("*.png"))}})
    (out/"manifest.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    return report


def make_fixture(folder):
    """Original synthetic artwork; no downloaded or model-generated input."""
    base = Image.new("RGBA", (256, 256))
    d = ImageDraw.Draw(base)
    d.rounded_rectangle((33, 25, 223, 232), radius=30, fill="#24394f")
    d.ellipse((87, 40, 169, 122), fill="#efd4ae")
    d.polygon([(70, 106),(186,106),(214,220),(42,220)], fill="#3868a1")
    d.line([(70,106),(42,220),(214,220),(186,106)], fill="#17243a", width=4)
    d.ellipse((105,72,112,82),fill="#202a35")
    d.ellipse((144,72,151,82),fill="#202a35")
    d.arc((115,85,141,101),0,180,fill="#9f6150",width=2)
    edited = base.copy()
    d = ImageDraw.Draw(edited)
    d.polygon([(70,106),(186,106),(214,220),(42,220)], fill="#a4566f")
    d.line([(70,106),(42,220),(214,220),(186,106)], fill="#43243a", width=4)
    # Simulate an unwanted face change by a generative editor.
    d.ellipse((99,63,121,86),fill="#a4dfff")
    mask = Image.new("L",base.size)
    ImageDraw.Draw(mask).polygon([(69,106),(187,106),(215,220),(41,220)],fill=255)
    paths = [folder/n for n in ("base.png","edit.png","mask.png")]
    for image, path in zip((base,edited,mask),paths):
        image.save(path)
    return paths


def allowed_paths(ids, staging):
    """Only registered public PNGs; no automatic allowlist edits or decrypt."""
    from .allowlist import Allowlist
    from .scan import clamscan
    from .util import REPO_ROOT
    al = Allowlist.load()
    paths = []
    for i, (image_id, role) in enumerate(zip(ids, ("init","init","mask"))):
        e = al.require_image(image_id, role)
        if not e.public_ok or not e.raw.get("path"):
            raise ValueError("Private or encrypted input not supported by this entry")
        p = REPO_ROOT / e.raw["path"]
        if p.is_symlink() or REPO_ROOT.resolve() not in p.resolve().parents or not p.is_file() or p.stat().st_size > MAX_FILE:
            raise ValueError("Invalid registered image file")
        dest = staging / f"input-{i}.png"
        shutil.copyfile(p,dest)
        if sha256_file(dest) != e.raw["sha256"].lower():
            raise ValueError("Allowlisted input hash mismatch")
        paths.append(dest)
    result = clamscan(paths)
    if result["status"] != "SAFETY_CHECK_OK":
        raise ValueError("BLOCKED_UNSCANNED")
    return paths, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--fixture", action="store_true")
    source.add_argument("--image-ids", nargs=3, metavar=("ORIGINAL","EDITED","MASK"))
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        staging = Path(tmp)
        if args.fixture:
            report = export_bundle(make_fixture(staging), args.output, fixture=True)
        else:
            paths, scan = allowed_paths(args.image_ids, staging)
            # Scan before publishing any outputs from the quarantine directory.
            from .scan import clamscan
            quarantine = staging/"output"
            report = export_bundle(paths, quarantine)
            report["input_scan"] = scan
            report["output_scan"] = clamscan(list(quarantine.glob("*.png")))
            if report["output_scan"]["status"] != "SAFETY_CHECK_OK":
                raise ValueError("BLOCKED_UNSCANNED")
            (quarantine/"manifest.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
            shutil.copytree(quarantine,args.output)
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__ == "__main__":
    main()
