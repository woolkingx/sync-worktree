"""Method dispatcher for the canonical JSON-RPC 2.0 service boundary."""

from dataclasses import dataclass
from time import monotonic
from typing import Any, Callable, Dict, Mapping, Optional

from rpc.envelope import JsonRpcRequest, JsonRpcResponse
from rpc.errors import (
    INTERNAL_ERROR,
    INVALID_PARAMS,
    INVALID_REQUEST,
    METHOD_NOT_FOUND,
    JsonRpcError,
    RpcBoundaryError,
)


Handler = Callable[[Any], Any]


@dataclass
class ServiceStats:
    """Small observable counter set for one registered service."""

    calls: int = 0
    successes: int = 0
    failures: int = 0
    total_seconds: float = 0.0


class RpcService:
    """Base owner boundary for a registered RPC service."""

    namespace = ""

    def __init__(self) -> None:
        self.stats = ServiceStats()
        self._started = False

    def start(self) -> None:
        self._started = True

    def stop(self) -> None:
        self._started = False

    @property
    def started(self) -> bool:
        return self._started

    def methods(self) -> Mapping[str, Handler]:
        raise NotImplementedError

    def invoke(self, method: str, params: Any) -> Any:
        handler = self.methods().get(method)
        if handler is None:
            raise RpcBoundaryError(
                METHOD_NOT_FOUND,
                "Method not found",
                {"method": method},
            )
        return handler(params)


class RpcDispatcher:
    """Route each JSON-RPC request to exactly one service owner."""

    def __init__(self) -> None:
        self._services: Dict[str, RpcService] = {}

    def register(self, service: RpcService) -> None:
        namespace = service.namespace
        if not namespace:
            raise ValueError("service namespace must be non-empty")
        if namespace in self._services:
            raise ValueError("service namespace already registered: %s" % namespace)
        self._services[namespace] = service
        service.start()

    def unregister(self, namespace: str) -> None:
        service = self._services.pop(namespace)
        service.stop()

    def services(self) -> Dict[str, RpcService]:
        return dict(self._services)

    def dispatch(self, value: Any) -> Any:
        if isinstance(value, list):
            if not value:
                return self._error_response(None, JsonRpcError(INVALID_REQUEST, "Invalid Request"), value)
            responses = [self.dispatch(item) for item in value]
            responses = [response for response in responses if response is not None]
            return responses or None
        request_id = value.get("id") if isinstance(value, dict) else None
        try:
            request = JsonRpcRequest.from_dict(value)
            namespace, action = self._split_method(request.method)
            service = self._services.get(namespace)
            if service is None:
                raise RpcBoundaryError(
                    METHOD_NOT_FOUND,
                    "Method not found",
                    {"method": request.method},
                )
            if not service.started:
                raise RpcBoundaryError(
                    INTERNAL_ERROR,
                    "Service is not started",
                    {"service": namespace},
                )

            started = monotonic()
            service.stats.calls += 1
            try:
                result = service.invoke(action, request.params)
            except RpcBoundaryError:
                service.stats.failures += 1
                raise
            except (KeyError, TypeError, ValueError) as exc:
                service.stats.failures += 1
                raise RpcBoundaryError(
                    INVALID_PARAMS,
                    "Invalid params",
                    {"message": str(exc)},
                )
            except Exception:
                service.stats.failures += 1
                raise RpcBoundaryError(
                    INTERNAL_ERROR,
                    "Internal error",
                )
            else:
                service.stats.successes += 1
                if request.notification:
                    return None
                return JsonRpcResponse(
                    request_id=request.request_id,
                    result=result,
                ).to_dict()
            finally:
                service.stats.total_seconds += monotonic() - started
        except RpcBoundaryError as exc:
            if isinstance(value, dict) and "method" in value and "id" not in value:
                return None
            return self._error_response(request_id, exc.error, value)
        except ValueError as exc:
            if isinstance(value, dict) and "method" in value and "id" not in value:
                return None
            return self._error_response(
                request_id,
                JsonRpcError(INVALID_REQUEST, "Invalid Request", {"message": str(exc)}),
                value,
            )

    @staticmethod
    def _split_method(method: str) -> tuple:
        parts = method.split(".", 1)
        if len(parts) != 2 or not all(parts):
            raise RpcBoundaryError(
                METHOD_NOT_FOUND,
                "Method not found",
                {"method": method},
            )
        return parts[0], parts[1]

    @staticmethod
    def _error_response(
        request_id: Any,
        error: JsonRpcError,
        value: Any,
    ) -> Dict[str, Any]:
        response_id = request_id if isinstance(value, dict) else None
        return JsonRpcResponse(
            request_id=response_id,
            error=error.to_dict(),
        ).to_dict()
