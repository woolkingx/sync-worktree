"""Git worktree resource service owner."""

import subprocess
from dataclasses import asdict
from pathlib import Path
from typing import Any, Mapping

from core.git import git_resolve_worktree
from rpc.dispatcher import RpcService
from rpc.errors import INVALID_PARAMS, RpcBoundaryError

from runtime.services.base import RuntimeContext, params_object


class WorktreeService(RpcService):
    namespace = "worktree"

    def __init__(self, context: RuntimeContext) -> None:
        super().__init__()
        self._context = context

    def methods(self) -> Mapping[str, Any]:
        return {
            "list": self.list,
            "get": self.get,
            "create": self.create,
            "remove": self.remove,
            "init": self.init,
        }

    def _parse(self, git_internal: Path) -> list[dict]:
        result = subprocess.run(
            ["git", "worktree", "list", "--porcelain"],
            cwd=git_internal,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or "git worktree list failed")
        entries: list[dict] = []
        current: dict = {}
        for line in result.stdout.splitlines() + [""]:
            if not line:
                if current and not current.get("bare"):
                    entries.append(current)
                current = {}
            elif line == "bare":
                current["bare"] = True
            elif line.startswith("worktree "):
                current["path"] = line.split(" ", 1)[1]
            elif line.startswith("HEAD "):
                current["head"] = line.split(" ", 1)[1]
            elif line.startswith("branch "):
                current["branch"] = line.split(" ", 1)[1].removeprefix("refs/heads/")
        return entries

    def list(self, params: Any) -> dict:
        values = params_object(params)
        topology = self._context.topology(values)
        return {"project_root": str(topology.project_root), "worktrees": self._parse(topology.git_internal)}

    def get(self, params: Any) -> dict:
        values = params_object(params)
        topology = self._context.topology(values)
        name = self._context.require_string(values, "name")
        path = git_resolve_worktree(name, topology.git_internal)
        if path is None:
            raise RpcBoundaryError(INVALID_PARAMS, f"worktree not found: {name}")
        for item in self._parse(topology.git_internal):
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
        if git_resolve_worktree(name, topology.git_internal) is not None:
            raise RpcBoundaryError(INVALID_PARAMS, f"worktree already exists: {name}")
        if path.exists():
            raise RpcBoundaryError(INVALID_PARAMS, f"path already exists: {path}")
        source = values.get("source") or topology.current_branch or "master"
        branch_exists = subprocess.run(
            ["git", "show-ref", "--verify", "--quiet", f"refs/heads/{name}"],
            cwd=topology.git_internal,
            check=False,
        ).returncode == 0
        command = ["git", "worktree", "add", str(path), name]
        if not branch_exists:
            command = ["git", "worktree", "add", "-b", name, str(path), str(source)]
        result = subprocess.run(command, cwd=topology.git_internal, capture_output=True, text=True, check=False)
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or "git worktree create failed")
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
        command = ["git", "clone", "--bare", str(values["url"]), str(bare)] if values.get("url") else ["git", "init", "--bare", str(bare)]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or "git bare repository initialization failed")
        if not values.get("url"):
            tree = subprocess.run(["git", "hash-object", "-t", "tree", "/dev/null"], cwd=bare, capture_output=True, text=True, check=False)
            if tree.returncode != 0:
                raise RuntimeError(tree.stderr.strip() or "git tree initialization failed")
            commit = subprocess.run(["git", "commit-tree", tree.stdout.strip(), "-m", "init"], cwd=bare, capture_output=True, text=True, check=False)
            if commit.returncode != 0:
                raise RuntimeError(commit.stderr.strip() or "git seed commit failed")
            update = subprocess.run(["git", "update-ref", f"refs/heads/{branch}", commit.stdout.strip()], cwd=bare, capture_output=True, text=True, check=False)
            if update.returncode != 0:
                raise RuntimeError(update.stderr.strip() or "git branch initialization failed")
        worktree = project / branch
        add = subprocess.run(["git", "-C", str(bare), "worktree", "add", str(worktree), branch], capture_output=True, text=True, check=False)
        if add.returncode != 0:
            raise RuntimeError(add.stderr.strip() or "git master worktree initialization failed")
        rule_path = bare / "rule.config.json"
        if not rule_path.exists():
            from config.rule import RuleConfig
            import json
            rule_path.write_text(json.dumps(asdict(RuleConfig.default()), indent=2, ensure_ascii=False) + "\n")
        return {"project_root": str(project), "bare_path": str(bare), "worktree": str(worktree), "branch": branch, "config": str(rule_path)}

    def remove(self, params: Any) -> dict:
        values = params_object(params)
        topology = self._context.topology(values)
        name = self._context.require_string(values, "name")
        path = git_resolve_worktree(name, topology.git_internal)
        if path is None:
            raise RpcBoundaryError(INVALID_PARAMS, f"worktree not found: {name}")
        command = ["git", "worktree", "remove"]
        if values.get("force"):
            command.append("--force")
        command.append(str(path))
        result = subprocess.run(command, cwd=topology.git_internal, capture_output=True, text=True, check=False)
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or "git worktree remove failed")
        return {"name": name, "path": str(path), "removed": True}
