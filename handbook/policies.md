---
tags: [handbook, architecture, policy, recovery]
description: "policy transform 如何把 config 與 facts 投影成 report risk 與 recovery guidance。"
version: 1
---

# Policies

[[README]] · [[data-model]] · [[config]] · [[reporting]] · [[recovery]] · [[operations]]

## Policy Position

Policy 是 config-driven checker submodule，不擁有 durable data。它讀取 config 與 current transform facts，將 risk、status、evidence 與 recovery guidance 投影到 `report`。

## Implemented Policies

| code | source | projection |
|---|---|---|
| `POL-TOP-001` | `policy/topology/role.py` | target role 不允許 operation 時產生 blocked risk |
| `POL-TOP-002` | `policy/topology/cleanliness.py` | target dirty 時產生 blocked risk 與 review/clean workflow |
| `POL-CON-001` | `policy/content/forbidden_paths.py` | forbidden path 進入 candidates 時產生 blocked risk 與 filter/config recommendation |

## Enablement

`RuleConfig.policies` 以 exact code 或 wildcard 啟用/停用 policy。policy enablement 是 config；policy result 是 report。

```json
{
  "policies": {
    "enabled": ["POL-TOP-*", "POL-CON-*", "POL-SEC-*"],
    "disabled": []
  }
}
```

## Recovery Projection

Policy result 不只是 pass/fail。blocked policy 必須能提供 fault code、severity、evidence、allowed actions、recovery class、rerun、stop 與 escalation owner。Policy 可以 classify/recommend，但 report/decision boundary 才能決定 repair 是否允許；executor 負責 execution evidence。

Policy 不得把 blocked result 靜默轉成 auto-fix，也不得新增 durable policy state 來藏 runtime facts。
