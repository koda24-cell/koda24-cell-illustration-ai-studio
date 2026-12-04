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


def aliases(pipe):
    """Exact flattened module aliases, including legacy LDM and hybrid SDXL names."""
    result = defaultdict(list)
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
            return take(stem), None
        a, b = take(stem+"_a"), take(stem+"_b")
        return a @ b, a.shape[1]
    if fmt == "lokr":
        a, r1 = factor("lokr_w1")
        b, r2 = factor("lokr_w2")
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
        for name, module in candidates:
            try:
                d = delta(group, module.weight.shape, fmt)
                del d
                matches.append((name, module))
            except (StudioError, KeyError, RuntimeError, ValueError):
                continue
        if len(matches) != 1 or matches[0][0] in seen:
            missing.append(stem)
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
