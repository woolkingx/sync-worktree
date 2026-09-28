"""Application runtime: lifecycle, registration, and JSON-RPC dispatch."""

from pathlib import Path
from typing import Any, Dict, Optional

from rpc.dispatcher import RpcDispatcher

from runtime.services.base import RuntimeContext
from runtime.services.check import CheckService
from runtime.services.config import ConfigService
from runtime.services.help import HelpService
from runtime.services.sync import SyncService
from runtime.services.worktree import WorktreeService


CATALOG = {
    "help": {
        "description": "Capability, method, schema, and protocol discovery.",
        "methods": {
            "list": "List registered service capabilities.",
            "describe": "Describe one method or the complete catalog.",
            "status": "Return runtime service status.",
        },
    },
    "config": {
        "description": "Configuration and target binding CRUD.",
        "methods": {
            "get": "Read effective configuration.",
            "schema": "Return configuration defaults/schema.",
            "targets.list": "List target bindings.",
            "targets.get": "Read one target binding.",
            "targets.create": "Create one target binding.",
            "targets.update": "Update one target binding.",
            "targets.delete": "Delete one target binding.",
        },
    },
    "worktree": {
        "description": "Git worktree resources and topology.",
        "methods": {
            "list": "List registered worktrees.",
            "get": "Read one worktree resource.",
            "create": "Create one worktree resource.",
            "remove": "Remove one worktree resource.",
            "init": "Initialize one bare project and its first worktree.",
        },
    },
    "check": {
        "description": "Read-only observation, planning, policy validation, and reports.",
        "methods": {
            "run": "Compute and validate one target plan without mutation.",
            "context": "Export bounded repository context.",
        },
    },
    "sync": {
        "description": "Freshness-guarded target write, re-observation, and verification.",
        "methods": {"run": "Check or apply one target sync."},
    },
}


class Runtime:
    """Long-lived runtime owner with one dispatcher and five service owners."""

    def __init__(self, runtime_root: Optional[Path] = None) -> None:
        self.runtime_root = (runtime_root or Path(__file__).resolve().parents[1]).resolve()
        context = RuntimeContext(self.runtime_root)
        self.dispatcher = RpcDispatcher()
        self.services = {
            "help": HelpService(CATALOG),
            "config": ConfigService(context),
            "worktree": WorktreeService(context),
            "check": CheckService(context),
            "sync": SyncService(context),
        }
        self.services["help"].bind_services(self.services)
        for service in self.services.values():
            self.dispatcher.register(service)

    def dispatch(self, request: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        return self.dispatcher.dispatch(request)

    def close(self) -> None:
        for name in list(self.services):
            self.dispatcher.unregister(name)
