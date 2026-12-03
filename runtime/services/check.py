"""Read-only check service owner."""

import json
from dataclasses import dataclass
from typing import Any, Mapping

import policy  # noqa: F401

from config.loader import load_all
from config.rule import RuleConfig
from config.setting import Settings
from core.exceptions import PlanComputationError
from core.topology import TopologyContext
from planner.compute import compute_plan_or_raise
from planner.identity import plan_hash
from planner.plan import SyncPlan
from policy.base import PolicyContext, PolicyEngine, ValidationSummary, load_policies
from reporting.json_reporter import JSONReporter
from rpc.dispatcher import RpcService
from rpc.errors import INVALID_PARAMS, RpcBoundaryError

from runtime.services.base import RuntimeContext, params_object


@dataclass(frozen=True)
class CheckResult:
    """Bounded checked contract exchanged between CheckService and SyncService."""

    topology: TopologyContext
    rule: RuleConfig
    settings: Settings
    plan: SyncPlan
    validation: ValidationSummary
    plan_hash: str
    report: dict

    def to_check_payload(self) -> dict:
        payload = dict(self.report)
        payload["plan_hash"] = self.plan_hash
        payload["state"] = "ready" if self.validation.valid else "blocked"
        payload["verification"] = {"required": True, "performed": False}
        return payload


def evaluate_check(context: RuntimeContext, values: Mapping[str, Any]) -> CheckResult:
    """Observe topology/config, compute plan, validate policies, and build bounded report."""
    topology = context.topology(values)
    rule, settings = load_all(topology, cli_overrides={})
    target = context.require_string(values, "target")
    try:
        plan = compute_plan_or_raise(
            topology,
            rule,
            settings,
            target,
            source_override=values.get("source"),
        )
    except PlanComputationError as exc:
        raise RpcBoundaryError(
            INVALID_PARAMS,
            exc.message,
            {"reason_code": exc.reason_code, "target": target},
        ) from exc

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
    report = json.loads(JSONReporter().format(plan, validation, settings, full=bool(values.get("full"))))
    return CheckResult(
        topology=topology,
        rule=rule,
        settings=settings,
        plan=plan,
        validation=validation,
        plan_hash=plan_hash(plan),
        report=report,
    )


class CheckService(RpcService):
    namespace = "check"

    def __init__(self, context: RuntimeContext) -> None:
        super().__init__()
        self._context = context

    def methods(self) -> Mapping[str, Any]:
        return {"run": self.run, "context": self.context}

    def run(self, params: Any) -> dict:
        values = params_object(params)
        return evaluate_check(self._context, values).to_check_payload()

    def context(self, params: Any) -> dict:
        values = params_object(params)
        from reporting.ai_context import export_context
        return export_context(
            target_name=values.get("target"),
            include_file_hashes=bool(values.get("include_file_hashes")),
            cwd=self._context.cwd(values),
            runtime_root=self._context.runtime_root,
        )
