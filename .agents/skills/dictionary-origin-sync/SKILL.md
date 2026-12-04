---
name: dictionary-origin-sync
description: Use when checking or syncing upstream English-source ZIPs for the project's Jitendex and KANJIDIC Thai dictionaries.
---

# Dictionary Origin Updates

This workflow checks the project's two upstream-maintained English-source dictionaries. DOJG remains in the project but is intentionally excluded from routine origin checks.

| CLI name | Local origin ZIP |
| --- | --- |
| `jitendex` | `dictionaries/source/jitendex-yomitan.zip` |
| `kanjidic` | `dictionaries/source/KANJIDIC_english.zip` |

## Check for an upstream update

1. Read each of the two local ZIPs' `index.json` and record its revision/title/date. Compare against the latest source published by the upstream provider, using the `indexUrl` and `downloadUrl` in that metadata when present. Check provider release pages when useful; don't treat a third-party list or stale search snippet as authoritative.
2. If an upstream feed or source distribution cannot be verified, report that limitation instead of claiming no update exists.
3. Distinguish a newer release date from changed dictionary content. When the newer source ZIP is available, compare its SHA-256 with the local ZIP. Do not replace a local origin or run sync during a check-only request.
4. Report local and upstream revisions/dates, evidence links, and whether content changes were confirmed. If no verifiable upstream source exists, state that limitation.

## Refresh and inspect changes

Only refresh an origin ZIP when the user asks to update/download it. Keep the downloaded file separate until its ZIP integrity and `index.json` metadata are checked, then place it at the configured local origin path. Do not overwrite the Thai output ZIP.

Run sync only for the dictionary or dictionaries the user requested, from the repository root:

```powershell
.venv\Scripts\python.exe -m src.yomitan_tool.cli sync jitendex
.venv\Scripts\python.exe -m src.yomitan_tool.cli sync kanjidic
```

Sync records the origin ZIP SHA-256 and an entry-level before/after audit in `data/dictionary_cache.db`. It matches entries by content and dictionary identity to avoid treating simple row reordering as widespread edits. Changed entries return to `pending`; their previous translated payload remains in the audit history. Added and removed entries are listed separately. A cross-bank move may appear as a removal plus an addition.

Use the run ID printed by `sync` to inspect the full result:

```powershell
.venv\Scripts\python.exe -m src.yomitan_tool.cli changes jitendex --run-id 123
.venv\Scripts\python.exe -m src.yomitan_tool.cli changes jitendex --run-id 123 --out jitendex-changes.json
```

Without `--run-id`, `changes` shows the latest run. Its normal display is limited; `--out` exports detailed snapshots, prior translations, hashes, locations, and field paths. Check `status` after sync to count entries that need translation. Do not package a Thai ZIP unless the user asks and the translation work is ready.

## Report boundaries

- A successful sync against unchanged sources means no new entry translation work was found; include the added/modified/removed/unchanged counts and run IDs.
- A sync only compares the ZIP files currently in the workspace. It does not check upstream releases or download newer files.
- Do not claim that the upstream was refreshed when only a local sync was run.
- Keep Jitendex and KANJIDIC checks separate in the report so the user can see which sources changed.
