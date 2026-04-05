# domain-update-runner

Process forwarded domain-change notifications and write verified updates back to Google Sheets.

## What it does
- Parse batch domain replacement text blocks
- Match target labels strictly
- Write updates back to Google Sheets
- Verify by reading after write
- Return progress summary and skipped items

## Environment variables
See `references/env.example`:
- `DOMAIN_UPDATER_SPREADSHEET_ID`
- `DOMAIN_UPDATER_SHEET_NAME`
- `DOMAIN_UPDATER_SA_PATH`

## Files
- `SKILL.md`
- `references/env.example`
- `scripts/apply_updates.py`

## License
MIT
