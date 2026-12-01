"""Explicit purpose profiles; no automatic external downloads."""
import math
from .util import StudioError

MODELS = {"pose":"controlnet-openpose-sdxl-xinsir",
          "depth":"controlnet-depth-sdxl-small",
          "outline":"controlnet-canny-sdxl-small"}
IP = "ip-adapter-plus-sdxl-vit-h"
ENC = "ip-adapter-vit-h-encoder"


def controls(value):
    if not value:
        return []
    items = value if isinstance(value,list) else [value]
    if not 1 <= len(items) <= 2:
        raise StudioError("BAD_INPUT","at most two ControlNets on CPU")
    for x in items:
        if not isinstance(x,dict) or not isinstance(x.get("id"),str) or not isinstance(x.get("image"),str):
            raise StudioError("BAD_INPUT","ControlNet needs model ID and image reference")
        if x.get("preprocess") not in (None,"canny","lineart"):
            raise StudioError("BAD_INPUT","unsupported control preprocess")
        scale,start,end = (x.get("scale",.8),x.get("start",0),x.get("end",1))
        if any(not isinstance(v,(int,float)) or not math.isfinite(v) for v in (scale,start,end)) or not 0<=scale<=1.5 or not 0<=start<end<=1:
            raise StudioError("BAD_INPUT","invalid ControlNet scale or start/end")
    if len({x["id"] for x in items})!=len(items):
        raise StudioError("BAD_INPUT","duplicate ControlNet")
    return items


def profile(spec):
    if not isinstance(spec,dict):
        raise StudioError("BAD_INPUT","conditioning must be a mapping")
    mode=spec.get("mode","none")
    modes={"none":[], "pose":["pose"], "depth":["depth"], "outline":["outline"],"pose_depth":["pose","depth"]}
    if mode not in modes:
        raise StudioError("BAD_INPUT","unknown conditioning mode")
    stages=[]
    cn=[]
    guide=spec.get("guide")
    for kind in modes[mode]:
        ref=spec.get(kind+"_image")
        if not ref and guide is not None and kind in ("pose","depth"):
            name=kind+"_guide"
            stages.append({"name":name,"op":"pose_reference","guide_type":kind,
                           "pose":guide.get("pose",{}),"camera":guide.get("camera",{}),
                           **{k:guide[k] for k in ("width","height") if k in guide}})
            ref="stage:"+name
        if not ref:
            raise StudioError("BAD_INPUT",kind+" requires an approved image or geometry guide")
        c={"id":MODELS[kind],"image":ref,
           "scale":spec.get(kind+"_scale",{"pose":.8,"depth":.55,"outline":.65}[kind]),
           "start":0,"end":spec.get(kind+"_end",.85)}
        if kind=="outline" and not spec.get("outline_is_map",False):
            c["preprocess"]="canny"
        cn.append(c)
    params={}
    if cn:
        controls(cn)
        params["controlnet"]=cn[0] if len(cn)==1 else cn
    if spec.get("character_ref"):
        scale=spec.get("reference_scale",.55)
        if not isinstance(scale,(int,float)) or not math.isfinite(scale) or not 0<=scale<=1:
            raise StudioError("BAD_INPUT","invalid reference_scale")
        params["ip_adapter"]={"id":IP,"image_encoder":ENC,"image":spec["character_ref"],"scale":scale}
    return stages,params
