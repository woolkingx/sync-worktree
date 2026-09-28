#!/usr/bin/env python3
"""sync-worktree CLI: JSON-RPC 2.0 interface adapter."""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from cli.adapter import call


def _runtime_root() -> Path:
    return Path(__file__).resolve().parent


def _params(args, **extra: Any) -> dict:
    values = {key: value for key, value in extra.items() if value is not None}
    if getattr(args, "config_path", None):
        values["cwd"] = str(Path(args.config_path).expanduser().resolve())
    return values


def _invoke(args, method: str, params: dict) -> int:
    code, result = call(method, params, _runtime_root())
    if result is not None:
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    return code


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sync-worktree",
        description="JSON-RPC 2.0 interface for policy-enforced worktree synchronization",
    )
    parser.add_argument("-C", "--config-path", help="Project/worktree path")
    services = parser.add_subparsers(dest="service", required=True)

    help_parser = services.add_parser("help", help="Discover the JSON-RPC service surface")
    help_sub = help_parser.add_subparsers(dest="action")
    help_sub.add_parser("list")
    describe = help_sub.add_parser("describe")
    describe.add_argument("method", nargs="?")
    help_sub.add_parser("status")
    help_parser.set_defaults(handler=_help)

    config_parser = services.add_parser("config", help="Configuration and target binding CRUD")
    config_sub = config_parser.add_subparsers(dest="action", required=True)
    config_get = config_sub.add_parser("get")
    config_get.add_argument("--rule", action="store_true")
    config_get.add_argument("--settings", action="store_true")
    config_sub.add_parser("schema")
    target_parser = config_sub.add_parser("targets")
    target_sub = target_parser.add_subparsers(dest="target_action", required=True)
    target_sub.add_parser("list")
    target_get = target_sub.add_parser("get")
    target_get.add_argument("name")
    for action in ("create", "update"):
        target_write = target_sub.add_parser(action)
        target_write.add_argument("name")
        target_write.add_argument("--role")
        target_write.add_argument("--source")
        target_write.add_argument("--description")
        target_write.add_argument("--include", action="append")
        target_write.add_argument("--exclude", action="append")
        target_write.add_argument("--protect", action="append")
        target_write.add_argument("--delete-policy")
    target_delete = target_sub.add_parser("delete")
    target_delete.add_argument("name")
    config_parser.set_defaults(handler=_config)

    worktree_parser = services.add_parser("worktree", help="Git worktree resource and topology operations")
    worktree_sub = worktree_parser.add_subparsers(dest="action", required=True)
    worktree_sub.add_parser("list")
    worktree_get = worktree_sub.add_parser("get")
    worktree_get.add_argument("name")
    worktree_create = worktree_sub.add_parser("create")
    worktree_create.add_argument("name")
    worktree_create.add_argument("--path")
    worktree_create.add_argument("--source")
    worktree_remove = worktree_sub.add_parser("remove")
    worktree_remove.add_argument("name")
    worktree_remove.add_argument("--force", action="store_true")
    worktree_init = worktree_sub.add_parser("init")
    worktree_init.add_argument("path")
    worktree_init.add_argument("--url")
    worktree_init.add_argument("--branch", default="master")
    worktree_parser.set_defaults(handler=_worktree)

    check_parser = services.add_parser("check", help="Read-only observation, planning, and policy validation")
    check_sub = check_parser.add_subparsers(dest="action", required=True)
    check_run = check_sub.add_parser("run")
    check_run.add_argument("target")
    check_run.add_argument("--source")
    check_run.add_argument("--full", action="store_true")
    check_context = check_sub.add_parser("context")
    check_context.add_argument("--target")
    check_context.add_argument("--include-file-hashes", action="store_true")
    check_parser.set_defaults(handler=_check)

    sync_parser = services.add_parser("sync", help="Freshness-guarded execution and verification")
    sync_run = sync_parser.add_subparsers(dest="action", required=True).add_parser("run")
    sync_run.add_argument("target")
    sync_run.add_argument("--source")
    sync_run.add_argument("--apply", action="store_true")
    sync_run.add_argument("--plan-hash")
    sync_run.add_argument("--force", action="store_true")
    sync_run.add_argument("--full", action="store_true")
    sync_parser.set_defaults(handler=_sync)

    return parser


def _help(args) -> int:
    action = args.action or "list"
    method = f"help.{action}"
    return _invoke(args, method, _params(args, method=getattr(args, "method", None)))


def _config(args) -> int:
    if args.action in ("get", "schema"):
        params = _params(args)
        if args.action == "get":
            params.update({"rule": args.rule, "settings": args.settings})
        return _invoke(args, f"config.{args.action}", params)
    action = args.target_action
    params = _params(args, name=getattr(args, "name", None))
    if action in ("create", "update"):
        fields = ("role", "source", "description", "delete_policy")
        for field in fields:
            value = getattr(args, field)
            if value is not None:
                params[field] = value
        overrides = {
            key: value
            for key, value in {
                "include": args.include,
                "exclude": args.exclude,
                "protect": args.protect,
            }.items()
            if value is not None
        }
        if args.delete_policy is not None:
            overrides["delete_policy"] = args.delete_policy
        if overrides:
            params["overrides"] = overrides
    return _invoke(args, f"config.targets.{action}", params)


def _worktree(args) -> int:
    params = _params(args, name=getattr(args, "name", None), path=getattr(args, "path", None),
                      source=getattr(args, "source", None), url=getattr(args, "url", None),
                      branch=getattr(args, "branch", None), force=getattr(args, "force", None))
    return _invoke(args, f"worktree.{args.action}", params)


def _check(args) -> int:
    if args.action == "run":
        params = _params(args, target=args.target, source=args.source, full=args.full)
    else:
        params = _params(args, target=args.target, include_file_hashes=args.include_file_hashes)
    return _invoke(args, f"check.{args.action}", params)


def _sync(args) -> int:
    return _invoke(args, "sync.run", _params(
        args,
        target=args.target,
        source=args.source,
        apply=args.apply,
        approval=args.apply,
        plan_hash=args.plan_hash,
        force=args.force,
        full=args.full,
    ))


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        raise SystemExit(args.handler(args))
    except KeyboardInterrupt:
        print("Interrupted", file=sys.stderr)
        raise SystemExit(130)
    except Exception as exc:
        print(f"Fatal error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
