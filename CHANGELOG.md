# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.6.0] - 2026-12-04

### Added

- Canonical JSON-RPC 2.0 runtime surface with five service owners (`help`, `config`, `worktree`, `check`, `sync`), freshness-guarded `plan_hash` replay, and post-sync verification.
- `GitAdapter` (`core/git.py`), `SyncStateStore` (`core/state.py`), `CheckResult` (`runtime/services/check.py`), and `PlanComputationError` (`core/exceptions.py`) domain boundaries.

### Changed

- `RuleConfig` now owns target CRUD (`upsert_target`, `delete_target`) and validated persistence (`save`).
- `GitExecutor`, `WorktreeService`, `SyncService`, `planner`, and `reporting/ai_context` route Git and verification-state operations through `GitAdapter` and `SyncStateStore`.

### Fixed

- `worktree.create` now defaults to creating a blank 0-parent orphan worktree unless `--source` is explicitly provided or the branch already exists, preventing history and file leakage.
- `GitAdapter.branch_exists` now uses `git show-ref --verify --quiet` instead of `git branch --list`.

## [0.5.19] - 2026-05-28

### Fixed

- `sync --target <name>` is now accepted as a deprecated compatibility alias for older agent templates while `sync <name>` remains canonical.
- Conflicting sync targets, such as `sync runner --target release`, now fail before execution.

### Changed

- Documented the sync target command boundary in README and handbook operations docs.

## [0.5.18] - 2026-05-22

### Added

- Added bounded `doctor --json` and `explain <target> --json` surfaces for agent preflight and decision explanation.
- Added `report_hash` metadata and `apply --verify-report` for stale report detection.

### Changed

- Default AI-facing `inspect`, `check --json`, and `sync --json` output now returns compact report contracts instead of full trace payloads.
- Updated the project primary description to "AI decision support for Git worktree operations with bounded reports."

### Fixed

- `sync --json` now stays machine-readable without human suffix output.
- `apply --verify-report` now fails closed when a decision omits `metadata.report_hash`.

## [0.5.10] - 2026-04-29

### Changed

- Updated the project primary description around the full context contract for AI-assisted worktree sync.

## [0.5.9] - 2026-04-29

### Fixed

- AI context now reports persisted `last_sync` metadata and per-worktree divergence counts.
- `apply --dry-run` now validates against live context instead of returning a summary stub.
- Policy validation now collects the full failed-check list instead of stopping at the first error.

### Changed

- Added `config show/schema` and `target add/remove` commands to the main CLI.
- Strengthened auto-fix command checks and extended decision hashes to 128 bits.

## [0.5.8] - 2026-04-29

### Fixed

- Sync state updates now degrade to a warning if the bare metadata area is read-only.

### Changed

- Aligned legacy `.bare/sync-worktree.json` with the bundle runtime deployment model.

## [0.5.7] - 2026-04-29

### Fixed

- `sync` now writes `sync-worktree.state.json` after successful deployment so planner state hashes stay current.
