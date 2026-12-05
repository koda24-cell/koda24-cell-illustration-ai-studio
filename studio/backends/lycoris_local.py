"""Restricted SDXL LyCORIS loader: local, verified safetensors only.
No silent partial application or checkpoint modification on disk.
"""
from __future__ import annotations

import math
import re
from collections import defaultdict

from ..util import StudioError


def fail(message):
    raise StudioError("ADAPTER_INCOMPATIBLE", message)


def adapter_format(keys):
    keys = tuple(keys)
    kr = any(".lokr_" in k for k in keys)
    ha = any(".hada_" in k for k in keys)
    if kr and ha:
        fail("Mixed LoKr/LoHa tensor formats are not supported")
    return "lokr" if kr else "loha" if ha else "lora"


# Explicit CLIP feed-forward aliases for known module layouts. Never infer a
# target by tensor shape alone, and never route CLIP-L to CLIP-G.
_CLIP_MLP_PATHS = {
    "mlp.c_fc": "fc1", "mlp.c_proj": "fc2",
    "mlp.linear1": "fc1", "mlp.linear2": "fc2",
    "mlp.0": "fc1", "mlp.2": "fc2",
    "linear1": "fc1", "linear2": "fc2",
    "mlp.fc1.linear": "fc1", "mlp.fc2.linear": "fc2",
    "mlp.fc1.base_layer": "fc1", "mlp.fc2.base_layer": "fc2",
}

def _clip_mlp_alias(name):
    m = re.fullmatch(r"(?:(?:text_model\.)?encoder\.layers|transformer\.resblocks)\.(\d+)\.(.+)", name)
    if not m:
        return None
    layer, tail = m.groups()
    canonical = _CLIP_MLP_PATHS.get(tail)
    if canonical is None and tail in ("mlp.fc1", "mlp.fc2"):
        canonical = tail.rsplit(".", 1)[1]
    if canonical is None:
        return None
    return f"text_model_encoder_layers_{layer}_mlp_{canonical}"


def aliases(pipe):
    """Exact flattened module aliases, including legacy LDM and hybrid SDXL names."""
    result = defaultdict(list)
    clip_fallback = defaultdict(list)
    for component, prefix in (("unet", "lora_unet_"), ("text_encoder", "lora_te1_"),
                              ("text_encoder_2", "lora_te2_")):
        root = getattr(pipe, component, None)
        if root is None:
            continue
        for name, module in root.named_modules():
            w = getattr(module, "weight", None)
            if w is None or w.ndim not in (2, 4):
                continue
            candidates = {prefix + name.replace(".", "_"), component + "." + name}
            if component == "text_encoder":
                candidates.add("lora_te_" + name.replace(".", "_"))
            if component in ("text_encoder", "text_encoder_2"):
                canonical = _clip_mlp_alias(name)
                if canonical is not None:
                    prefixes = (prefix, "lora_te_") if component == "text_encoder" else (prefix,)
                    for p in prefixes:
                        clip_fallback[p + canonical].append((component + "." + name, module))
            if component == "unet":
                legacy = name
                for old, new in (("conv1", "in_layers.2"), ("conv2", "out_layers.3"),
                                 ("norm1", "in_layers.0"), ("norm2", "out_layers.0"),
                                 ("time_emb_proj", "emb_layers.1"), ("conv_shortcut", "skip_connection")):
                    # Only resnet modules have these LDM equivalents.
                    if re.search(r"(?:resnets\.\d+|mid_block\.resnets\.\d+)\." + old + r"$", legacy):
                        legacy = legacy.rsplit(".", 1)[0] + "." + new
                        break
                candidates.add(prefix + legacy.replace(".", "_"))
                for d, l in (("down_blocks", "input_blocks"), ("up_blocks", "output_blocks"), ("mid_block", "middle_block")):
                    if legacy.startswith(d + "."):
                        candidates.add(prefix + (l + legacy[len(d):]).replace(".", "_"))
                m = re.match(r"(down_blocks|up_blocks)\.(\d+)\.(resnets|attentions)\.(\d+)\.(.+)", legacy)
                if m:
                    side, block, kind, ix, tail = m.groups()
                    b, n = int(block), int(ix)
                    # SDXL standard architecture: 2 down resnets, 3 up resnets.
                    index = 1 + 3*b+n if side == "down_blocks" else 3*b+n
                    ldm = "input_blocks" if side == "down_blocks" else "output_blocks"
                    slot = 0 if kind == "resnets" else 1
                    candidates.add(prefix + f"{ldm}_{index}_{slot}_" + tail.replace(".", "_"))
                m = re.match(r"mid_block\.(resnets|attentions)\.(\d+)\.(.+)", legacy)
                if m:
                    kind, ix, tail = m.groups()
                    slot = 1 if kind == "attentions" else 2*int(ix)
                    candidates.add(prefix + f"middle_block_{slot}_" + tail.replace(".", "_"))
                m = re.match(r"down_blocks\.(\d+)\.downsamplers\.0\.conv$", name)
                if m:
                    candidates.add(prefix + f"input_blocks_{3+3*int(m[1])}_0_op")
                m = re.match(r"up_blocks\.(\d+)\.upsamplers\.0\.conv$", name)
                if m:
                    for slot in (1, 2):
                        candidates.add(prefix + f"output_blocks_{3*int(m[1])+2}_{slot}_conv")
                for d, l in (("conv_in","input_blocks_0_0"),("conv_out","out_2"),
                             ("time_embedding.linear_1","time_embed_0"),("time_embedding.linear_2","time_embed_2"),
                             ("add_embedding.linear_1","label_emb_0_0"),("add_embedding.linear_2","label_emb_0_2")):
                    if name == d:
                        candidates.add(prefix + l)
            for alias in candidates:
                result[alias].append((component + "." + name, module))
    # Canonical exact names take precedence. Alternative paths remain subject
    # to the same uniqueness and full-weight-shape validation as other aliases.
    for alias, targets in clip_fallback.items():
        if alias not in result:
            result[alias].extend(targets)
    return result


def delta(group, shape, fmt):
    """Reconstruct common full/factorized LoKr and LoHa weights, rejecting unknown variants."""
    import torch
    t = {k: v.float() for k, v in group.items()}
    used = set()
    def take(k):
        used.add(k)
        return t[k]
    def factor(stem, spatial=False):
        if stem in t:
            v = take(stem)
            return v, None
        a, b = take(stem+"_a"), take(stem+"_b")
        if a.ndim != 2 or b.ndim < 2:
            fail("Unsupported factor dimensions")
        if a.shape[1] != b.shape[0]:
            fail(f"Factor rank mismatch: {tuple(a.shape)} x {tuple(b.shape)}")
        product = a @ b.reshape(b.shape[0], -1)
        return product.reshape(a.shape[0], *b.shape[1:]), a.shape[1]
    if fmt == "lokr":
        a, r1 = factor("lokr_w1")
        if "lokr_t2" in t:
            core, left, right = take("lokr_t2"), take("lokr_w2_a"), take("lokr_w2_b")
            if core.ndim != 4 or left.ndim != 2 or right.ndim != 2:
                fail("Unsupported LoKr Tucker dimensions")
            if tuple(core.shape[:2]) != (left.shape[0], right.shape[0]):
                fail("LoKr Tucker rank mismatch")
            b = torch.einsum("ijhw,ip,jq->pqhw", core, left, right)
            r2 = left.shape[0]
        else:
            b, r2 = factor("lokr_w2")
        # A linear target can be encoded as a 1x1 convolution. Only remove
        # singleton spatial axes, never reshape unrelated channel dimensions.
        if len(shape) == 2:
            if a.ndim == 4 and a.shape[2:] == (1, 1):
                a = a[:, :, 0, 0]
            if b.ndim == 4 and b.shape[2:] == (1, 1):
                b = b[:, :, 0, 0]
        if a.ndim != 2 or b.ndim not in (2, 4):
            fail("Unsupported LoKr factor dimensions")
        if len(shape) == 4:
            kh, kw = shape[2:]
            if b.ndim == 2:
                if b.shape[1] % (kh*kw):
                    fail("LoKr convolution kernel mismatch")
                b = b.reshape(b.shape[0], -1, kh, kw)
            a = a[:, :, None, None]
        d = torch.kron(a.contiguous(), b.contiguous())
        rank = r1 or r2
    elif fmt == "loha":
        a, r1 = factor("hada_w1")
        b, r2 = factor("hada_w2")
        if r1 is None or r1 != r2 or a.shape != b.shape:
            fail("Unsupported LoHa factors")
        d = a*b
        if len(shape) == 4 and tuple(d.shape) == (shape[0], math.prod(shape[1:])):
            d = d.reshape(shape)
        rank = r1
    else:
        fail("Unexpected adapter format")
    alpha = float(take("alpha").item()) if "alpha" in t else None
    if set(t) != used:
        fail("Unsupported adapter tensor fields: " + ", ".join(sorted(set(t)-used)[:8]))
    if tuple(d.shape) != tuple(shape):
        fail(f"Adapter target shape mismatch: {tuple(d.shape)} != {tuple(shape)}")
    scale = (alpha or rank)/rank if rank else 1.0
    if not math.isfinite(scale) or not torch.isfinite(d).all():
        fail("Non-finite adapter weights")
    return d * scale


def merge_verified(pipe, path, fmt, weight):
    """Validate every module first; then apply in-memory only. No partial success."""
    import torch
    from safetensors.torch import load_file
    if not math.isfinite(weight):
        fail("Invalid adapter strength")
    state = load_file(str(path), device="cpu")
    groups = defaultdict(dict)
    for key, tensor in state.items():
        if "." not in key:
            fail("Invalid adapter tensor key")
        stem, field = key.rsplit(".", 1)
        groups[stem][field] = tensor
    index = aliases(pipe)
    resolved = []
    missing = []
    seen = set()
    for stem, group in groups.items():
        candidates = index.get(stem, [])
        matches = []
        reasons = []
        for name, module in candidates:
            try:
                d = delta(group, module.weight.shape, fmt)
                del d
                matches.append((name, module))
            except (StudioError, KeyError, RuntimeError, ValueError) as exc:
                if isinstance(exc, RuntimeError) and "out of memory" in str(exc).lower():
                    raise
                reasons.append(f"{name} target={tuple(module.weight.shape)}: {str(exc)[:240]}")
        if len(matches) != 1 or matches[0][0] in seen:
            fields = {key: tuple(value.shape) for key, value in sorted(group.items())}
            missing.append(stem)
            if len(missing) <= 4:
                if not candidates and re.fullmatch(r"lora_te1_text_model_encoder_layers_\d+_mlp_fc[12]", stem):
                    layer = re.search(r"_layers_(\d+)_", stem)[1]
                    root = getattr(pipe, "text_encoder", None)
                    if root is not None:
                        actual = [(n, tuple(m.weight.shape)) for n, m in root.named_modules()
                                  if re.search(r"(?:layers|resblocks)\." + layer + r"\.", n)
                                  and getattr(m, "weight", None) is not None]
                        print(f"CLIP_L_LAYER_LAYOUT {layer}: {actual}", flush=True)
                print(f"ADAPTER_MAPPING_DETAIL {stem} fields={fields} "
                      f"matches={[n for n, _ in matches]} reasons={reasons[:3]}", flush=True)
            continue
        name, module = matches[0]
        seen.add(name)
        resolved.append((group, module))
    if missing or not resolved:
        fail(f"{fmt}: {len(resolved)}/{len(groups)} modules mapped; unresolved/ambiguous: " +
             ", ".join(missing[:8]))
    with torch.no_grad():
        for group, module in resolved:
            d = delta(group, module.weight.shape, fmt)
            module.weight.add_(d.to(module.weight), alpha=weight)
            del d
    return len(resolved)
