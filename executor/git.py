"""Git-based sync executor."""

import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional

from core.exceptions import GitCommandError, SyncAbortedError
from core.git import GitAdapter


class GitExecutor:
    """Execute sync plan using shutil + GitAdapter."""

    def __init__(self, git: Optional[GitAdapter] = None) -> None:
        self._git = git or GitAdapter()

    def apply(self, plan, settings, backup_branch: bool = None) -> Dict:
        """
        Execute the sync plan.

        Returns dict with stats: files_copied, files_deleted, backup_branch, commit_sha.
        """
        if backup_branch is None:
            backup_branch = settings.behavior.create_backup_branch

        dest = plan.dest
        source = plan.source

        backup_name = None
        if backup_branch:
            backup_name = self._create_backup(dest)

        try:
            # 1. Copy files (A + M)
            for rel in plan.actions['A'] + plan.actions['M']:
                src_file = source / rel
                dst_file = dest / rel
                dst_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_file, dst_file)

            # 2. Delete files (D)
            for rel in plan.actions['D']:
                dst_file = dest / rel
                if dst_file.exists():
                    dst_file.unlink()
                    self._remove_empty_parents(dst_file.parent, dest)

            # 3. Update Git index
            index_updated = True
            try:
                self._git.stage_all(cwd=dest)
            except GitCommandError as exc:
                message = str(exc)
                if "index.lock" in message or "Read-only file system" in message:
                    index_updated = False
                else:
                    raise

            # 4. (Optional) Commit
            commit_sha = None
            if settings.behavior.auto_commit:
                commit_msg = settings.behavior.commit_message_template.format(
                    target=plan.target_name,
                    source=plan.source.name if hasattr(plan.source, 'name') else str(plan.source),
                    commit=plan.source_commit[:8],
                    files=f"+{len(plan.actions['A'])} ~{len(plan.actions['M'])} -{len(plan.actions['D'])}"
                )
                commit_sha = self._git.commit(commit_msg, cwd=dest)

            return {
                "success": True,
                "files_copied": len(plan.actions['A']) + len(plan.actions['M']),
                "files_deleted": len(plan.actions['D']),
                "backup_branch": backup_name,
                "commit_sha": commit_sha,
                "index_updated": index_updated,
            }

        except Exception as exc:
            recovery_hint = (
                f" (recovery: git -C {dest} reset --hard {backup_name})"
                if backup_name
                else ""
            )
            raise SyncAbortedError(f"Sync execution failed: {exc}{recovery_hint}") from exc

    def _create_backup(self, dest: Path) -> str:
        """Create a unique backup branch with current HEAD."""
        current = self._git.rev_parse_head(dest)
        base = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
        for suffix in range(100):
            suffix_text = "" if suffix == 0 else f"-{suffix}"
            backup_name = f"backup-sync-{base}{suffix_text}"
            if not self._git.branch_exists(backup_name, cwd=dest):
                self._git.create_branch(backup_name, current, cwd=dest)
                return backup_name
        raise SyncAbortedError("unable to allocate a unique backup branch")

    def _remove_empty_parents(self, parent: Path, dest: Path) -> None:
        """Remove empty parent directories recursively."""
        while parent != dest and parent != parent.parent:
            try:
                next(parent.iterdir())
                break
            except StopIteration:
                try:
                    parent.rmdir()
                except OSError:
                    break
                parent = parent.parent
