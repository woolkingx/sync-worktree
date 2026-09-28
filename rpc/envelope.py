"""JSON-RPC 2.0 request and response objects."""

from dataclasses import dataclass
from typing import Any, Dict, Optional, Union


JSONRPC_VERSION = "2.0"
JsonRpcId = Union[str, int, None]
JsonRpcParams = Union[Dict[str, Any], list, None]


@dataclass(frozen=True)
class JsonRpcRequest:
    """Validated JSON-RPC 2.0 request or notification."""

    request_id: JsonRpcId
    method: str
    params: JsonRpcParams = None
    notification: bool = False

    @classmethod
    def from_dict(cls, value: Dict[str, Any]) -> "JsonRpcRequest":
        if not isinstance(value, dict):
            raise ValueError("request must be an object")
        if value.get("jsonrpc") != JSONRPC_VERSION:
            raise ValueError("jsonrpc must be '2.0'")

        method = value.get("method")
        if not isinstance(method, str) or not method:
            raise ValueError("method must be a non-empty string")

        params = value.get("params")
        if params is not None and not isinstance(params, (dict, list)):
            raise ValueError("params must be an object or array")

        request_id = value.get("id")
        notification = "id" not in value
        if not notification and not _valid_id(request_id):
            raise ValueError("id must be a string, number, or null")

        return cls(
            request_id=request_id,
            method=method,
            params=params,
            notification=notification,
        )

    def to_dict(self) -> Dict[str, Any]:
        request: Dict[str, Any] = {
            "jsonrpc": JSONRPC_VERSION,
            "method": self.method,
        }
        if self.params is not None:
            request["params"] = self.params
        if not self.notification:
            request["id"] = self.request_id
        return request


@dataclass(frozen=True)
class JsonRpcResponse:
    """JSON-RPC 2.0 success or error response."""

    request_id: JsonRpcId
    result: Any = None
    error: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        response = {
            "jsonrpc": JSONRPC_VERSION,
            "id": self.request_id,
        }
        if self.error is not None:
            response["error"] = self.error
        else:
            response["result"] = self.result
        return response


def _valid_id(value: Any) -> bool:
    return value is None or (
        isinstance(value, (str, int, float)) and not isinstance(value, bool)
    )
