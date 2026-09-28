"""Discovery service owner."""

from typing import Any, Mapping

from rpc.dispatcher import RpcService

from runtime.services.base import params_object


class HelpService(RpcService):
    namespace = "help"

    def methods(self) -> Mapping[str, Any]:
        return {
            "list": self.list,
            "describe": self.describe,
            "status": self.status,
        }

    def __init__(self, catalog: Mapping[str, Mapping[str, Any]]) -> None:
        super().__init__()
        self._catalog = {key: dict(value) for key, value in catalog.items()}
        self._services: Mapping[str, RpcService] = {}

    def bind_services(self, services: Mapping[str, RpcService]) -> None:
        self._services = services

    def list(self, params: Any) -> dict:
        params_object(params)
        return {"protocol": "JSON-RPC 2.0", "services": self._catalog}

    def describe(self, params: Any) -> dict:
        values = params_object(params)
        method = values.get("method")
        if method is None:
            return {"protocol": "JSON-RPC 2.0", "services": self._catalog}
        if not isinstance(method, str) or "." not in method:
            raise ValueError("method must be a service.method string")
        service, action = method.split(".", 1)
        entry = self._catalog.get(service)
        if entry is None or action not in entry.get("methods", {}):
            raise ValueError(f"method not found: {method}")
        return {"method": method, "description": entry["methods"][action]}

    def status(self, params: Any) -> dict:
        params_object(params)
        return {
            "protocol": "JSON-RPC 2.0",
            "services": {
                name: {
                    "started": self._services[name].started if name in self._services else False,
                    "methods": list(meta.get("methods", {}).keys()),
                }
                for name, meta in self._catalog.items()
            },
        }
