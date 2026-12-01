"""Bounded SDXL CLIP chunk encoding, with no extra dependencies or downloads.

Short prompts use the original pipeline unchanged. Each encoder tokenizes independently;
all positive/negative chunks are aligned by padding with empty CLIP windows. For SDXL
the projected pooled embedding is taken from the first window (global conditioning).
This is a chunked approximation, not a single 300-token CLIP context.
"""
from __future__ import annotations

import json
import math
import resource
import sys
import time

from ..util import StudioError

MAX_CONTENT_TOKENS = 300


def split_ids(ids, tokenizer, windows):
    """Preserve every token ID; use native BOS/EOS/padding for each window."""
    limit = tokenizer.model_max_length - 2
    chunks = [ids[i:i + limit] for i in range(0, len(ids), limit)]
    chunks += [[] for _ in range(windows - len(chunks))]
    return [[tokenizer.bos_token_id, *chunk, tokenizer.eos_token_id]
            + [tokenizer.pad_token_id] * (limit - len(chunk)) for chunk in chunks]


def plan(pipe, positive, negative, sdxl):
    tokenizers = [pipe.tokenizer, pipe.tokenizer_2] if sdxl else [pipe.tokenizer]
    groups = []
    for tokenizer in tokenizers:
        if tokenizer.model_max_length != 77:
            raise StudioError("BAD_INPUT", "Unsupported CLIP context length")
        row = []
        for prompt in (positive, negative or ""):
            if hasattr(pipe, "maybe_convert_prompt"):
                prompt = pipe.maybe_convert_prompt(prompt, tokenizer)
            ids = tokenizer(prompt, add_special_tokens=False, truncation=False,
                            verbose=False)["input_ids"]
            if len(ids) > MAX_CONTENT_TOKENS:
                raise StudioError("BAD_INPUT", f"Prompt exceeds {MAX_CONTENT_TOKENS} content tokens; shorten it without truncation")
            row.append(ids)
        groups.append(row)
    counts = [{"positive": len(row[0]), "negative": len(row[1])} for row in groups]
    windows = max(1, max(math.ceil(len(ids) / 75) for row in groups for ids in row))
    if windows > 1 and not sdxl:
        raise StudioError("BAD_INPUT", "Long prompts currently supported only for SDXL")
    return groups, {"mode": "chunked" if windows > 1 else "native", "tokens": counts,
                    "windows": windows, "context_tokens": 77 * windows,
                    "max_content_tokens": MAX_CONTENT_TOKENS}


def encode_sdxl(pipe, groups, report, negative_is_none, clip_skip=None):
    import torch
    windows = report["windows"]
    encoders = [pipe.text_encoder, pipe.text_encoder_2]
    tokenizers = [pipe.tokenizer, pipe.tokenizer_2]
    encoded = [[], []]
    pooled = [None, None]
    with torch.inference_mode():
        for side in range(2):
            if side == 1 and negative_is_none and getattr(pipe.config, "force_zeros_for_empty_prompt", False):
                continue
            for i, (encoder, tokenizer) in enumerate(zip(encoders, tokenizers)):
                chunks = split_ids(groups[i][side], tokenizer, windows)
                states = []
                for j, chunk in enumerate(chunks):
                    ids = torch.tensor([chunk], dtype=torch.long, device=encoder.device)
                    out = encoder(ids, output_hidden_states=True, return_dict=True)
                    # Match SDXL's native positive/negative hidden-layer convention.
                    layer = -(int(clip_skip) + 2) if side == 0 and clip_skip is not None else -2
                    states.append(out.hidden_states[layer])
                    if i == 1 and j == 0:
                        pooled[side] = out.text_embeds
                encoded[side].append(torch.cat(states, dim=1))
        pos = torch.cat(encoded[0], dim=-1)
        neg = torch.cat(encoded[1], dim=-1) if encoded[1] else torch.zeros_like(pos)
        if pooled[1] is None:
            pooled[1] = torch.zeros_like(pooled[0])
    return {"prompt_embeds": pos, "negative_prompt_embeds": neg,
            "pooled_prompt_embeds": pooled[0], "negative_pooled_prompt_embeds": pooled[1]}


def emit(event, report):
    print("STUDIO_PROMPT " + json.dumps({"event": event, **report}, ensure_ascii=False), file=sys.stderr, flush=True)


def progress_callback(report, started):
    """Report measured denoising progress; VAE decode/save are not in ETA."""
    def callback(pipe, step, timestep, kwargs):
        done = step + 1
        total = int(getattr(pipe, "num_timesteps", 0) or 0)
        elapsed = time.monotonic() - started
        if done == 1 or done % 5 == 0 or done == total:
            emit("denoise_progress", {"completed_steps": done, "total_steps": total,
                 "elapsed_seconds": round(elapsed, 1),
                 "eta_remaining_denoise_seconds": round(elapsed / done * max(0, total - done), 1) if total else None,
                 "peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
                 "windows": report["windows"]})
        return kwargs
    return callback
