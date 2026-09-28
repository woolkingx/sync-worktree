---
tags: [handbook, agent, interface, contract]
description: "AI agent 使用 sync-worktree 的輸入、輸出與安全決策邊界。"
version: 2
---

# Agent Interface

[[README]] · [[system-model]] · [[rpc-service-model]] · [[operations]] · [[reporting]] · [[recovery]]

## Primary User

主要使用者是 AI agent。Human readability 只是共同 terminal/log/repository 的共享需求；agent surface 必須優先提供 bounded data、stable reason codes、explicit next actions、stale-state detection 與 clear write boundaries。

## Canonical Agent Surface

Agent 先透過 `help` 發現 contract，再使用五個 RPC namespace：

```text
help
config
worktree
check
sync
```

核心操作只保留：

```text
check -> sync
```

`check` 同時完成 observation、transient plan、policy validation 與 bounded report；`sync` 消費已檢查的 plan，執行後重新觀察並驗證。`inspect`、`explain`、`doctor`、`apply`、`verify`、`recover` 不再是平行 agent entry。


| agent question | surface | required evidence |
|---|---|---|
| What can I call? | `help` | namespace、method、schema、error/state contract |
| Can this target sync? | `check` | state、reason、plan、risk、write boundary |
| Why is it blocked? | `check` result detail | config、policy、fact evidence |
| Can I execute this checked result? | `sync` | plan freshness、approval、target identity |
| Did the transition complete? | `sync` result | re-observation、verification evidence、final state |
| How do I recover? | `check`/`sync` result | recovery mode、allowed actions、retry、stop、escalation |

## Canonical Agent Flow

```text
help
  -> config / worktree
  -> check
  -> approval when required
  -> sync
  -> re-observe and verify
  -> result or bounded recovery
```

Agent 不得從自由文字、exception string 或 command 名稱自行推斷 reset、clean、overwrite、publish、無限 retry 的權限。

## Output Boundary

- JSON stdout 是 machine contract，不混入 emoji、human suffix 或 stack trace。
- Human output 是閱讀 projection，不取代 JSON contract。
- Full context 是 opt-in supporting surface，不是預設 decision surface。
- Recovery guidance 必須明確區分 safe auto-repair、approval-required 與 never-auto-repair。
