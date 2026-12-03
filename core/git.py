"""Unified Git adapter and command wrappers."""

import subprocess
from pathlib import Path
from typing import List, Optional, Tuple

from .exceptions import GitCommandError


class GitAdapter:
    """Single owner boundary for Git CLI invocation, parsing, and worktree plumbing."""

    def __init__(self, cwd: Optional[Path] = None, timeout: int = 30) -> None:
        self.cwd = cwd
        self.timeout = timeout

    def run(
        self,
        *args: str,
        cwd: Optional[Path] = None,
        timeout: Optional[int] = None,
    ) -> str:
        """Run git command and return stripped stdout; raise GitCommandError on failure."""
        target_cwd = cwd if cwd is not None else self.cwd
        effective_timeout = timeout if timeout is not None else self.timeout
        try:
            result = subprocess.run(
                ["git", *args],
                cwd=target_cwd,
                capture_output=True,
                text=True,
                timeout=effective_timeout,
            )
            if result.returncode != 0:
                detail = result.stderr.strip() or result.stdout.strip()
                raise GitCommandError(f"git {' '.join(args)} failed: {detail}")
            return result.stdout.strip()
        except subprocess.TimeoutExpired as exc:
            raise GitCommandError(f"git command timed out: {exc}") from exc
        except FileNotFoundError as exc:
            raise GitCommandError("git command not found (is Git installed?)") from exc

    def try_run(
        self,
        *args: str,
        cwd: Optional[Path] = None,
        timeout: Optional[int] = None,
    ) -> Tuple[bool, str]:
        """Run git command and return (success, stripped stdout)."""
        target_cwd = cwd if cwd is not None else self.cwd
        effective_timeout = timeout if timeout is not None else self.timeout
        try:
            result = subprocess.run(
                ["git", *args],
                cwd=target_cwd,
                capture_output=True,
                text=True,
                timeout=effective_timeout,
            )
            return result.returncode == 0, result.stdout.strip()
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return False, ""

    def rev_parse_head(self, worktree: Optional[Path] = None) -> str:
        """Return HEAD commit SHA for a worktree."""
        return self.run("rev-parse", "HEAD", cwd=worktree)

    def current_branch(self, worktree: Optional[Path] = None) -> Optional[str]:
        """Return current branch name, or None when detached/unavailable."""
        ok, branch = self.try_run("branch", "--show-current", cwd=worktree)
        return branch if ok and branch else None

    def branch_exists(self, branch: str, cwd: Optional[Path] = None) -> bool:
        """Return True iff refs/heads/<branch> exists."""
        ok, _ = self.try_run("show-ref", "--verify", "--quiet", f"refs/heads/{branch}", cwd=cwd)
        return ok

    def parse_worktrees(self, git_common: Optional[Path] = None) -> List[dict]:
        """Parse `git worktree list --porcelain` into structured non-bare entries."""
        ok, output = self.try_run("worktree", "list", "--porcelain", cwd=git_common)
        if not ok or not output:
            return []

        worktrees: List[dict] = []
        current: dict = {}
        for line in output.splitlines() + [""]:
            if not line:
                if current and not current.get("bare"):
                    worktrees.append(current)
                current = {}
            elif line == "bare":
                current["bare"] = True
            elif line.startswith("worktree "):
                current["path"] = Path(line.split(" ", 1)[1])
            elif line.startswith("HEAD "):
                current["head"] = line.split(" ", 1)[1]
            elif line.startswith("branch "):
                ref = line.split(" ", 1)[1]
                current["branch"] = ref.removeprefix("refs/heads/") if ref.startswith("refs/heads/") else ref
        return worktrees

    def resolve_worktree(self, name: str, git_common: Optional[Path] = None) -> Optional[Path]:
        """Resolve worktree branch or directory name to its filesystem path."""
        for wt in self.parse_worktrees(git_common):
            if wt.get("branch") == name or wt["path"].name == name:
                return wt["path"]
        return None

    def create_empty_root_commit(self, message: str = "init", cwd: Optional[Path] = None) -> str:
        """Create a 0-parent commit pointing to the empty tree and return its SHA."""
        empty_tree = self.run("hash-object", "-t", "tree", "/dev/null", cwd=cwd)
        return self.run("commit-tree", empty_tree, "-m", message, cwd=cwd)

    def add_worktree(
        self,
        path: Path,
        branch: str,
        *,
        source: Optional[str] = None,
        new_branch: bool = False,
        cwd: Optional[Path] = None,
    ) -> None:
        """Add a linked worktree, optionally creating a new branch from source."""
        args: List[str] = ["worktree", "add"]
        if new_branch:
            args.extend(["-b", branch, str(path)])
            if source:
                args.append(source)
        else:
            args.extend([str(path), branch])
        self.run(*args, cwd=cwd)

    def remove_worktree(
        self,
        path: Path,
        *,
        force: bool = False,
        cwd: Optional[Path] = None,
    ) -> None:
        """Remove a linked worktree."""
        args = ["worktree", "remove"]
        if force:
            args.append("--force")
        args.append(str(path))
        self.run(*args, cwd=cwd)

    def create_branch(self, branch: str, start_point: str, cwd: Optional[Path] = None) -> None:
        """Create a branch at the specified start_point."""
        self.run("branch", branch, start_point, cwd=cwd)

    def stage_all(self, cwd: Optional[Path] = None) -> None:
        """Stage all working tree changes."""
        self.run("add", "-A", cwd=cwd)

    def commit(self, message: str, cwd: Optional[Path] = None) -> str:
        """Create a commit and return the resulting HEAD SHA."""
        self.run("commit", "-m", message, cwd=cwd)
        return self.rev_parse_head(cwd)


_DEFAULT_GIT = GitAdapter()


def git_run(*args, cwd=None, timeout=30) -> str:
    """Run git command, return stdout. Raises GitCommandError on failure."""
    return _DEFAULT_GIT.run(*args, cwd=cwd, timeout=timeout)


def git_try(*args, cwd=None, timeout=30) -> Tuple[bool, str]:
    """Run git command, return (success, stdout)."""
    return _DEFAULT_GIT.try_run(*args, cwd=cwd, timeout=timeout)


def git_revparse_head(cwd: Path) -> str:
    """Get the current HEAD commit SHA of a worktree."""
    return _DEFAULT_GIT.rev_parse_head(cwd)


def git_tracked_files(cwd: Path) -> List[Path]:
    """Get all tracked files (git ls-files)."""
    output = _DEFAULT_GIT.run("ls-files", cwd=cwd)
    if not output:
        return []
    return sorted(Path(line) for line in output.split("\n") if line)


def git_status_porcelain(cwd: Path) -> List[str]:
    """Get git status --porcelain output as list of lines."""
    ok, output = _DEFAULT_GIT.try_run("status", "--porcelain", cwd=cwd)
    return output.splitlines() if ok and output else []


def git_diff_name_status(cwd: Path, commit_a: str, commit_b: str = "HEAD") -> List[Tuple[str, Path]]:
    """Get diff between two commits as (status, filename) tuples."""
    output = _DEFAULT_GIT.run("diff-index", "--name-status", commit_a, commit_b, cwd=cwd)
    result: List[Tuple[str, Path]] = []
    for line in output.splitlines():
        if not line:
            continue
        parts = line.split("\t", 1)
        if len(parts) == 2:
            status, filename = parts
            result.append((status, Path(filename)))
    return result


def git_check_ignore(files: List[Path], cwd: Path) -> set:
    """Check which files are ignored by git and return matching relative paths."""
    if not files:
        return set()
    input_data = "\n".join(str(f) for f in files)
    result = subprocess.run(
        ["git", "check-ignore", "--stdin"],
        input=input_data,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if result.returncode == 0 and result.stdout:
        return set(result.stdout.strip().splitlines())
    return set()


def git_branch_exists(cwd: Path, branch: str) -> bool:
    """Check if a branch exists in the repository."""
    return _DEFAULT_GIT.branch_exists(branch, cwd=cwd)


def git_current_branch(worktree: Path) -> Optional[str]:
    """Get current branch name (or None if in detached HEAD)."""
    return _DEFAULT_GIT.current_branch(worktree)


def git_parse_worktrees(git_common: Path) -> List[dict]:
    """Parse `git worktree list --porcelain` into structured data."""
    return _DEFAULT_GIT.parse_worktrees(git_common)


def git_resolve_worktree(name: str, git_common: Path) -> Optional[Path]:
    """Resolve worktree name to its filesystem path."""
    return _DEFAULT_GIT.resolve_worktree(name, git_common)
