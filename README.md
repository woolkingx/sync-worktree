# sync-worktree

AI decision support for Git worktree operations with bounded policy-gated synchronization.

Current version: `0.5.19`

The supported entry point is `sync_worktree.py`. Its only public interface is the five-service JSON-RPC 2.0 surface:

```text
help
config
worktree
check
sync
```

Architecture truth: [handbook/README.md](handbook/README.md)
JSON-RPC/service contract: [handbook/rpc-service-model.md](handbook/rpc-service-model.md)

The repository root is the Obsidian vault (`.obsidian/`). The canonical handbook lives under `handbook/`; quarantined material under `.trash/` is not active truth.

## Runtime route

```text
CLI parser/renderer
  -> JSON-RPC 2.0 request/response
  -> runtime dispatcher
  -> exactly one service owner
  -> domain result
  -> CLI output
```

`CheckService` is read-only. `SyncService` is the only target-content write boundary and must perform approval, freshness checking, execution, re-observation, and verification before reporting success.

## CLI service interface

| CLI service | Examples | JSON-RPC method family |
|---|---|---|
| `help` | `help list`, `help status` | `help.*` |
| `config` | `config get`, `config targets list` | `config.*` |
| `worktree` | `worktree list`, `worktree init <path>` | `worktree.*` |
| `check` | `check run <target>`, `check context` | `check.*` |
| `sync` | `sync run <target>`, `sync run <target> --apply` | `sync.*` |

There are no parallel `inspect`, `doctor`, `explain`, `apply`, or `target` command entrypoints. Their semantics are represented by service results and internal phases.

## Workflow examples

Read-only discovery and check:

```bash
python3 sync_worktree.py help list
python3 sync_worktree.py config get
python3 sync_worktree.py worktree list
python3 sync_worktree.py check run runner
```

A normal sync check does not mutate the target:

```bash
python3 sync_worktree.py sync run runner
```

An approved sync uses the same service interface and enables the write boundary:

```bash
python3 sync_worktree.py sync run runner --apply
```

The JSON-RPC request represented by `check run runner` is:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "check.run",
  "params": {"target": "runner"}
}
```

## Configuration and resources

Configuration and worktree resources remain separate owners:

```bash
python3 sync_worktree.py config get --rule
python3 sync_worktree.py config get --settings
python3 sync_worktree.py config targets list
python3 sync_worktree.py config targets create runner --role deployment
python3 sync_worktree.py config targets update runner --description "local runner"
python3 sync_worktree.py worktree get runner
```

`worktree create --path` accepts only paths inside the project root. `worktree init` creates a bare project and its first worktree.

## Build and deployment

The deployable bundle is built with:

```bash
python3 tools/build_bundle.py
```

The bundle includes `cli/`, `rpc/`, `runtime/`, and the domain modules required by the runtime. Run the bundled `help list` smoke before delivery.

## Status codes

`A` added · `M` modified · `D` deleted · `U` unchanged · `P` protected · `!` missing source · `X` excluded

## Quick links

- [Handbook](handbook/README.md)
- [RPC service model](handbook/rpc-service-model.md)
- [Operations](handbook/operations.md)
- [Build and deployment](#build-and-deployment)
- [Example agent](examples/ai_agent_demo.py)
