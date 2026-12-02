from PIL import Image
import numpy as np
import pytest
from studio.edit_guard import composite, export_bundle, make_fixture, read_png
from studio.util import sha256_file


def test_exact_rgba_and_blocked_changes():
    a=Image.new("RGBA",(3,1),(24,81,99,0))
    b=Image.new("RGBA",a.size,(255,0,0,255))
    mask=Image.new("L",a.size)
    mask.putdata([0,255,128])
    out,heat,report=composite(a,b,mask)
    assert out.getpixel((0,0)) == (24,81,99,0)
    assert out.getpixel((1,0)) == (255,0,0,255)
    assert out.getpixel((2,0)) == (255,0,0,128)
    assert report["protected_pixels_changed"] == 0
    assert report["candidate_changes_outside_mask"] == 1
    assert heat.getpixel((0,0)) == (230,40,90,255)


def test_fail_closed():
    a=Image.new("RGBA",(3,1))
    for m in (Image.new("L",a.size,0),Image.new("L",a.size,255),
              Image.new("RGB",a.size),Image.new("L",(4,1))):
        with pytest.raises(ValueError):
            composite(a,a,m)
    with pytest.raises(ValueError):
        composite(a,Image.new("RGBA",(4,1)),Image.new("L",a.size))


def test_bundle_keeps_inputs_and_revision(tmp_path):
    paths=make_fixture(tmp_path)
    hashes=[sha256_file(p) for p in paths]
    out=tmp_path/"review"
    report=export_bundle(paths,out,fixture=True)
    assert report["protected_pixels_changed"] == 0
    assert report["candidate_changes_outside_mask"] > 0
    assert report["changed_pixels"] > 0
    assert report["approval"] == "NOT_APPROVED"
    assert [sha256_file(p) for p in paths] == hashes
    assert [sha256_file(out/n) for n in ("original.png","edited.png","mask.png")] == hashes
    assert report["files"]["candidate.png"] == sha256_file(out/"candidate.png")
    with pytest.raises(ValueError):
        export_bundle(paths,out,fixture=True)


def test_no_auto_registration(tmp_path, monkeypatch):
    from studio import allowlist
    from studio.edit_guard import allowed_paths
    from types import SimpleNamespace
    from unittest.mock import Mock
    al=Mock()
    al.require_image.return_value=SimpleNamespace(public_ok=False,raw={})
    monkeypatch.setattr(allowlist.Allowlist,"load",lambda:al)
    with pytest.raises(ValueError,match="Private"):
        allowed_paths(["a","b","c"],tmp_path)
