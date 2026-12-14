# Advance Screenshots — Zero-API-Key Native IDE Agent

This workspace runs directly on **your IDE's built-in chat model** (Google Antigravity, Claude Code, OpenAI Codex, or Cursor) with **zero manual API keys**.

All device control, visual screen inspection, cross-platform sanitization, theming, deck editing, and Next.js editor orchestration are exposed through the **`advance_screenshots_mcp`** MCP server (`tools/mobile-capture-mcp/dist/index.js`).

## Core Philosophy

- **Screenshots are advertisements, not UI documentation.** Every slide sells one feeling, outcome, or pain-point fix.
- **Never hand-craft Next.js editor pages or device bezel code.** The connected-canvas visual editor lives in `template/` and is driven by `template/app-store-screenshots.json`.
- **Use your IDE's multimodal vision directly.** Calling `get_screen_state` returns both the Android/iOS UI hierarchy AND the live screen PNG image directly to you in chat — no external vision API key is needed.

## 5-Step Autonomous Agent Workflow

1. **Discover Environment & Assets**
   - Call `list_connected_devices` and `list_project_screenshots` to inspect connected Android/iOS devices and any existing captures.
2. **Capture & Inspect Screens**
   - Call `launch_app` with `appId` and `platform`, then iterate with `get_screen_state`, `interact_with_element`, and `save_store_screenshot(slideIndex, featureTag, appId, platform)`.
   - If the app lands on a Login, OTP, 2FA, or permission screen without automated credentials, pause and ask the user to complete it on the device, then continue.
3. **Sanitize & Pick Visual Style**
   - Call `sanitize_screenshots(appId)` to strip Android status/nav bars and produce clean iOS `9:41` safe-area + Android variants.
   - Call `list_available_styles` and `detect_app_theme(appId, apply=True)`. Read `skills/advance-screenshots/style-prompts/_QUALITY_BAR.md` and the chosen style spec when styling.
4. **Write High-Converting Copy & Update Deck**
   - Read `skills/advance-screenshots/copy-ideas.md` before drafting headlines.
   - Follow the Iron Rules: one idea per headline, 3–5 short words per line, intentional `\n` line breaks, narrative arc (`Hero -> Differentiator -> Core Features -> Proof/Closer`), varied `layout` values (never repeat adjacent layouts), and 1–2 `inverted: true` slides.
   - Save slides atomically via `update_deck_slides`.
5. **Validate & Launch Visual Editor**
   - Always call `validate_deck` after deck updates.
   - Call `editor_server(action="start")` to open `http://localhost:3000`.

## Available Subagents

- **`advance_screenshots_agent`** — End-to-end screenshot pipeline orchestrator.
- **`screenshot_copywriter`** — App Store copywriter & visual stylist (`copy-ideas.md`, `style-prompts/*.md`).
- **`deck_qa_verifier`** — Read-only QA auditor for `template/app-store-screenshots.json` and PNG assets.
