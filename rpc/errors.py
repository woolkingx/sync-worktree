"""Standard JSON-RPC 2.0 errors owned by the RPC boundary."""

from dataclasses import dataclass
from typing import Any, Dict, Optional


PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603


@dataclass(frozen=True)
class JsonRpcError:
    """JSON-RPC error object with optional domain data."""

    code: int
    message: str
    data: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        error: Dict[str, Any] = {
            "code": self.code,
            "message": self.message,
        }
        if self.data is not None:
            error["data"] = self.data
        return error


class RpcBoundaryError(ValueError):
    """Raised when a request cannot cross the JSON-RPC boundary."""

    def __init__(
        self,
        code: int,
        message: str,
        data: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message)
        self.error = JsonRpcError(code=code, message=message, data=data)
