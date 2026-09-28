"""Shared runtime service helpers."""

from pathlib import Path
from typing import Any, Dict, Mapping

from core.topology import TopologyContext, detect_topology
from rpc.errors import INVALID_PARAMS, RpcBoundaryError


def params_object(params: Any) -> Dict[str, Any]:
    if params is None:
        return {}
    if not isinstance(params, dict):
        raise RpcBoundaryError(INVALID_PARAMS, "params must be an object")
    return dict(params)


class RuntimeContext:
    """Resolve request-scoped paths and topology without owning domain state."""

    def __init__(self, runtime_root: Path) -> None:
        self.runtime_root = runtime_root.resolve()

    def cwd(self, params: Mapping[str, Any]) -> Path:
        raw = params.get("cwd")
        return Path(raw).expanduser().resolve() if raw else Path.cwd().resolve()

    def topology(self, params: Mapping[str, Any]) -> TopologyContext:
        return detect_topology(self.cwd(params))

    def require_string(self, params: Mapping[str, Any], name: str) -> str:
        value = params.get(name)
        if not isinstance(value, str) or not value:
            raise RpcBoundaryError(INVALID_PARAMS, f"{name} must be a non-empty string")
        return value
