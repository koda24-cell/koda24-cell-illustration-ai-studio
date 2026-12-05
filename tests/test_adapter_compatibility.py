import pytest
from studio.backends.lycoris_local import adapter_format, delta
from studio.session import classify_error
from studio.util import StudioError


def test_format_and_error_classification():
    assert adapter_format(["x.lokr_w1"]) == "lokr"
    assert adapter_format(["x.hada_w1_a"]) == "loha"
    assert adapter_format(["x.lora_down.weight"]) == "lora"
    with pytest.raises(StudioError):
        adapter_format(["x.lokr_w1", "x.hada_w1_a"])
    assert classify_error(ValueError("unexpected x.skip_connection.lokr_w1"))["code"] == "ADAPTER_INCOMPATIBLE"
    assert classify_error(StudioError("ADAPTER_INCOMPATIBLE", "bad weight"))["fatal"]
    assert classify_error(ConnectionError("connection refused"))["code"] == "NETWORK_OR_OFFLINE"


def test_lokr_small_tensor():
    torch = pytest.importorskip("torch")
    a = torch.tensor([[1., 2.]])
    b = torch.tensor([[3.], [4.]])
    assert torch.equal(delta({"lokr_w1":a,"lokr_w2":b}, (2,2), "lokr"), torch.kron(a,b))
    with pytest.raises(StudioError):
        delta({"lokr_w1":a,"lokr_w2":b}, (4,1), "lokr")


def test_loha_small_tensor():
    torch = pytest.importorskip("torch")
    a=torch.tensor([[1.],[2.]])
    b=torch.tensor([[3.,4.]])
    group={"hada_w1_a":a,"hada_w1_b":b,"hada_w2_a":a,"hada_w2_b":b,"alpha":torch.tensor(1.)}
    assert torch.equal(delta(group,(2,2),"loha"),(a@b)**2)


def test_resnet_hybrid_alias():
    from types import SimpleNamespace
    from studio.backends.lycoris_local import aliases
    module = SimpleNamespace(weight=SimpleNamespace(ndim=4))
    root = SimpleNamespace(named_modules=lambda: [("up_blocks.2.resnets.0.conv2",module)])
    index = aliases(SimpleNamespace(unet=root))
    assert index["lora_unet_output_blocks_2_resnets_0_out_layers_3"] == [("unet.up_blocks.2.resnets.0.conv2",module)]


def test_lokr_flattened_or_spatial_factors():
    torch = pytest.importorskip("torch")
    a=torch.tensor([[1.,2.]])
    b=torch.tensor([[3.],[4.]])
    spatial=b[:, :, None, None]
    assert torch.equal(delta({"lokr_w1":a,"lokr_w2":spatial},(2,2),"lokr"),torch.kron(a,b))
    w2a=torch.ones((2,1))
    w2b=torch.arange(9.).reshape(1,1,3,3)
    expected=torch.kron(a[:,:,None,None],w2a[:,:,None,None]*w2b)
    assert torch.equal(delta({"lokr_w1":a,"lokr_w2_a":w2a,"lokr_w2_b":w2b},(2,2,3,3),"lokr"),expected)


def test_lokr_tucker():
    torch=pytest.importorskip("torch")
    a=torch.ones((1,1))
    left=torch.tensor([[1.,2.]])
    right=torch.tensor([[3.,4.]])
    core=torch.arange(9.).reshape(1,1,3,3)
    expected=torch.einsum("ijhw,ip,jq->pqhw",core,left,right)
    assert torch.equal(delta({"lokr_w1":a,"lokr_t2":core,"lokr_w2_a":left,"lokr_w2_b":right},(2,2,3,3),"lokr"),expected)


def test_clip_mlp_exact_layout_aliases():
    from types import SimpleNamespace
    from studio.backends.lycoris_local import aliases
    for first, second in [
        ("mlp.fc1", "mlp.fc2"), ("mlp.c_fc", "mlp.c_proj"),
        ("mlp.linear1", "mlp.linear2"), ("mlp.0", "mlp.2"),
        ("linear1", "linear2"), ("mlp.fc1.base_layer", "mlp.fc2.base_layer"),
        ("mlp.fc1.linear", "mlp.fc2.linear"),
    ]:
        a = SimpleNamespace(weight=SimpleNamespace(ndim=2))
        b = SimpleNamespace(weight=SimpleNamespace(ndim=2))
        names = [(f"text_model.encoder.layers.3.{first}", a),
                 (f"text_model.encoder.layers.3.{second}", b)]
        root = SimpleNamespace(named_modules=lambda: names)
        index = aliases(SimpleNamespace(text_encoder=root, text_encoder_2=root))
        assert index["lora_te1_text_model_encoder_layers_3_mlp_fc1"] == [("text_encoder." + names[0][0], a)]
        assert index["lora_te1_text_model_encoder_layers_3_mlp_fc2"] == [("text_encoder." + names[1][0], b)]
        assert index["lora_te2_text_model_encoder_layers_3_mlp_fc1"][0][0].startswith("text_encoder_2.")
        assert not index.get("lora_te1_text_model_encoder_layers_4_mlp_fc1")


def test_clip_mlp_ambiguity_and_exact_precedence():
    from types import SimpleNamespace
    from studio.backends.lycoris_local import aliases
    a = SimpleNamespace(weight=SimpleNamespace(ndim=2))
    b = SimpleNamespace(weight=SimpleNamespace(ndim=2))
    names = [("text_model.encoder.layers.0.mlp.c_fc", a),
             ("text_model.encoder.layers.0.mlp.linear1", b),
             ("text_model.encoder.layers.1.mlp.unknown", a)]
    root = SimpleNamespace(named_modules=lambda: names)
    key = "lora_te1_text_model_encoder_layers_0_mlp_fc1"
    index = aliases(SimpleNamespace(text_encoder=root))
    assert len(index[key]) == 2  # merge_verified rejects unresolved ambiguity.
    assert not index.get("lora_te1_text_model_encoder_layers_1_mlp_fc1")
    names.append(("text_model.encoder.layers.0.mlp.fc1", a))
    assert aliases(SimpleNamespace(text_encoder=root))[key] == [
        ("text_encoder.text_model.encoder.layers.0.mlp.fc1", a)]
