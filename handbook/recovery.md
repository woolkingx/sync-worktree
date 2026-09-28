---
tags: [handbook, architecture, contract, recovery]
description: "fault-tolerance 與 bounded self-repair 的 canonical project truth。"
version: 1
---

# Recovery Model

[[README]] · [[system-model]] · [[agent-interface]] · [[operations]] · [[reporting]] · [[policies]]

## Truth Transition

| item | accepted meaning |
|---|---|
| current truth | Report 已有 status、reason、risks、recommendation、commands、workflow、evidence；recovery guidance 尚未在所有 fault path 統一成一級 contract。 |
| target truth | 每個 predictable fault 都進入 bounded recovery state：observe、classify、repair/approval、re-observe、verify，然後 continue、stop 或 escalate。 |
| owner | `report` 擁有 AI-facing recovery projection；policy transform 負責分類；executor 回傳 execution evidence；user/worktree owner 批准 user-owned state 變更。 |
| boundary | 不新增第三個 durable owner；不授權 reset、destructive cleanup、release push 或 public publication。 |
| applicability | 適用於 `help`、`check`、`sync` 的 blocked、stale、partial、failed、unsupported、contradictory state。 |
| canonical location | 本 note 定義 project truth；runtime schema/implementation 由 source owner 負責，reusable procedure 由 skill/plan 負責。 |
| proof route | 先驗證 handbook target，再由 coding owner 實作，由 testing owner 對固定狀態做 recovery acceptance。 |

## Canonical Recovery Loop

```text
observe live state
  -> classify fault or readiness
  -> select bounded action
  -> approve or execute permitted repair
  -> re-observe live state
  -> verify expected transition
  -> continue, stop, or escalate
```

修復命令回傳成功不等於 system transition 成功；成功需要 fresh observation 與 expected transition evidence。

## Recovery Classes

| class | meaning | behavior |
|---|---|---|
| `observe_only` | 需要重新讀 topology、config、report 或 target | 只讀，不 mutate |
| `safe_auto_repair` | bounded、idempotent、reversible、無 data loss | 可自動執行，但必須 re-observe/verify |
| `approval_required` | 會改 user data、Git history、target contents 或 ownership state | 停止並取得 owner approval |
| `never_auto_repair` | destructive、public 或超出 decision scope | 永不自動執行，停止並升級 |

## Fault Contract

```json
{
  "state": "blocked_needs_remediation",
  "reason_code": "target_dirty",
  "severity": "error",
  "evidence": ["M README.md", "?? tmp.txt"],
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

## Retry and Stop Rules

- 只重試 named action，且不得超過 `retry_budget`。
- 同一 fault 不得無限 retry。
- 每次 repair 後先 fresh observe，再決定 continue 或 stop。
- unknown、partial、stale、contradictory state 一律 fail closed。
- 不自動 reset、force overwrite、刪 user data、publish 或 push release。
- partial failure 必須保留 completed/incomplete actions、remaining risk 與 next safe observation。

## Escalation

| condition | owner | stop |
|---|---|---|
| topology/Git facts missing or contradictory | topology/runtime owner | 不 apply、不 mutate |
| target dirty 且有 user changes | user/worktree owner | 不自動 clean/stash/commit/reset |
| report/context stale | agent workflow | regenerate，不 apply stale decision |
| policy blocked | policy/config owner | follow named remediation 或 abort |
| execution partial failure/verification disagreement | execution/quality owner | preserve evidence，不 claim success |
| release/public publication | release/worktree owner | 走獨立 release gate |
