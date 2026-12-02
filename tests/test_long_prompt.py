import pytest
from studio.backends.long_prompt import plan, split_ids, MAX_CONTENT_TOKENS
from studio.util import StudioError


class Tokenizer:
    model_max_length = 77
    bos_token_id = 1001
    eos_token_id = 1002
    pad_token_id = 0
    def __init__(self, extra=0):
        self.extra = extra
    def __call__(self, text, **kw):
        assert kw["truncation"] is False
        return {"input_ids": list(range(1, len(text.split()) + (self.extra if text else 0) + 1))}


class Pipe:
    tokenizer = Tokenizer()
    tokenizer_2 = Tokenizer(1)


def words(n):
    return " ".join(["word"] * n)


def test_short_native():
    _, report = plan(Pipe(), words(74), words(2), True)
    assert report["mode"] == "native"
    assert report["windows"] == 1


def test_boundary_and_aligned_negative():
    groups, report = plan(Pipe(), words(75), words(160), True)
    assert report["windows"] == 3
    assert report["tokens"] == [{"positive": 75, "negative": 160}, {"positive": 76, "negative": 161}]
    for row, tok in zip(groups, (Pipe.tokenizer, Pipe.tokenizer_2)):
        for ids in row:
            chunks = split_ids(ids, tok, report["windows"])
            assert all(len(c) == 77 for c in chunks)
            assert [v for c in chunks for v in c if v not in (0, 1001, 1002)] == ids


def test_cap_and_sd15():
    _, report = plan(Pipe(), words(MAX_CONTENT_TOKENS - 1), "", True)
    assert report["windows"] == 4
    with pytest.raises(StudioError):
        plan(Pipe(), words(MAX_CONTENT_TOKENS), "", True)
    with pytest.raises(StudioError):
        plan(Pipe(), words(76), "", False)
