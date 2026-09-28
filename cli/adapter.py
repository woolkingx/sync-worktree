"""CLI interface adapter: argparse values in, JSON-RPC 2.0 out."""

import json
from pathlib import Path
from typing import Any, Mapping

from runtime.entrypoint import Runtime


def call(method: str, params: Mapping[str, Any], runtime_root: Path | None = None) -> tuple[int, dict | None]:
    runtime = Runtime(runtime_root)
    request = {"jsonrpc": "2.0", "id": 1, "method": method, "params": dict(params)}
    response = runtime.dispatch(request)
    runtime.close()
    if response is None:
        return 0, None
    if "error" in response:
        code = 2 if response["error"]["code"] == -32602 else 1
        return code, response
    return 0, response.get("result")


def emit(result: Any, as_json: bool = True) -> int:
    if result is not None:
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    return 0
