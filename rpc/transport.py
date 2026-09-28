"""JSON-RPC 2.0 text transport adapter."""

import json
from typing import Any, Dict, Optional

from rpc.dispatcher import RpcDispatcher
from rpc.envelope import JsonRpcResponse
from rpc.errors import PARSE_ERROR, JsonRpcError


def dispatch_json(dispatcher: RpcDispatcher, payload: str) -> Optional[str]:
    """Decode one JSON-RPC payload and encode the response payload."""
    try:
        value = json.loads(payload)
    except json.JSONDecodeError as exc:
        error = JsonRpcError(PARSE_ERROR, "Parse error", {"message": str(exc)})
        return json.dumps(JsonRpcResponse(None, error=error.to_dict()).to_dict())
    response = dispatcher.dispatch(value)
    if response is None:
        return None
    return json.dumps(response, ensure_ascii=False, separators=(",", ":"))
