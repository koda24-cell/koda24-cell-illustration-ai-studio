"""Technical CPU smoke test, not a production artwork; synthetic in-memory inputs only."""
import argparse
import json
import time
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np
from studio.allowlist import Allowlist
from studio.backends.diffusers_backend import DiffusersBackend
from studio.conditioning import MODELS,IP,ENC
from studio.pose_reference import render_pose,render_depth
from studio.imageops import canny_like
from studio.util import dump_json

BASE="obsession-illustrious-xl-v-pred-v1-1"
CONFIG="sdxl-base-1-0-config"

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=["pose","depth","outline","reference","pose_depth"])
    args=parser.parse_args()
    mode=args.mode
    # Multi-control previously terminated without a report; try reduced resolution.
    size = 192 if mode == "pose_depth" else 256
    started=time.monotonic()
    result={"mode":mode,"test":f"synthetic {size}px 2-step CPU inference, no production PNG","status":"failed"}
    report=Path("conditioning-smoke.json")
    try:
        al=Allowlist.load()
        p={"model":BASE,"pipeline_config":CONFIG,"dtype":"float32","width":size,"height":size,
           "steps":2,"cfg":4.5,"seed":20261520,"scheduler":"euler",
           "prediction_type":"v_prediction","zero_terminal_snr":True,"guidance_rescale":.7,
           "prompt":"simple colored abstract shape, neutral background","negative_prompt":"text",
           "attention_slicing":mode!="reference","channels_last":True}
        fixture=Image.new("RGB",(256,256),"#dddddd")
        d=ImageDraw.Draw(fixture);d.ellipse((76,25,180,129),fill="#557799");d.rectangle((80,125,175,230),fill="#aa6633")
        inputs={}
        kinds=["pose","depth"] if mode=="pose_depth" else ([mode] if mode!="reference" else [])
        cs=[]
        for i,kind in enumerate(kinds):
            if kind=="pose":
                guide,_=render_pose({"preset":"guard"},{},size,size)
            elif kind=="depth":
                guide,_=render_depth({"preset":"guard"},{},256,256)
            else:
                guide=canny_like(fixture)
            inputs["control" if i==0 else f"control_{i}"]=guide
            cs.append({"id":MODELS[kind],"image":"stage:synthetic-fixture","scale":.6})
        if cs:
            p["controlnet"]=cs[0] if len(cs)==1 else cs
        if mode=="reference":
            p["ip_adapter"]={"id":IP,"image_encoder":ENC,"image":"stage:synthetic-fixture","scale":.5}
            inputs["ip_image"]=fixture
        backend=DiffusersBackend(al,{})
        img=backend.run("txt2img",p,inputs)
        pixels=np.asarray(img)
        assert img.size==(size,size) and np.isfinite(pixels).all() and pixels.std()>1
        result.update(status="success",size=list(img.size),pixel_std=float(pixels.std()),backend=backend.describe())
    except Exception as exc:
        result.update(error_type=type(exc).__name__,error=str(exc)[:1200])
        raise
    finally:
        result["seconds"]=round(time.monotonic()-started,2)
        dump_json(report,result)
        print(json.dumps(result,ensure_ascii=False),flush=True)

if __name__=="__main__":
    main()
