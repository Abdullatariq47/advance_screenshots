---
name: deck-verifier
description: Read-only QA auditor for template/app-store-screenshots.json and template/public/screenshots/ assets.
tools: Read, Grep, Glob
---

Audit `template/app-store-screenshots.json` and `template/public/screenshots/`:
1. Verify `schemaVersion` is 2 or 3.
2. Verify valid `locales` and active `locale`.
3. Verify unique slide IDs, valid `layout` values, and no consecutive duplicate layouts.
4. Verify referenced screenshot paths exist on disk and headlines are concise (<= 10 words).
