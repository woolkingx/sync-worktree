---
tags: [handbook, architecture, sync-worktree]
description: "sync-worktree 的 canonical project truth、架構入口與閱讀順序。"
version: 2
---

# sync-worktree Handbook

## What

`sync-worktree` 是面向 AI agent 的 Git worktree decision support。它在任何 target write 前提供 bounded report、recommendation、commands、workflow 與 evidence；同步檔案只是其中一條 executable decision path。

## Why

Agent 可能把 bare repository、source worktree、release worktree 與 runner worktree 當成同一個平面目錄，因而在錯誤位置執行 Git 操作。系統以 topology facts、config、policy 與 report 把安全決策邊界顯式化。

## Who

- `config` owner：擁有 target、role、policy enablement、command style 與 report budget。
- `report` owner：擁有 AI-facing status、risk、recommendation、commands、workflow、evidence 與 recovery projection。
- topology、planner、policy、advisor、executor：transform 或 side-effect adapter，不擁有新的 durable product truth。
- worktree/release owner：擁有 source、runner、release projection 與公開發布邊界。

## When

本 handbook 適用於 agent 進入 repository、讀取五個 service、檢查 target、執行受 freshness/approval/verification 保護的 sync，以及處理 blocked/failed/stale/partial state。當 ownership、workflow meaning、boundary 或 invariant 改變時，先更新本 handbook，再進入 implementation plan。

## Where

- Canonical handbook：`handbook/`
- Agent interface：[[agent-interface]]
- System model：[[system-model]]
- RPC service model：[[rpc-service-model]]
- Data model：[[data-model]]
- Operations：[[operations]]
- Reporting：[[reporting]]
- Recovery model：[[recovery]]
- Policies：[[policies]]
- Config：[[config]]
- Roadmap：[[roadmap]]
- Runtime source：`sync_worktree.py` 與各 transform/adapter package

## Core Chain

```text
config
  -> Git/topology facts
  -> transform submodules
  -> bounded report
       state/status
       reason_code
       risks
       recovery
       recommendation
       commands
       workflow
       evidence
  -> approval gate
  -> optional sync execution
  -> re-observe
  -> verify, stop, or escalate
```

## Reading Order

1. [[system-model]]：理解問題、物件與核心不變式。
2. [[rpc-service-model]]：理解五個 RPC service namespace、owner 與 module 邊界。
3. [[agent-interface]]：理解 agent 應讀哪些輸出與不可自行推斷的邊界。
4. [[operations]]：理解 command/RPC 的 read-only/write semantics。
5. [[reporting]]：理解 bounded report 與 target contract。
6. [[recovery]]：理解 fault classification、bounded repair、re-observe 與 escalation。
7. [[policies]]：理解 policy 如何把風險投影到 report/recovery。
8. [[data-model]]、[[config]]：理解 durable owner 與 service owner 的分界。

## Current Status

- Runtime：已實作唯一 JSON-RPC 2.0 route，CLI 只有 `help`、`config`、`worktree`、`check`、`sync` 五個 service 入口。
- RPC service model：五個入口與 owner/module 對齊；`CheckService` read-only，`SyncService` 是唯一 target-content write boundary。
- Recovery：本 handbook 定義 blocked、stale、partial、failed、unsupported、contradictory state 的 recovery contract；每項 runtime adoption 由獨立測試證明。
- Publication：GitLab 已停用；公開遠端為 GitHub 與 Codeberg，僅從 `release` worktree 推送 `release` 分支。
