"""Canonical JSON-RPC 2.0 boundary package."""

from rpc.dispatcher import RpcDispatcher, RpcService
from rpc.envelope import JsonRpcRequest, JsonRpcResponse
from rpc.transport import dispatch_json

__all__ = [
    "JsonRpcRequest",
    "JsonRpcResponse",
    "RpcDispatcher",
    "RpcService",
    "dispatch_json",
]
