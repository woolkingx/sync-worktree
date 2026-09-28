---
tags: [handbook, architecture, system-model]
description: "sync-worktree 的系統物件、關係與核心不變式。"
version: 2
---

# System Model

[[README]] · [[rpc-service-model]] · [[agent-interface]] · [[operations]] · [[recovery]]

## What

`sync-worktree` 給 AI agent 一份短而可操作的 Git decision report，避免 agent 把 bare repo、source、release、runner 當成同一個平面目錄。

## Architecture

```text
project root
  .bare/ or .git/
  source worktree or bundle
  target worktree
  rule.config.json
  setting.config.json

AI operation
  help / config / worktree / check / sync

canonical decision path
  config + worktree facts
    -> check
    -> bounded report + transient plan
    -> approved sync
    -> re-observe and verify
```

- `config` 定義 user/team intent 與 command style；由 `ConfigService` 擁有 CRUD。
- `worktree` 代表實際 Git resource 與 topology facts；由 `WorktreeService` 擁有 CRUD 與 resource lifecycle。
- `CheckService` 將 config + facts 轉成 transient plan、policy validation 與 bounded report。
- `SyncService` 在 approved boundary 執行並 re-observe/verify。
- `HelpService` 提供 machine-discoverable contract；不擁有 domain state。
- `report` 是 agent 的 decision surface，不是平行 service owner。

## Service Ownership

公開 RPC namespace 與 runtime service owner 一一對齊：

```text
help       -> HelpService
config     -> ConfigService
worktree   -> WorktreeService
check      -> CheckService
sync       -> SyncService
```

## Fault Tolerance Invariant

當 facts missing、stale、contradictory、partial 或 failed 時，系統必須：

```text
observe
  -> classify
  -> bounded repair or approval
  -> re-observe
  -> verify
  -> continue / stop / escalate
```

修復命令回傳成功不等於系統 transition 成功；成功必須由 fresh observation 與 expected transition 證明。

## Ownership Boundary

| owner/object | owns | must not own |
|---|---|---|
| `ConfigService` / `config` | config CRUD、target binding、roles、policies、preferences | live Git facts、plan、execution evidence |
| `WorktreeService` / `worktree` | actual worktree resource lifecycle、identity、topology relation | policy intent、report truth |
| `CheckService` | observation projection、transient plan、policy validation、bounded report | target-content writes、durable duplicate schemas |
| `SyncService` | approved execution、re-observe、transition verification、result projection | config truth、unapproved mutation |
| `HelpService` | contract/schema discovery | domain state |
| `report` | AI-facing status、risk、recovery、evidence | hidden config、private reasoning |
| Git/topology adapter | current facts and external calls | durable product truth |

`SyncPlan`、`PolicyContext`、`ValidationSummary`、`Decision` 與 `Result` 都是 bounded objects，不是 service owners。

## Non-Goals

- 不以 generic rsync 取代 Git worktree semantics。
- 不預設輸出 full repository context。
- 不把 target worktree 當 source of truth。
- 不在 command/contract boundary 尚未清楚前加入 daemon 或其他 Git operation。
