"""Configuration service owner."""

from dataclasses import asdict
from typing import Any, Mapping

from config.loader import load_all
from config.rule import RuleConfig, _UNSET, rule_config_path
from config.setting import Settings
from core.exceptions import ConfigError
from rpc.dispatcher import RpcService
from rpc.errors import INVALID_PARAMS, RpcBoundaryError

from runtime.services.base import RuntimeContext, params_object


class ConfigService(RpcService):
    namespace = "config"

    def __init__(self, context: RuntimeContext) -> None:
        super().__init__()
        self._context = context

    def methods(self) -> Mapping[str, Any]:
        return {
            "get": self.get,
            "schema": self.schema,
            "targets.list": self.targets_list,
            "targets.get": self.targets_get,
            "targets.create": self.targets_create,
            "targets.update": self.targets_update,
            "targets.delete": self.targets_delete,
        }

    def _state(self, params: Any):
        values = params_object(params)
        topology = self._context.topology(values)
        rule, settings = load_all(topology, cli_overrides={})
        return values, topology, rule, settings

    def get(self, params: Any) -> dict:
        values, topology, rule, settings = self._state(params)
        result = {"rule": asdict(rule), "settings": asdict(settings)}
        result["meta"] = {"project_root": str(topology.project_root), "file": str(rule_config_path(topology))}
        if values.get("rule") and not values.get("settings"):
            return {"rule": result["rule"], "meta": result["meta"]}
        if values.get("settings") and not values.get("rule"):
            return {"settings": result["settings"], "meta": result["meta"]}
        return result

    def schema(self, params: Any) -> dict:
        params_object(params)
        return {"rule": asdict(RuleConfig.default()), "settings": Settings.DEFAULTS()}

    def targets_list(self, params: Any) -> dict:
        _, topology, rule, _ = self._state(params)
        return {
            "file": str(rule_config_path(topology)),
            "targets": {name: asdict(binding) for name, binding in rule.targets.items()},
        }

    def targets_get(self, params: Any) -> dict:
        values, _, rule, _ = self._state(params)
        name = self._context.require_string(values, "name")
        binding = rule.targets.get(name)
        if binding is None:
            raise RpcBoundaryError(INVALID_PARAMS, f"target not found: {name}")
        return {"name": name, "binding": asdict(binding)}

    def targets_create(self, params: Any) -> dict:
        return self._write_target(params, allow_existing=False)

    def targets_update(self, params: Any) -> dict:
        return self._write_target(params, allow_existing=True)

    def _write_target(self, params: Any, allow_existing: bool) -> dict:
        values, topology, rule, _ = self._state(params)
        name = self._context.require_string(values, "name")
        try:
            updated, binding, created = rule.upsert_target(
                name,
                role=values["role"] if "role" in values else None,
                description=values["description"] if "description" in values else _UNSET,
                source=values["source"] if "source" in values else _UNSET,
                overrides=values["overrides"] if "overrides" in values else None,
                allow_existing=allow_existing,
            )
        except ConfigError as exc:
            raise RpcBoundaryError(INVALID_PARAMS, str(exc)) from exc
        path = updated.save(rule_config_path(topology))
        return {"name": name, "binding": asdict(binding), "file": str(path), "created": created}

    def targets_delete(self, params: Any) -> dict:
        values, topology, rule, _ = self._state(params)
        name = self._context.require_string(values, "name")
        try:
            updated = rule.delete_target(name)
        except ConfigError as exc:
            raise RpcBoundaryError(INVALID_PARAMS, str(exc)) from exc
        path = updated.save(rule_config_path(topology))
        return {"name": name, "deleted": True, "file": str(path)}
