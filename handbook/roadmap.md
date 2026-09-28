---
tags: [handbook, roadmap, fault-tolerance]
description: "sync-worktree 的 JSON-RPC service alignment 與 fault-tolerance correction cycle。"
version: 3
---

# Roadmap

[[README]] · [[rpc-service-model]] · [[operations]] · [[reporting]] · [[recovery]]

## Completed Cycles

- 0.5.12：persistent data ownership 收斂為 `config` 與 `report`。
- 0.5.19：五個 service namespace 與標準 JSON-RPC 2.0 runtime route 建立。
- 2026-09-28：CLI 收斂為 `help`、`config`、`worktree`、`check`、`sync`；舊 command-named entrypoints quarantine。

## Current Correction Cycle: Review Fixes

| phase | target | acceptance meaning |
|---|---|---|
| freshness/state | stable `plan_hash`、verified `file_hashes` persistence | check result can safely gate sync and tracked-only planning remains continuous |
| protocol/CLI | one JSON-RPC error document and notification suppression | machine callers receive valid JSON-RPC 2.0 behavior |
| resource safety | config update preservation and project-root path containment | resource writes do not silently erase fields or escape ownership boundary |
| deployment | bundle includes `cli`, `rpc`, `runtime`, and domain modules | produced bundle starts at its real CLI boundary |
| documentation | active docs describe only five service interfaces | implementation, handbook, and examples do not diverge |
| acceptance | focused regressions plus full and bundle checks | fixed commit has bounded evidence for every review finding |

## Non-Goals

- 不以 generic rsync 取代 Git worktree semantics。
- 不預設 dump full repository context。
- 不新增 durable owner。
- 不把 target worktree 當 source of truth。
- 不恢復平行的 `inspect`、`doctor`、`explain`、`apply`、`target` command/RPC entry。
- 不在 CLI/contract boundary 清楚前加入 daemon 或其他 Git operation。
