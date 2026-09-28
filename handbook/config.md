---
tags: [handbook, architecture, config]
description: "config owner 的資料、command style 與邊界。"
version: 1
---

# Config Owner

[[README]] · [[data-model]] · [[reporting]] · [[recovery]]

## Role

`config` 是 user/team Git decision style 的唯一 persistent owner，擁有 targets、roles、filters、policy enablement、report budget、workflow preferences 與 suggested command templates。

## Data

| field group | meaning |
|---|---|
| `targets` | named worktree or bundle targets，例如 `release`、`runner` |
| `roles` | allowed operations、cleanliness、filters、protect patterns、delete policy |
| `policies` | enabled/disabled policy code patterns 與 severity defaults |
| `report` | `max_lines`、`changed_preview_limit`、`default_detail` |
| `command_style` | dirty-target strategy、commit template、preferred remote、allow/deny commands |

## Command Style Boundary

Advisor transform 讀取 `command_style`，產生 `report.commands` 與 `report.workflow`；config 不讀 Git，也不執行命令。

Recovery mode、current facts、execution evidence 與 repair result 屬於 report/runtime transforms，不可寫回 config，除非它們確實是 user preference。

## Safety

`allow_commands` 與 `deny_commands` 約束建議命令。不可逆的 reset、force overwrite、destructive cleanup、release push 與 public publish 不因 command style 而自動合法化。
