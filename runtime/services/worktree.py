"""Git worktree resource service owner."""

from pathlib import Path
from typing import Any, Mapping

from core.git import GitAdapter
from rpc.dispatcher import RpcService
from rpc.errors import INVALID_PARAMS, RpcBoundaryError

from runtime.services.base import RuntimeContext, params_object


class WorktreeService(RpcService):
    namespace = "worktree"

    def __init__(self, context: RuntimeContext, git: GitAdapter | None = None) -> None:
        super().__init__()
        self._context = context
        self._git = git or GitAdapter()

    def methods(self) -> Mapping[str, Any]:
        return {
            "list": self.list,
            "get": self.get,
            "create": self.create,
            "remove": self.remove,
            "init": self.init,
        }

    def _serialize_entries(self, git_internal: Path) -> list[dict]:
        return [
            {
                key: (str(val) if isinstance(val, Path) else val)
                for key, val in entry.items()
            }
            for entry in self._git.parse_worktrees(git_internal)
        ]

    def list(self, params: Any) -> dict:
        values = params_object(params)
        topology = self._context.topology(values)
        return {
            "project_root": str(topology.project_root),
            "worktrees": self._serialize_entries(topology.git_internal),
        }

    def get(self, params: Any) -> dict:
        values = params_object(params)
        topology = self._context.topology(values)
        name = self._context.require_string(values, "name")
        path = self._git.resolve_worktree(name, topology.git_internal)
        if path is None:
            raise RpcBoundaryError(INVALID_PARAMS, f"worktree not found: {name}")
        for item in self._serialize_entries(topology.git_internal):
            if Path(item.get("path", "")).resolve() == Path(path).resolve():
                return {"name": name, **item}
        return {"name": name, "path": str(path)}

    def create(self, params: Any) -> dict:
        values = params_object(params)
        topology = self._context.topology(values)
        name = self._context.require_string(values, "name")
        project_root = topology.project_root.resolve()
        requested_path = Path(values.get("path") or name)
        path = (project_root / requested_path if not requested_path.is_absolute() else requested_path).resolve()
        try:
            path.relative_to(project_root)
        except ValueError as exc:
            raise RpcBoundaryError(INVALID_PARAMS, f"worktree path must be inside project root: {path}") from exc
        if path == project_root:
            raise RpcBoundaryError(INVALID_PARAMS, "worktree path must be below project root")
        if self._git.resolve_worktree(name, topology.git_internal) is not None:
            raise RpcBoundaryError(INVALID_PARAMS, f"worktree already exists: {name}")
        if path.exists():
            raise RpcBoundaryError(INVALID_PARAMS, f"path already exists: {path}")

        explicit_source = values.get("source")
        if self._git.branch_exists(name, cwd=topology.git_internal):
            self._git.add_worktree(path, name, cwd=topology.git_internal)
        elif explicit_source:
            self._git.add_worktree(path, name, source=str(explicit_source), new_branch=True, cwd=topology.git_internal)
        else:
            empty_commit = self._git.create_empty_root_commit(
                f"init: empty worktree {name}",
                cwd=topology.git_internal,
            )
            self._git.add_worktree(path, name, source=empty_commit, new_branch=True, cwd=topology.git_internal)
        return {"name": name, "path": str(path), "branch": name}

    def init(self, params: Any) -> dict:
        values = params_object(params)
        raw_path = values.get("path")
        if not isinstance(raw_path, str) or not raw_path:
            raise RpcBoundaryError(INVALID_PARAMS, "path must be a non-empty string")
        project = Path(raw_path).expanduser().resolve()
        bare = project / ".bare"
        branch = values.get("branch") or "master"
        if bare.exists():
            raise RpcBoundaryError(INVALID_PARAMS, f".bare already exists: {bare}")
        project.mkdir(parents=True, exist_ok=True)
        if values.get("url"):
            self._git.run("clone", "--bare", str(values["url"]), str(bare))
        else:
            self._git.run("init", "--bare", str(bare))
            seed_commit = self._git.create_empty_root_commit("init", cwd=bare)
            self._git.run("update-ref", f"refs/heads/{branch}", seed_commit, cwd=bare)
        worktree = project / branch
        self._git.add_worktree(worktree, branch, cwd=bare)
        rule_path = bare / "rule.config.json"
        if not rule_path.exists():
            from config.rule import RuleConfig
            RuleConfig.default().save(rule_path)
        return {
            "project_root": str(project),
            "bare_path": str(bare),
            "worktree": str(worktree),
            "branch": branch,
            "config": str(rule_path),
        }

    def remove(self, params: Any) -> dict:
        values = params_object(params)
        topology = self._context.topology(values)
        name = self._context.require_string(values, "name")
        path = self._git.resolve_worktree(name, topology.git_internal)
        if path is None:
            raise RpcBoundaryError(INVALID_PARAMS, f"worktree not found: {name}")
        if path.resolve() == topology.cwd_worktree.resolve():
            raise RpcBoundaryError(INVALID_PARAMS, f"cannot remove active cwd worktree: {name}")
        self._git.remove_worktree(path, force=bool(values.get("force")), cwd=topology.git_internal)
        return {"name": name, "path": str(path), "removed": True}
