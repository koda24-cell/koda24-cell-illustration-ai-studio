"""Original, model-free 3D joint projection. Not an anatomy or pose-estimation model."""
from __future__ import annotations

import math
import numpy as np
from PIL import Image, ImageDraw
from .util import StudioError

# COCO/OpenPose body-18 order. Units: meters, Z up, character faces -Y.
JOINTS = ("nose", "neck", "r_shoulder", "r_elbow", "r_wrist", "l_shoulder",
          "l_elbow", "l_wrist", "r_hip", "r_knee", "r_ankle", "l_hip",
          "l_knee", "l_ankle", "r_eye", "l_eye", "r_ear", "l_ear")
NEUTRAL = np.array([
    [0,-.10,1.62], [0,0,1.43], [-.19,0,1.40], [-.25,0,1.10], [-.30,0,.84],
    [.19,0,1.40], [.25,0,1.10], [.30,0,.84], [-.10,0,.91], [-.11,0,.49],
    [-.12,0,.07], [.10,0,.91], [.11,0,.49], [.12,0,.07],
    [-.035,-.09,1.66], [.035,-.09,1.66], [-.077,0,1.64], [.077,0,1.64]])
EDGES = [(1,2),(1,5),(2,3),(3,4),(5,6),(6,7),(1,8),(8,9),(9,10),
         (1,11),(11,12),(12,13),(1,0),(0,14),(14,16),(0,15),(15,17)]
COLORS = [(255,0,0),(255,85,0),(255,170,0),(255,255,0),(170,255,0),
          (85,255,0),(0,255,0),(0,255,85),(0,255,170),(0,255,255),
          (0,170,255),(0,85,255),(0,0,255),(85,0,255),(170,0,255),
          (255,0,255),(255,0,170),(255,0,85)]


def _unit(a):
    n = np.linalg.norm(a)
    if n < 1e-9:
        raise StudioError("BAD_INPUT", "degenerate direction")
    return a / n


def joints(preset="neutral", overrides=None):
    p = NEUTRAL.copy()
    if preset == "reach":
        # Preserve neutral limb segment lengths while changing directions.
        for a,b,d in [(2,3,[-.4,-.8,-.3]),(3,4,[-.1,-1,.15]),
                      (5,6,[.8,.1,-.5]),(6,7,[.3,-.7,.4])]:
            p[b] = p[a] + _unit(np.array(d)) * np.linalg.norm(NEUTRAL[b]-NEUTRAL[a])
    elif preset == "guard":
        for a,b,d in [(2,3,[-.5,-.5,-.7]),(3,4,[.5,-.6,.6]),
                      (5,6,[.6,-.4,-.6]),(6,7,[-.7,-.5,.5])]:
            p[b] = p[a] + _unit(np.array(d)) * np.linalg.norm(NEUTRAL[b]-NEUTRAL[a])
    elif preset != "neutral":
        raise StudioError("BAD_INPUT", "unknown pose preset")
    for name, xyz in (overrides or {}).items():
        if name not in JOINTS or not isinstance(xyz, (list, tuple)) or len(xyz) != 3:
            raise StudioError("BAD_INPUT", "invalid joint override")
        p[JOINTS.index(name)] = xyz
    if not np.isfinite(p).all() or np.abs(p).max() > 10:
        raise StudioError("BAD_INPUT", "invalid joint coordinates")
    return p


def project(points, width=768, height=1024, azimuth=0, elevation=0,
            projection="orthographic", distance=3.0, vertical_span=2.0,
            focal_mm=50.0, target=(0,0,.87)):
    vals = np.asarray([azimuth,elevation,distance,vertical_span,focal_mm], dtype=float)
    if not np.isfinite(vals).all() or not (64 <= width <= 2048 and 64 <= height <= 2048
            and -85 <= elevation <= 85 and .5 <= distance <= 20
            and .2 <= vertical_span <= 10 and 10 <= focal_mm <= 200):
        raise StudioError("BAD_INPUT", "invalid camera settings")
    target = np.asarray(target,dtype=float)
    if target.shape != (3,) or not np.isfinite(target).all():
        raise StudioError("BAD_INPUT", "invalid camera target")
    a,e = np.radians([azimuth,elevation])
    eye = target + distance*np.array([np.sin(a)*np.cos(e),-np.cos(a)*np.cos(e),np.sin(e)])
    forward = _unit(target-eye)
    right = _unit(np.cross(forward,[0,0,1]))
    up = np.cross(right,forward)
    delta = points-eye
    z = delta @ forward
    x,y = delta @ right, delta @ up
    if projection == "orthographic":
        scale = height / vertical_span
    elif projection == "perspective":
        # 24 mm vertical sensor. No automatic per-view fitting.
        scale = height*focal_mm/24 / np.maximum(z,1e-6)
    else:
        raise StudioError("BAD_INPUT", "unknown projection")
    xy = np.column_stack((width/2+x*scale,height/2-y*scale))
    visible = (z>0)&(xy[:,0]>=0)&(xy[:,0]<width)&(xy[:,1]>=0)&(xy[:,1]<height)
    # Face landmarks are not visible from directly behind; no general mesh occlusion.
    if math.cos(a) < -0.2:
        visible[[0,14,15,16,17]] = False
    return xy, z, visible


def render_pose(pose=None, camera=None, width=768, height=1024):
    pose, camera = pose or {}, camera or {}
    p = joints(pose.get("preset","neutral"),pose.get("joints"))
    xy,z,vis = project(p,width,height,**camera)
    img = Image.new("RGB",(width,height),"black")
    draw = ImageDraw.Draw(img)
    radius = max(2, round(min(width,height)*.005))
    for i,(a,b) in enumerate(EDGES):
        if vis[a] and vis[b]:
            draw.line([tuple(xy[a]),tuple(xy[b])],fill=COLORS[i],width=2*radius)
    for i,(x,y) in enumerate(xy):
        if vis[i]:
            draw.ellipse((x-radius,y-radius,x+radius,y+radius),fill=COLORS[i])
    metadata = {"joint_order":list(JOINTS),"joints_3d":p.tolist(),
                "pose_keypoints_2d":[float(v) for i,(x,y) in enumerate(xy)
                    for v in ((x,y,1) if vis[i] else (0,0,0))],
                "depth":z.tolist(),"camera":camera,"width":width,"height":height,
                "limitations":"synthetic body-18 guide; no hands, muscle mesh, collision or full occlusion"}
    return img, metadata


def render_depth(pose=None,camera=None,width=768,height=1024):
    """Geometric depth of an articulated proxy, near=white, far=dark.
    Ray/sphere intersections, not a detailed human mesh or estimated image depth.
    """
    pose,camera=pose or {},camera or {}
    p=joints(pose.get("preset","neutral"),pose.get("joints"))
    project(p,width,height,**camera)
    a,e=np.radians([camera.get("azimuth",0),camera.get("elevation",0)])
    dist=camera.get("distance",3.0)
    target=np.array(camera.get("target",(0,0,.87)),dtype=float)
    eye=target+dist*np.array([np.sin(a)*np.cos(e),-np.cos(a)*np.cos(e),np.sin(e)])
    forward=_unit(target-eye); right=_unit(np.cross(forward,[0,0,1])); up=np.cross(right,forward)
    y,x=np.mgrid[0:height,0:width].astype(np.float32)
    x-=width/2; y=height/2-y
    perspective=camera.get("projection","orthographic")=="perspective"
    if perspective:
        scale=height*camera.get("focal_mm",50)/24
        x/=scale;y/=scale
        ray_norm=1+x*x+y*y
    else:
        scale=height/camera.get("vertical_span",2)
        x/=scale;y/=scale
    depth=np.full((height,width),np.inf,dtype=np.float32)
    spheres=[(p[0]+np.array([0,.07,.055]),.115)]
    for a,b,r in [(1,2,.083),(1,5,.083),(2,3,.064),(3,4,.046),(5,6,.064),(6,7,.046),
                  (8,9,.09),(9,10,.06),(11,12,.09),(12,13,.06),(8,11,.12),(1,8,.13),(1,11,.13)]:
        for t in np.linspace(0,1,7):
            spheres.append((p[a]*(1-t)+p[b]*t,r))
    for center,radius in spheres:
        delta=center-eye
        cx,cy,cz=delta@right,delta@up,delta@forward
        if perspective:
            b=x*cx+y*cy+cz
            disc=b*b-ray_norm*(cx*cx+cy*cy+cz*cz-radius*radius)
            z=(b-np.sqrt(np.maximum(disc,0)))/ray_norm
        else:
            disc=radius*radius-(x-cx)**2-(y-cy)**2
            z=cz-np.sqrt(np.maximum(disc,0))
        ok=(disc>=0)&(z>0)
        np.minimum(depth,np.where(ok,z,np.inf).astype(np.float32),out=depth)
    valid=np.isfinite(depth)
    near=max(.02,dist-1.3);far=dist+1.3
    values=np.zeros((height,width),dtype=np.uint8)
    values[valid]=np.clip(1+254*(far-depth[valid])/(far-near),1,255).astype(np.uint8)
    return Image.fromarray(values).convert("RGB"),{"guide_type":"depth","camera":camera,
        "near":near,"far":far,"joints_3d":p.tolist(),"width":width,"height":height,
        "limitations":"ray-tested spheres along joints, coarse proxy only; not muscle/anatomical mesh"}
