---
name: domain-update-runner
description: Process forwarded Telegram messages containing '域名自动更换记录' or '中转域名自动更换记录' and update the source Google Sheet (所有产品域名列表检测) with strict label matching, write-then-read verification, and progress summary (total/in-progress/done/pending/status). Use whenever the user forwards batch domain-change notices for 51吃瓜/91吃瓜网/每日大赛/黑料网/海角网/51爆料/51视频/911爆料/黑料不打烊/吃瓜网.
---

Use this skill for domain replacement batches.

## Workflow

1. Save forwarded text to a temp file.
2. Ensure env vars are set (see `references/env.example`).
3. Run:
   - `python3 skills/domain-update-runner/scripts/apply_updates.py --text-file <file>`
4. Return progress summary first:
   - 总条数 / 处理中 / 已完成 / 待处理 / 状态
4. Return update details from script output.

## Rules

- Use source sheet from environment variables:
  - `DOMAIN_UPDATER_SPREADSHEET_ID`
  - `DOMAIN_UPDATER_SHEET_NAME`
  - `DOMAIN_UPDATER_SA_PATH`
- Use strict label replacement in known target cells.
- Do write-then-read verification before reporting success.
- If protected-cell errors occur in non-C cells, ignore and continue if C-cell updates succeed.
- If parsing fails for any block, include it in `skipped` list.
