---
tags: [handbook, contract, reporting, agent]
description: "report owner 的 bounded output、freshness 與 recovery projection。"
version: 1
---

# Report Owner

[[README]] · [[agent-interface]] · [[data-model]] · [[operations]] · [[recovery]] · [[policies]]

## Role

`report` 是 AI-facing product data。它必須短、精確、可操作、有界，告訴 agent 發生什麼、風險是什麼、下一步做什麼、哪些命令安全、何時重跑、何時停止。

## Current Fields

Current runtime 已使用或輸出的核心欄位：`status`、`reason`、`summary`、`risks`、`recommendation`、`commands`、`workflow`、`evidence`、`full_trace`、`meta.report_hash`。

## Target Recovery Contract

這是下一個 fault-tolerance cycle 的 target contract，不是目前所有 runtime path 已完成的欄位保證。Target report 必須把 observed facts 與 recovery guidance 分開：

```json
{
  "fault": {
    "state": "blocked_needs_remediation",
    "reason_code": "target_dirty",
    "severity": "error",
    "evidence": ["M README.md", "?? tmp.txt"]
  },
  "recovery": {
    "mode": "approval_required",
    "allowed_actions": ["review", "ask_user", "abort"],
    "retry_budget": 0,
    "rerun": "python3 sync_worktree.py check release --json",
    "reobserve": "read target status before rerun",
    "stop": true,
    "escalation_owner": "worktree owner"
  }
}
```

`message`、`summary`、`recommendation` 是解釋文字，不能成為唯一 routing signal。這個 target contract 不代表 runtime 已完成採用。

## Context Budget

Default report 必須 compact；full file lists 與 full trace 只在明確 `--full` 時出現。不能要求 agent 先讀大 dump 才能做基本 recovery。

## Freshness

Default report wrapper 應帶 deterministic `report_hash`。`sync.run` 可驗證 `plan_hash`；full context hash 僅供 `check.context` 的 context workflow。stale report 不得進入 sync apply。

## Output Boundary

- JSON stdout 必須可被 parser 讀取，不混入 human suffix、emoji 或 stack trace。
- stderr 可放 diagnostics、deprecation warning 或 runtime error，但不得污染 JSON stdout。
- partial failure 必須說明 completed actions、incomplete actions、remaining risk 與 next safe observation。
