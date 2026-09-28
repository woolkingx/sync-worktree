---
tags: [handbook, architecture, rpc, service]
description: "sync-worktree 五個 RPC service namespace、owner 與 module 邊界。"
version: 1
---

# RPC Service Model

[[README]] · [[system-model]] · [[data-model]] · [[agent-interface]] · [[operations]] · [[roadmap]]

## Canonical Surface

AI-facing product surface 先固定為五個 RPC service namespace：

```text
help
config
worktree
check
sync
```

這五個 namespace 是公開入口分類，不等於每個內部 class 或 module。CLI 只是 JSON-RPC 2.0 interface adapter；runtime service contract 是唯一 canonical execution direction。

## JSON-RPC 2.0 Boundary

Protocol 使用標準 JSON-RPC 2.0；本專案不自造另一套 wire envelope。OpenRPC 只作 optional method/schema discovery projection，`help` service 不另創 protocol。

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "check.run",
  "params": {
    "target": "release"
  }
}
```

成功 response：

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "state": "ready",
    "reason_code": "ready_to_sync",
    "evidence": {}
  }
}
```

失敗 response 使用 JSON-RPC error shape；project domain details 放在 `error.data`，不要另造 `RpcResult` protocol：

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "error": {
    "code": -32602,
    "message": "Invalid params",
    "data": {
      "reason_code": "target_missing"
    }
  }
}
```

`state`、`reason_code`、`evidence`、`recovery`、`plan_hash` 與 `verification` 是 domain result；`jsonrpc`、`id`、`method`、`params`、`result`、`error` 是 protocol boundary。

## Minimal Method Surface

| service | minimum methods | meaning |
|---|---|---|
| `help` | `help.list`, `help.describe` | discover services、schema、state、error、version |
| `config` | `config.get`, `config.create`, `config.update`, `config.delete` | config CRUD；不讀 live facts、不執行 sync |
| `worktree` | `worktree.get`, `worktree.create`, `worktree.update`, `worktree.delete` | worktree resource CRUD；不偷偷寫 policy intent |
| `check` | `check.run` | observe、build transient plan、validate policy、回傳 bounded report |
| `sync` | `sync.run` | consume checked plan、execute、re-observe、verify、回傳 result/recovery |

`plan` 不列入 method surface；它是 `check.run` 的 result object。`inspect`、`explain`、`doctor`、`apply`、`verify`、`recover` 也不列入平行 service。

## Module Layout Blueprint

實作目錄以 runtime service owner 為第一層；`rpc/` 只處理 JSON-RPC 2.0 protocol，`cli/` 只做 interface conversion，次模組依「資料／流程／外部 adapter」分層，不以歷史 CLI command 分包。

```text
cli/
  parser.py             # CLI syntax -> JSON-RPC 2.0 request
  renderer.py           # JSON-RPC 2.0 response -> human/JSON output

rpc/
  envelope.py           # JSON-RPC 2.0 request/result/error projection
  dispatcher.py         # protocol dispatch into runtime
  errors.py             # standard protocol errors + domain error data

runtime/
  entrypoint.py         # one request -> one result runtime boundary
  registry.py           # service registration/lifecycle/stats
  services/
    help/
      service.py
      catalog.py
      schemas.py

    config/
      service.py
      store.py
      schema.py
      validator.py

    worktree/
      service.py
      topology.py
      resource.py
      git_adapter.py

    check/
      service.py
      observation.py
      planner.py
      policy_gate.py
      report_builder.py

    sync/
      service.py
      freshness.py
      executor.py
      verifier.py
      recovery.py

infra/
  filesystem.py          # filesystem calls
  process.py              # subprocess boundary
```


這是 module blueprint，不是要求一次搬完的 source tree；現有 `config/`、`core/`、`planner/`、`policy/`、`reporting/`、`executor/`、`cli/` 先依 owner mapping 漸進投影到上述邊界。

## Submodule Ownership Rules

| submodule | owner | rule |
|---|---|---|
| RPC envelope/dispatcher/errors | RPC boundary | 只處理 routing、schema、lifecycle、stats；不讀 config 或 Git internals |
| config store/schema/validator | `ConfigService` | 只操作 config data；不讀 live topology、不執行 target mutation |
| topology/resource/git adapter | `WorktreeService` | 讀寫 worktree resource；adapter 不擁有 durable product truth |
| observation/planner/policy/report builder | `CheckService` | 只讀 facts/config，產生 transient plan 與 report，不寫 target content |
| freshness/executor/verifier/recovery | `SyncService` | 只接受 checked contract，執行 approved mutation，完成 re-observe/verify |
| CLI/JSON adapters | adapter layer | 將外部輸入投影成 RPC request；不自行實作 domain decision |
| filesystem/process | infrastructure | 提供外部呼叫，不持有 service state 或產品規則 |

## Dependency Direction

```text
CLI parser/renderer
  -> JSON-RPC 2.0 request/response
    -> rpc dispatcher
      -> runtime entrypoint/registry
        -> one service owner
          -> owner submodules
            -> infrastructure adapters
```

CLI 不得直接 import planner、policy、reporting 或 executor 來做業務決策；它只能把 interface input 轉成 JSON-RPC request，再把 JSON-RPC result 轉成 CLI output。

service 之間不得互相讀取對方的內部 module。跨 service 只交換 bounded contract：

```text
ConfigService  -> ConfigSnapshot
WorktreeService -> WorktreeFacts
CheckService   -> CheckResult { report, plan, plan_hash, evidence }
SyncService    -> SyncResult { state, evidence, verification, recovery }
```

`SyncService` 不 import `CheckService` 的 planner internals；它只接受 `CheckResult` 或等價的 checked contract。這避免 planner、policy、reporter 重新形成第二套 service boundary。


| service | owner responsibility | state boundary |
|---|---|---|
| `HelpService` | contract discovery、schema、method、state、error 與版本說明 | read-only |
| `ConfigService` | config CRUD、target binding、role、policy、report preference | config write |
| `WorktreeService` | worktree CRUD、identity、path/branch/topology relation、resource facts | worktree resource write |
| `CheckService` | observation、transient plan、policy validation、bounded report | read-only |
| `SyncService` | approved execution、re-observe、transition verification、result/recovery | 唯一 target-content write boundary |

Service owner 具 runtime identity、lifecycle 與可觀測 stats；它協調 object、adapter 與其他 service，但不複製別人的 durable truth。

## Internal Objects and Modules

```text
HelpService
  -> contract/schema discovery

ConfigService
  -> config/rule.py
  -> config/setting.py
  -> config/loader.py

WorktreeService
  -> core/topology.py
  -> core/git.py
  -> worktree resource adapter

CheckService
  -> planner/                 SyncPlan (transient object)
  -> policy/                  ValidationSummary (transient object)
  -> reporting/advisor.py     decision projection
  -> reporting/ai_context.py  bounded/full context projection
  -> reporting/json_reporter.py

SyncService
  -> executor/git.py
  -> execution result object
  -> re-observation and verification through WorktreeService
```

`report` 是 AI-facing output object，由 `CheckService` 或 `SyncService` 投影；不是第六個 service owner。`SyncPlan`、policy context、validation summary、decision、result 都是 bounded object，不新增 durable owner。

## Method Boundary

第一版不把內部 lifecycle 暴露成平行入口：

```text
plan    -> CheckService 的 transient object
inspect -> check result 的 bounded projection
explain -> check result 的 evidence/detail
apply   -> SyncService execution phase
verify  -> SyncService final phase
recover -> check/sync result 的 recovery projection
doctor  -> help 或 check 的 preflight projection
```

主流程是：

```text
config + worktree facts
  -> check
  -> sync
```

`check` 產生 `plan_hash` 與 observation evidence；`sync` 必須驗證 freshness、執行 approved plan，並在回報 success 前完成 re-observe 與 expected-transition verification。

## Ownership Invariants

- `ConfigService` 擁有 user/team intent；不讀 live Git facts，也不執行 sync。
- `WorktreeService` 擁有實際 worktree resource lifecycle；不擁有 policy intent 或 report truth。
- `CheckService` 只讀取 facts/config 並產生 plan、validation、report；不得寫 target content。
- `SyncService` 是唯一 target-content write boundary；不得跳過 freshness、approval 或 verification。
- `GitAdapter`、filesystem adapter 與 CLI adapter 是 infrastructure/adapter，不是產品 service owner。
- `worktree` resource CRUD 與 config target binding 必須分開；不得由單一入口偷偷同時擁有兩份 truth。

## Runtime Adoption

runtime 已採用唯一 canonical route；CLI 只提供五個 service 入口：

```text
help     -> HelpService
config   -> ConfigService
worktree -> WorktreeService
check    -> CheckService
sync     -> SyncService
```

`inspect`、`explain`、`doctor`、`apply`、`target` 不再是 CLI 或 RPC entry；其語義已收斂至上述 service method/result。
