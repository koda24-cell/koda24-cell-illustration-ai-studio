from PIL import Image, ImageDraw
import numpy as np
from studio.quality_gate import select_repair
from studio import imageops


def test_mask_protects_original_pixels():
    base = Image.new("RGB",(96,96),"white")
    ImageDraw.Draw(base).rectangle((20,20,75,75), fill="navy")
    candidate = Image.new("RGB",base.size,"red")
    mask = imageops.rect_mask(base.size,[.3,.3,.3,.3],0)
    out, report = select_repair(base,candidate,mask)
    protected = np.asarray(mask)==0
    assert np.array_equal(np.asarray(out)[protected],np.asarray(base)[protected])
    assert report["protected_outside_mask"]


def test_blank_result_rejected_and_original_restored():
    base = Image.new("RGB",(96,96),"white")
    ImageDraw.Draw(base).rectangle((20,20,75,75),fill="navy")
    out, report = select_repair(base,Image.new("RGB",base.size,"white"))
    assert report["decision"]=="keep_original"
    assert np.array_equal(np.asarray(out),np.asarray(base))


def test_size_mismatch_rejected():
    base = Image.new("RGB",(32,32),"white")
    out, report = select_repair(base,Image.new("RGB",(64,64)))
    assert out.size==base.size and report["reason"]=="size_mismatch"
