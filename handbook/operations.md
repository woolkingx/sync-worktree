---
tags: [handbook, contract, operations, cli]
description: "sync-worktree RPC service、JSON-RPC 2.0 CLI interface、write boundary 與 recovery gate。"
version: 2
---

# Operations

[[README]] · [[rpc-service-model]] · [[agent-interface]] · [[reporting]] · [[recovery]] · [[policies]]

## Boundary Invariant

```text
CLI parser/renderer
  -> JSON-RPC 2.0 request/response
  -> runtime dispatcher/service owner
  -> JSON-RPC 2.0 result
  -> CLI output
```

CLI 不得直接呼叫 planner、policy、reporting、executor 或任何 service submodule；它只轉換 interface input/output，業務決策只存在 runtime。


| service | responsibility | boundary |
|---|---|---|
| `help` | discover namespace、schema、state、error、version | read-only |
| `config` | config CRUD、target binding、roles、policies、preferences | config write |
| `worktree` | worktree CRUD、identity、path/branch/topology relation | worktree resource write |
| `check` | observe facts、build transient plan、validate policy、return report | read-only |
| `sync` | consume checked plan、execute、re-observe、verify result | only target-content write boundary |

公開 workflow 只保留：

```text
help
  -> config / worktree
  -> check
  -> sync
```

`plan` 是 `check` 產生的 transient object；report、context、verification、recovery 都是 service result 或 internal phase，不形成平行入口。

## CLI Surface

CLI 只有五個 service 入口，所有命令都直接投影成同名 JSON-RPC method；不保留平行的 `inspect`、`doctor`、`explain`、`apply`、`target` command。

| CLI service | JSON-RPC method family |
|---|---|
| `help` | `help.*` |
| `config` | `config.*` |
| `worktree` | `worktree.*` |
| `check` | `check.*` |
| `sync` | `sync.*` |


## Recovery Gate

This is the target contract for the recovery cycle; the current runtime does not yet claim full adoption.

```text
fault observed
  -> classify state/reason/severity
  -> expose evidence and allowed actions
  -> safe_auto_repair within retry budget, or approval/stop
  -> re-observe live state
  -> verify expected transition
  -> continue, stop, or escalate
```

修復命令成功不等於 recovery 成功；後續 report 必須由 fresh topology、config、target 與 execution facts 建立。

## Execution Gate

```text
check.run / sync.run without apply:
  detect topology
  load config
  compute transform-local plan
  validate policies
  build bounded report
  stop before write

sync.run with apply:
  require approval
  verify plan hash and source freshness
  execute approved plan
  re-observe target and persisted state
  report success only after expected transition is verified
```

## Stop Conditions

- topology unsupported、contradictory 或 unknown：停止，不 apply。
- target dirty 且包含 user-owned changes：不要自動 clean、stash、commit 或 reset。
- report/context stale：重新產生，不套用舊 decision。
- partial failure 或 verification disagreement：保留 evidence，停止盲目 retry。
- release/public publication：走獨立 release gate，不由 self-repair 越權。
