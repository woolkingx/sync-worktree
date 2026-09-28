"""Read-only check service owner."""

import json
from pathlib import Path
from typing import Any, Mapping

import policy  # noqa: F401

from config.loader import load_all
from planner.compute import compute_plan
from planner.identity import plan_hash
from policy.base import PolicyContext, PolicyEngine, load_policies
from reporting.json_reporter import JSONReporter
from rpc.dispatcher import RpcService
from rpc.errors import INVALID_PARAMS, RpcBoundaryError

from runtime.services.base import RuntimeContext, params_object


class CheckService(RpcService):
    namespace = "check"

    def __init__(self, context: RuntimeContext) -> None:
        super().__init__()
        self._context = context

    def methods(self) -> Mapping[str, Any]:
        return {"run": self.run, "context": self.context}

    def _validated(self, values: dict):
        topology = self._context.topology(values)
        rule, settings = load_all(topology, cli_overrides={})
        target = self._context.require_string(values, "target")
        plan = compute_plan(topology, rule, settings, target, source_override=values.get("source"))
        if plan is None:
            raise RpcBoundaryError(INVALID_PARAMS, f"unable to compute plan for target: {target}")
        policy_context = PolicyContext(
            operation="sync",
            target_name=target,
            target_config=plan.target_config,
            source_path=plan.source,
            dest_path=plan.dest,
            source_branch=plan.source_branch,
            dest_branch=plan.dest_branch,
            sync_files=plan.sync_files,
            excluded_files=plan.excluded_files,
            actions=plan.actions,
            git_state={"source_commit": plan.source_commit, "source_branch": plan.source_branch},
            policy_params={},
        )
        validation = PolicyEngine(load_policies(rule, target)).validate(policy_context, strict=False)
        return topology, rule, settings, plan, validation

    def run(self, params: Any) -> dict:
        values = params_object(params)
        _, _, settings, plan, validation = self._validated(values)
        payload = json.loads(JSONReporter().format(plan, validation, settings, full=bool(values.get("full"))))
        payload["plan_hash"] = plan_hash(plan)
        payload["state"] = "ready" if validation.valid else "blocked"
        payload["verification"] = {"required": True, "performed": False}
        return payload

    def context(self, params: Any) -> dict:
        values = params_object(params)
        from reporting.ai_context import export_context
        return export_context(
            target_name=values.get("target"),
            include_file_hashes=bool(values.get("include_file_hashes")),
            cwd=self._context.cwd(values),
            runtime_root=self._context.runtime_root,
        )
