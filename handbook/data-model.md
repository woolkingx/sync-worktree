---
tags: [handbook, architecture, data-model]
description: "sync-worktree 的 durable data owners 與 transient transform objects。"
version: 2
---

# Data Model

[[README]] · [[system-model]] · [[rpc-service-model]] · [[config]] · [[reporting]] · [[recovery]]

## Service Owners and Durable Data

Service owner 與 durable data owner 是兩個不同層次：

| service owner | durable data/object boundary |
|---|---|
| `ConfigService` | `config`：user/team intent、binding、policy、preferences |
| `WorktreeService` | worktree resource facts 與 lifecycle；live facts 不取代 config truth |
| `CheckService` | transient `SyncPlan`、validation 與 `report` projection |
| `SyncService` | execution `Result` 與 verification evidence；不新增 durable owner |
| `HelpService` | 無 domain durable data，只提供 contract discovery |

## Persistent Owners

| owner | data | meaning |
|---|---|---|
| `config` | targets, roles, filters, policy enablement, report budget, command style, workflow preferences | user/team intent 與 command suggestion constraints |
| `report` | status, reason, summary, risks, recommendation, commands, workflow, recovery, evidence, optional full trace pointer | AI-facing bounded product projection；不等於 service owner |

## Transient Transform Objects

| object | submodule | meaning |
|---|---|---|
| `TopologyContext` | Git/topology | detected mode, root, internal dir, current worktree, branch |
| `SyncPlan` | planner | candidate file actions for sync workflow |
| `PolicyContext`, `ValidationSummary` | checker | config-driven pass/fail/risk projection |
| `Decision`, `Result` | executor | execution request and returned evidence |

這些 object 不因存在於 runtime 就成為新的 durable owner。

## Target Report Shape

```json
{
  "status": "ready|blocked|warning|applied|failed",
  "reason": "target_dirty|policy_block|ready_to_apply|...",
  "summary": "short state summary",
  "risks": [],
  "recommendation": "one preferred next move",
  "commands": [],
  "workflow": [],
  "recovery": {
    "mode": "observe_only|safe_auto_repair|approval_required|never_auto_repair",
    "allowed_actions": [],
    "retry_budget": 0,
    "rerun": null,
    "reobserve": null,
    "stop": true,
    "escalation_owner": null
  },
  "evidence": {},
  "full_trace": null
}
```

Recovery 是 `report` projection，不是第三個 persistent owner；欄位 target contract 尚需 runtime implementation 與 tests 證明。
