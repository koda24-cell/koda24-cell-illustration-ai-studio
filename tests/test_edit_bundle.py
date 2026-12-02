import json
import pytest
from studio.edit_bundle import fixture_request, read_request, validate_request, compile_photocraft

def test_bundle(tmp_path):
    folder=tmp_path/"fixture"
    fixture_request(folder)
    q=read_request(folder,True)
    assert q["intent"]=="衣装色だけ変更し顔と髪を維持"
    job=compile_photocraft(q)
    assert job["operations"][0]["arguments"]["path"]=="before.png"
    assert "format.psd" in job["expected"] and "format.psb" in job["expected"]
    with pytest.raises(ValueError):
        validate_request(q)
    (folder/"edited.png").write_bytes(b"invalid")
    with pytest.raises(ValueError,match="hash"):
        read_request(folder,True)

def test_no_arbitrary_operations(tmp_path):
    f=tmp_path/"fixture";fixture_request(f)
    q=read_request(f,True)
    for changes in ({"publish":True},{"approval":"APPROVED"},{"operations":[]},
                    {"request_id":"../x"},{"target_parts":["face"]},{"apply_guard":False},
                    {"send_to_photocraft":False}):
        with pytest.raises(ValueError):
            validate_request({**q,**changes},True)
    q.update(send_to_photocraft=False,generate_psd=False,generate_psb=False)
    assert compile_photocraft(validate_request(q,True)) is None
