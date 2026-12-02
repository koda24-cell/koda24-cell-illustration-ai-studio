"""Validate an edit bundle, preserve source pixels, compile a fixed PhotoCraft handoff.

No AI inference, arbitrary commands, automatic allowlist registration or publication.
"""
import argparse
import json
import shutil
import tempfile
from pathlib import Path
from PIL import Image
import numpy as np

from .edit_guard import export_bundle, make_fixture, allowed_paths
from .util import ID_RE, SHA256_RE, sha256_file, REPO_ROOT
from .scan import clamscan

NAMES = ("original.png", "edited.png", "mask.png")
REQUIRED = {"schema","request_id","project","character_id","source","task","intent",
            "must_keep","target_parts","apply_guard","send_to_photocraft",
            "generate_comparison","generate_psd","generate_psb","approval","publish","notes","files"}
OPTIONAL = {"image_ids","source_commit"}
FLAGS = ("apply_guard","send_to_photocraft","generate_comparison","generate_psd","generate_psb","publish")

def validate_request(q, fixture=False):
    if not isinstance(q,dict) or not REQUIRED <= set(q) or set(q)-REQUIRED-OPTIONAL:
        raise ValueError("Unexpected or missing request fields")
    if type(q["schema"]) is not int or q["schema"] != 1 or q["task"] != "partial_edit":
        raise ValueError("Unsupported schema/task")
    for k in ("request_id","project","character_id"):
        if not isinstance(q[k],str) or not ID_RE.fullmatch(q[k]):
            raise ValueError("Invalid identifier")
    if q["source"] not in (("synthetic_fixture",) if fixture else ("gemini","gpt","manual")):
        raise ValueError("Invalid source for this entry")
    for k in ("intent","notes"):
        if not isinstance(q[k],str) or len(q[k])>4000 or (k=="intent" and not q[k].strip()):
            raise ValueError("Invalid instruction text")
    for k in ("must_keep","target_parts"):
        if not isinstance(q[k],list) or not 1<=len(q[k])<=32 or any(not isinstance(s,str) or not ID_RE.fullmatch(s) for s in q[k]):
            raise ValueError("Invalid part identifiers")
        if len(set(q[k])) != len(q[k]):
            raise ValueError("Duplicate part identifiers")
    if set(q["must_keep"]) & set(q["target_parts"]):
        raise ValueError("Conflicting part intent")
    if any(type(q[k]) is not bool for k in FLAGS) or q["publish"] or q["approval"]!="NOT_APPROVED":
        raise ValueError("Invalid safety flags")
    if not q["apply_guard"] or not q["generate_comparison"]:
        raise ValueError("This partial-edit route requires guard and comparison")
    if not q["send_to_photocraft"] and (q["generate_psd"] or q["generate_psb"]):
        raise ValueError("Native exports require PhotoCraft")
    if not isinstance(q["files"],dict) or set(q["files"])!=set(NAMES) or any(not isinstance(x,str) or not SHA256_RE.fullmatch(x) for x in q["files"].values()):
        raise ValueError("Expected all three SHA256 hashes")
    if not fixture:
        ids=q.get("image_ids")
        if not isinstance(ids,dict) or set(ids)!=set(NAMES) or any(not isinstance(x,str) or not ID_RE.fullmatch(x) for x in ids.values()):
            raise ValueError("Explicit registered input IDs required")
        sha=q.get("source_commit")
        if not isinstance(sha,str) or len(sha)!=40 or any(c not in "0123456789abcdef" for c in sha):
            raise ValueError("Source commit required")
    return q

def write_json(p,q):
    p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

def read_request(folder, fixture=False):
    p=folder/"edit_request.json"
    if p.is_symlink() or not p.is_file() or p.stat().st_size>32768:
        raise ValueError("Invalid request file")
    q=validate_request(json.loads(p.read_bytes()),fixture)
    for n in NAMES:
        x=folder/n
        if x.is_symlink() or not x.is_file() or x.stat().st_size>32*1024*1024 or sha256_file(x)!=q["files"][n]:
            raise ValueError("Input hash or file mismatch")
    return q

def compile_photocraft(q):
    if not q["send_to_photocraft"]:
        return None
    def op(name,path=None):
        return {"name":name,"arguments":{} if path is None else {"path":path}}
    ops=[op("doc_open","before.png"),op("doc_inspect"),op("doc_save","editable.pcraft"),
         op("doc_export","after.png"),op("doc_open","editable.pcraft"),op("doc_export","reopened.png")]
    expected=["editable.pcraft","after.png","reopened.png"]
    for fmt in ("psd","psb"):
        if q["generate_"+fmt]:
            ops += [op("doc_open","editable.pcraft"),op("doc_save","format."+fmt),
                    op("doc_open","format."+fmt),op("doc_export","format-"+fmt+".png")]
            expected += ["format."+fmt,"format-"+fmt+".png"]
    return {"engine":"photocraft","public_test_fixture":True,"fixture":"studio-handoff",
            "operations":ops,"expected":expected}

def prepare(folder,out,fixture=False):
    q=read_request(folder,fixture)
    if out.exists():
        raise ValueError("Use a fresh revision directory")
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)
        if fixture:
            paths=[folder/n for n in NAMES]
        else:
            from .allowlist import Allowlist
            al=Allowlist.load()
            ids=[q["image_ids"][n] for n in NAMES]
            for i,role in zip(ids,("init","init","mask")):
                e=al.require_image(i,role)
                if not e.public_ok or not e.derivatives_public_ok:
                    raise ValueError("Explicit public derivative permission required")
            paths,input_scan=allowed_paths(ids,work)
            if any(sha256_file(p)!=q["files"][n] for p,n in zip(paths,NAMES)):
                raise ValueError("Bundle is not the registered input")
        result=work/"result"
        report=export_bundle(paths,result,fixture=fixture)
        if not fixture:
            scan=clamscan(list(result.glob("*.png")))
            if scan["status"]!="SAFETY_CHECK_OK":
                raise ValueError("BLOCKED_UNSCANNED")
            report["input_scan"]=input_scan
            report["output_scan"]=scan
        shutil.copyfile(folder/"edit_request.json",result/"edit_request.json")
        report["request"]=q
        report["request_sha256"]=sha256_file(result/"edit_request.json")
        report["source_provenance"]="fixture" if fixture else "caller_declared_not_independently_authenticated"
        report["photocraft_status"]="PREPARED_NOT_RUN" if q["send_to_photocraft"] else "NOT_REQUESTED"
        write_json(result/"manifest.json",report)
        (result/"instruction.txt").write_text(q["intent"]+"\nKeep: "+", ".join(q["must_keep"])+"\nTarget: "+", ".join(q["target_parts"])+"\n"+q["notes"]+"\n",encoding="utf-8")
        job=compile_photocraft(q)
        if job:
            write_json(result/"photocraft-job.json",job)
            inputs=result/"photocraft-inputs"
            inputs.mkdir()
            shutil.copyfile(result/"candidate.png",inputs/"source.png")
            # Existing handoff requires a real scan result, including synthetic fixtures.
            scan=clamscan([inputs/"source.png"])
            if scan["status"]!="SAFETY_CHECK_OK":
                raise ValueError("BLOCKED_UNSCANNED")
            write_json(inputs/"source.json",{"scan":scan["status"],"sha256":sha256_file(inputs/"source.png"),
                        "request_sha256":report["request_sha256"],"intent":q["intent"],"approval":"NOT_APPROVED"})
        shutil.copytree(result,out)
    return report

def fixture_request(folder):
    folder.mkdir(parents=True,exist_ok=False)
    for p,n in zip(make_fixture(folder),NAMES):
        p.rename(folder/n)
    q={"schema":1,"request_id":"synthetic-costume-edit","project":"studio","character_id":"fixture",
       "source":"synthetic_fixture","task":"partial_edit","intent":"衣装色だけ変更し顔と髪を維持",
       "must_keep":["face","hair"],"target_parts":["costume"],"apply_guard":True,"send_to_photocraft":True,
       "generate_comparison":True,"generate_psd":True,"generate_psb":True,"approval":"NOT_APPROVED","publish":False,
       "notes":"Synthetic transport and preservation test; not Gemini output.",
       "files":{n:sha256_file(folder/n) for n in NAMES}}
    write_json(folder/"edit_request.json",q)

def verify(bundle, output):
    q=json.loads((bundle/"edit_request.json").read_bytes())
    job=compile_photocraft(q)
    with Image.open(bundle/"candidate.png") as im:
        expected=np.array(im.convert("RGBA"))
    reports={}
    for name in job["expected"]:
        p=output/name
        if not p.is_file() or p.stat().st_size==0:
            raise ValueError("Missing native output")
        reports[name]={"sha256":sha256_file(p),"bytes":p.stat().st_size}
        if name.endswith(".png"):
            with Image.open(p) as im:
                actual=np.array(im.convert("RGBA"))
            if actual.shape!=expected.shape:
                raise ValueError("PhotoCraft changed canvas")
            # RGB of fully transparent pixels is not visible; alpha and all visible RGB must match.
            visible=expected[:,:,3]>0
            if not np.array_equal(actual[:,:,3],expected[:,:,3]) or not np.array_equal(actual[visible],expected[visible]):
                raise ValueError("PhotoCraft changed visible pixels or alpha: "+name)
    result={"status":"ROUNDTRIP_VERIFIED","request_sha256":sha256_file(bundle/"edit_request.json"),
            "intent":q["intent"],"must_keep":q["must_keep"],"target_parts":q["target_parts"],
            "notes":q["notes"],"files":reports,"approval":"NOT_APPROVED","publish":False}
    write_json(bundle/"photocraft-receipt.json",result)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="cmd",required=True)
    f=sub.add_parser("fixture");f.add_argument("folder",type=Path);f.add_argument("out",type=Path)
    r=sub.add_parser("prepare");r.add_argument("folder",type=Path);r.add_argument("out",type=Path)
    v=sub.add_parser("verify");v.add_argument("bundle",type=Path);v.add_argument("output",type=Path)
    a=p.parse_args()
    if a.cmd=="fixture":
        fixture_request(a.folder);result=prepare(a.folder,a.out,True)
    elif a.cmd=="prepare":
        result=prepare(a.folder,a.out)
    else:
        result=verify(a.bundle,a.output)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
