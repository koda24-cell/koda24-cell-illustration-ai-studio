import asyncio
import json
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from studio import artcraft


@pytest.mark.parametrize("response, retryable", [
    (b"", True),
    (b'{"id": 1, "error": {"code": -32602, "message": "Invalid params"}}\n', False),
])
def test_artcraft_cli_distinguishes_disconnect_from_tool_error(
    monkeypatch, tmp_path, capsys, response, retryable
):
    process = SimpleNamespace(
        stdin=Mock(drain=AsyncMock()),
        stdout=Mock(readline=AsyncMock(return_value=response)),
    )

    def request(*args):
        asyncio.run(artcraft.Mcp(process).send("tools/call", {"name": "edit"}))

    monkeypatch.setattr(artcraft, "run", request)
    monkeypatch.setattr(sys, "argv", [
        "artcraft", "run", "engine", "job.json", str(tmp_path), str(tmp_path / "output"),
    ])
    if retryable:
        with pytest.raises(SystemExit) as exit_info:
            artcraft.main()
        assert exit_info.value.code == 75
        assert "MCP closed while handling tools/call" in capsys.readouterr().err
    else:
        with pytest.raises(RuntimeError, match="Invalid params"):
            artcraft.main()

    assert json.loads(process.stdin.write.call_args.args[0])["method"] == "tools/call"
