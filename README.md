# Advance Screenshots — Zero-API-Key App Store & Google Play Screenshot Agent

<p align="center">
  <img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="MIT License" />
  <img src="https://img.shields.io/badge/API%20Keys-Zero%20Required-10B981" alt="Zero API Keys Required" />
  <img src="https://img.shields.io/badge/MCP%20Server-13%20Tools-6366F1" alt="MCP Server 13 Tools" />
  <img src="https://img.shields.io/badge/Next.js-16.3-black?logo=next.js" alt="Next.js 16" />
  <img src="https://img.shields.io/badge/TypeScript-5.7-blue?logo=typescript" alt="TypeScript" />
  <img src="https://img.shields.io/badge/Platforms-iOS%20%7C%20Android-purple" alt="iOS and Android" />
  <img src="https://img.shields.io/badge/PRs-welcome-brightgreen.svg" alt="PRs Welcome" />
</p>

An AI-native mobile capture pipeline, 13-tool MCP server, and Next.js connected-canvas visual editor for producing high-converting **Apple App Store** and **Google Play** marketing screenshots — powered directly by your IDE's built-in chat model (**Google Antigravity**, **Claude Code**, or **OpenAI Codex**) with **zero manual API keys**.

![Advance Screenshots connected-canvas visual editor](example.png)

> **Built on top of [Parth Jadhav's](https://www.parthjadhav.com/) [`app-store-screenshots`](https://github.com/ParthJadhav/app-store-screenshots) foundation** with live ADB/iOS device capture, cross-platform `9:41` system-bar sanitization, multi-frame hardware bezels, auto-theming, and a unified MCP agent server. See [CREDITS.md](CREDITS.md) for full attribution and bezel licensing details.

---

## Table of Contents

- [Highlights](#highlights)
- [How It Works](#how-it-works)
- [Quick Start](#quick-start)
  - [Option 1: Zero-API-Key Native IDE Agent (Recommended)](#option-1-zero-api-key-native-ide-agent-recommended)
  - [Option 2: Interactive Manual Terminal Snapper (`+`)](#option-2-interactive-manual-terminal-snapper-)
  - [Option 3: Standalone Web Visual Editor & CLI Pipeline](#option-3-standalone-web-visual-editor--cli-pipeline)
- [How the Autonomous Agent Runs](#how-the-autonomous-agent-runs)
- [MCP Tool Reference (13 Tools)](#mcp-tool-reference-13-tools)
- [Native Multi-Agent Roles](#native-multi-agent-roles)
- [Visual Editor Features](#visual-editor-features)
- [Supported Store Export Resolutions](#supported-store-export-resolutions)
- [Repository Structure](#repository-structure)
- [CLI & Verification Commands](#cli--verification-commands)
- [Documentation, Contributing & License](#documentation-contributing--license)

---

## Highlights

- **Zero API Keys Needed** — Runs directly on your IDE's signed-in chat model (**Google Antigravity**, **Claude Code**, **OpenAI Codex**, or **Cursor**). No `GEMINI_API_KEY`, `OPENAI_API_KEY`, or `ANTHROPIC_API_KEY` required.
- **Live Multimodal Mobile Capture** — Streams live phone/emulator screenshots and UI accessibility trees straight into your IDE chat via MCP so the model visually navigates your app and pauses cleanly for Login/OTP/2FA screens.
- **Cross-Platform `9:41` Sanitization** — Strips personal phone clocks, notifications, and battery clutter on **both iOS and Android**, preserves in-app bottom navigation bars, extends uniform dominant-tone headers without pixel-smear streaks, composites contrast-aware `9:41` Dynamic Island (iOS) and punch-hole-aligned `9:41` Wi-Fi/5G/100% (Android) status bars, and renders full-frame hardware mockups with tight text-hugging captions.
- **Conversion-First Copywriting & 18 Named Styles** — Ships with [copy-ideas.md](skills/advance-screenshots/copy-ideas.md) formulas and 18 curated visual specs in [style-prompts/](skills/advance-screenshots/style-prompts/), plus automatic brand palette extraction.
- **Connected-Canvas Visual Editor** — Drag devices, captions, and overlays across adjacent screen seams, switch between 5 iPhone frame styles (`Auto`, `Clean Pro`, `Silver Titanium`, `Matte Studio`, `Dynamic Island`), and export multi-resolution ZIP bundles.

---

## How It Works

```mermaid
flowchart LR
    User["Developer in IDE Chat"] --> IDE["IDE Chat Model\n(Antigravity · Claude Code · Codex)\nZero API Keys"]
    IDE -->|"Stdio MCP\n(13 Tools)"| MCP["advance_screenshots_mcp\ntools/mobile-capture-mcp/dist/index.js"]
    MCP --> Device["Android (ADB / Maestro)\niOS (simctl / devicectl)"]
    MCP --> Sharp["Sharp Sanitizer & Auto-Theme\n9:41 iOS + Android PNGs"]
    MCP --> Deck["Atomic Deck Engine\ntemplate/app-store-screenshots.json"]
    Deck --> Editor["Next.js 16 Visual Editor\nhttp://localhost:3000 -> Store ZIP"]
```

---

## Quick Start

### Prerequisites

- **Node.js 20+** and `npm` (or run `./setup.sh` on macOS/Linux / `.\setup.ps1` on Windows to auto-install Node)
- **ADB** (`adb` in `PATH` or standard Android SDK location) — only required for live Android capture
- **Xcode (`xcrun simctl`)** on macOS — only required for live iOS Simulator capture
- **Google Antigravity**, **Claude Code**, **OpenAI Codex**, or **Cursor** for AI-driven workflows

### One-Time Setup

```bash
git clone https://github.com/Abdullatariq47/advance_screenshots.git
cd advance_screenshots

npm install
npm --prefix template install
npm run mcp:build
npm run install:agent:global
```

---

### Option 1: Zero-API-Key Native IDE Agent (Recommended)

After running `npm run install:agent:global`, your IDE chat model becomes an autonomous App Store screenshot designer with access to all 13 MCP tools, rules, skills, and subagents:

#### Google Antigravity
- **Workspace**: Automatically discovers [AGENTS.md](AGENTS.md) and [.agents/plugins/advance-screenshots/](.agents/plugins/advance-screenshots/plugin.json).
- **Global (any folder on your machine)**: Installed to `~/.gemini/config/plugins/advance-screenshots/` by `npm run install:agent:global` with `SCREENSHOTS_REPO_ROOT` preconfigured.

#### Claude Code
- **Workspace**: Automatically loads [CLAUDE.md](CLAUDE.md), [.mcp.json](.mcp.json), and [.claude/agents/](.claude/agents/).
- **Global (any folder on your machine)**: Agents install to `~/.claude/agents/` automatically; register the global MCP server once with:
  ```bash
  claude mcp add advance_screenshots_mcp --env SCREENSHOTS_REPO_ROOT="/path/to/advance_screenshots" -- node "/path/to/advance_screenshots/tools/mobile-capture-mcp/dist/index.js"
  ```

#### OpenAI Codex
- **Workspace**: Automatically loads [AGENTS.md](AGENTS.md), [.codex/config.toml](.codex/config.toml), and [skills/advance-screenshots/](skills/advance-screenshots/SKILL.md).
- **Global (any folder on your machine)**: Add the `[mcp_servers.advance_screenshots_mcp]` block printed by `npm run install:agent:global` into `~/.codex/config.toml`.

#### Example Prompts
Open any chat in your IDE and say:
- *"List my connected devices and capture 5 App Store screenshots for `com.example.app`."*
- *"Sanitize the captures in `projects/com.example.app/screenshots`, apply `swiss-grid-bold` style, write high-converting headlines, and start the editor."*
- *"Inspect `template/app-store-screenshots.json`, rewrite the copy using `copy-ideas.md`, validate the deck, and open `http://localhost:3000`."*

---

### Option 2: Interactive Manual Terminal Snapper (`+`)

Prefer browsing your app manually on a real phone or emulator and snapping screens yourself?

```bash
# 1. Connect your Android phone/emulator (USB debugging) or boot an iOS Simulator
# 2. Launch the interactive terminal snapper:
npm run capture:manual -- --appId com.example.app
```

Press **`+`** or **`Enter`** in the terminal whenever you reach a screen you want to keep. Each snap pulls the screen, extracts UI metadata (`slide-*.meta.json`), creates clean `-ios.png` and `-android.png` variants, and launches the visual editor when you type `done`.

---

### Option 3: Standalone Web Visual Editor & CLI Pipeline

Use the web editor directly with existing static screenshots or run the headless TypeScript pipeline:

```bash
# Launch the connected-canvas web editor (http://localhost:3000)
npm run editor:dev

# Run the headless capture + sanitization + copy pipeline
npm run pipeline
npm run pipeline:quick    # Reuse pipeline.config.json without interactive prompts
npm run pipeline:dry      # Generate deck without starting Next.js server

# Batch sanitize existing raw PNGs in projects/<appId>/screenshots/
npx tsx scripts/reprocess-existing-slides.ts com.example.app
```

*(Complete CLI flags, API routes, and troubleshooting live in [docs/USAGE_MODES.md](docs/USAGE_MODES.md).)*

---

## How the Autonomous Agent Runs

When you trigger the agent in chat, it executes a structured 5-step loop:

1. **Discover** — Calls `list_connected_devices` and `list_project_screenshots` to inspect available Android/iOS targets and existing captures.
2. **Capture & Inspect** — Calls `launch_app` and iterates with `get_screen_state`, `interact_with_element`, and `save_store_screenshot`. If the app hits a Login, OTP, 2FA, or system permission prompt, the agent pauses and asks you to complete it on the device before continuing.
3. **Sanitize & Style** — Calls `sanitize_screenshots` to strip Android system bars and render clean `9:41` iOS + Android assets, then calls `list_available_styles` and `detect_app_theme` to match your brand palette.
4. **Copywrite & Assemble** — Reads [copy-ideas.md](skills/advance-screenshots/copy-ideas.md) and [style-prompts/_QUALITY_BAR.md](skills/advance-screenshots/style-prompts/_QUALITY_BAR.md), writes punchy 3–5 word/line headlines with varied layouts and 1–2 dark contrast slides, and updates `template/app-store-screenshots.json` atomically via `update_deck_slides`.
5. **Validate & Launch** — Runs `validate_deck` to verify schema integrity, unique IDs, locale codes, layout rhythm, and asset paths, then starts `http://localhost:3000` via `editor_server`.

---

## MCP Tool Reference (13 Tools)

Exposed by `advance_screenshots_mcp` ([tools/mobile-capture-mcp/src/index.ts](tools/mobile-capture-mcp/src/index.ts)):

| Category | Tool | Description |
|---|---|---|
| **Device & Capture** | `list_connected_devices` | Detects connected Android devices/emulators (`adb`) and iOS simulators/devices |
| | `launch_app` | Launches `appId` on Android or iOS Simulator |
| | `get_screen_state` | Captures live PNG + UI accessibility hierarchy and returns image directly to chat |
| | `interact_with_element` | Performs `tap`, `type`, `scroll_down`, `scroll_up`, `back`, or `wait` |
| | `save_store_screenshot` | Saves `slide-N.png` into `projects/<appId>/` + `template/` and generates sanitized variants |
| **Media & Styles** | `sanitize_screenshots` | Batch-sanitizes `projects/<appId>/screenshots/` into `-ios.png` (`9:41`) and `-android.png` |
| | `detect_app_theme` | Extracts dominant brand colors from screenshots and optionally applies `themeId` |
| | `list_project_screenshots` | Lists all `projects/` folders and PNG assets in project & template directories |
| | `list_available_styles` | Lists all 18 named visual style specs under `skills/advance-screenshots/style-prompts/` |
| **Deck & Editor** | `inspect_deck` | Reads and summarizes `template/app-store-screenshots.json` (or a project deck) |
| | `update_deck_slides` | Validates and atomically updates slides, `appName`, `themeId`, and `connectedCanvas` |
| | `validate_deck` | Audits `schemaVersion`, locales, unique IDs, layouts, assets, and copy legibility |
| | `editor_server` | Checks `status`, starts (`start`), or stops (`stop`) the Next.js editor on port 3000 |

---

## Native Multi-Agent Roles

| Agent | Role | Defined In |
|---|---|---|
| **`advance_screenshots_agent`** (`advance-screenshots`) | End-to-end orchestrator handling device discovery, capture, sanitization, copy/theme updates, validation, and editor startup | [.agents/plugins/advance-screenshots/agents/advance_screenshots_agent.md](.agents/plugins/advance-screenshots/agents/advance_screenshots_agent.md) · [.claude/agents/advance-screenshots.md](.claude/agents/advance-screenshots.md) |
| **`screenshot_copywriter`** (`screenshot-copywriter`) | Conversion copywriter & art director reading `copy-ideas.md` and `style-prompts/*.md` | [.agents/plugins/advance-screenshots/agents/screenshot_copywriter.md](.agents/plugins/advance-screenshots/agents/screenshot_copywriter.md) · [.claude/agents/screenshot-copywriter.md](.claude/agents/screenshot-copywriter.md) |
| **`deck_qa_verifier`** (`deck-verifier`) | Read-only QA auditor verifying deck JSON invariants and screenshot file integrity | [.agents/plugins/advance-screenshots/agents/deck_qa_verifier.md](.agents/plugins/advance-screenshots/agents/deck_qa_verifier.md) · [.claude/agents/deck-verifier.md](.claude/agents/deck-verifier.md) |

---

## Visual Editor Features

- **Connected Canvas & 2D Drag** — Drag devices, captions, images, and badges freely across screen boundaries with magnetic snapping, or switch to **Isolated** mode.
- **5 iPhone Hardware Frame Modes** — `Auto (Smart Fit)` (auto-avoids Dynamic Island collisions), `Clean Pro (No Notch)`, `Silver Titanium (No Notch)`, `Matte Studio (No Notch)`, and `Dynamic Island`.
- **Dual-Device Layouts** — Switch any slide between `1 Device` and `2 Devices` (`Front Right`, `Front Left`, `Side by Side`, `3D Stacked`) with adjustable opacity (`40%–100%`).
- **Auto Theme, Presets & Style Lab** — Compare 4 looks side by side, lock Colors / Type / Layout / Scene independently, or apply built-in app presets (`Yuka`, `Revolut`, `Linear`, `Blinkist`, `Duolingo`, `Airbnb`, `Raycast`).
- **Callouts, Overlays, Custom Fonts & Localization** — Circular/rounded zoom loupes, image overlays with directional edge fades, WOFF2/WOFF/TTF/OTF font uploads, multi-locale RTL-aware decks, and 50-step Undo/Redo.
- **Store ZIP Bundle Export** — Exports opaque 24-bit RGB PNGs organized by `platform/device/WxH/locale/`.
- **Autosave & Conflict Protection** — Persists `schemaVersion: 3` state to `template/app-store-screenshots.json` with `localStorage` mirror and ETag revision protection.

---

## Supported Store Export Resolutions

### Apple App Store & Mac App Store

| Device / Asset | Resolution |
|---|---|
| iPhone 6.9" / 6.5" / 6.3" / 6.1" | `1320×2868`, `1284×2778`, `1206×2622`, `1125×2436` |
| iPad 13" / iPad Pro 12.9" | `2064×2752`, `2048×2732` |
| iPhone Duo Outer / Inner (Portrait & Landscape) | `1398×2034` / `2034×1398`, `2007×2853` / `2853×2007` |
| Apple TV | `3840×2160`, `1920×1080` |
| Apple Watch Ultra & Series 10 / 7 / 4 / 3 | `422×514`, `410×502`, `416×496`, `396×484`, `368×448`, `312×390` |
| CarPlay (landscape, uploaded to iPhone slot) | `2868×1320`, `2778×1284`, `2622×1206`, `2436×1125` |
| App Store Creative Assets | Universal `5244×2950`, Header `3840×1646`, Search (3:2) `3840×2560`, `1920×1280` |
| Mac (16:10) | `2880×1800`, `2560×1600`, `1440×900`, `1280×800` |

*(See [skills/advance-screenshots/iphone-duo.md](skills/advance-screenshots/iphone-duo.md) for iPhone Duo composition rules. Apple bezels in `template/public/frames/` are licensed by Apple strictly for Apple-platform mockups.)*

### Google Play Store

| Device / Asset | Resolution |
|---|---|
| Phone Portrait | `1080×1920` |
| 7" Tablet (Portrait / Landscape) | `1200×1920` / `1920×1200` |
| 10" Tablet (Portrait / Landscape) | `1600×2560` / `2560×1600` |
| Feature Graphic | `1024×500` |

---

## Repository Structure

```text
.
├── AGENTS.md                               # Universal workspace agent instructions (Antigravity & Codex)
├── CLAUDE.md                               # Claude Code workspace guide
├── .mcp.json                               # Claude Code MCP server config (`advance_screenshots_mcp`)
├── .codex/config.toml                      # OpenAI Codex MCP server config
├── .agents/plugins/advance-screenshots/    # Google Antigravity native plugin (manifest, agents, rules, skills, MCP)
├── .claude/agents/                         # Claude Code native subagent definitions
├── tools/mobile-capture-mcp/               # 13-tool Stdio MCP server (`advance_screenshots_mcp`)
├── scripts/
│   ├── install-agent.ts                    # 1-click multi-IDE global/project agent installer
│   ├── install-skill.ts                    # Skill-only installer
│   ├── test-mcp-server.ts                  # Live Stdio MCP integration test
│   ├── run-pipeline.ts                     # Headless & interactive CLI pipeline orchestrator
│   ├── manual-operator.ts                  # Interactive terminal snapper (`+`)
│   ├── agent-executor.ts                   # Headless mobile UI navigation runner
│   ├── device-detector.ts                  # Android ADB + iOS Simulator/physical device detector
│   ├── system-bar-cropper.ts               # Cross-platform iOS 9:41 & Android image sanitizer
│   ├── vision-copywriter.ts                # Offline UI XML & optional Vision API copywriter
│   ├── auto-theme-detector.ts              # Dominant brand palette & theme matcher
│   ├── generate-project-state.ts           # Deck builder (schemaVersion 3)
│   ├── reprocess-existing-slides.ts        # Batch sanitizer for static PNGs
│   └── kill-server.ts                      # Port 3000/3001 cleanup helper
├── template/                               # Next.js 16 + Tailwind + shadcn/ui connected-canvas editor
│   ├── app-store-screenshots.json          # Active deck state
│   ├── public/frames/                      # Hardware device bezels
│   └── src/                                # App Router API routes, canvas, inspector, Style Lab, export
├── skills/advance-screenshots/             # Canonical skill (`SKILL.md`, `copy-ideas.md`, `style-prompts/`)
├── projects/<appId>/                       # Per-app isolated captures & saved decks (gitignored)
├── docs/USAGE_MODES.md                     # Detailed CLI, API, and troubleshooting reference
├── CONTRIBUTING.md                         # Contributor & E2E testing guide
├── CREDITS.md                              # Licensing & open-source attributions
└── LICENSE                                 # MIT License
```

---

## CLI & Verification Commands

| Command | Purpose |
|---|---|
| `npm run mcp:build` | Compile the 13-tool MCP server (`tools/mobile-capture-mcp`) |
| `npm run mcp:test` | Run live Stdio MCP integration tests against all 13 tools |
| `npm run install:agent:global` | Install Antigravity plugin & Claude agents globally + print Codex config |
| `npm run editor:dev` | Start the Next.js visual editor at `http://localhost:3000` |
| `npm run capture:manual -- --appId <id>` | Launch manual `+` terminal screenshot snapper |
| `npx tsc --noEmit` | Run root TypeScript typecheck |
| `npm --prefix template run typecheck` | Run Next.js editor TypeScript typecheck |
| `npm --prefix template run build` | Build production Next.js editor bundle |

---

## Documentation, Contributing & License

- **Usage Modes & Troubleshooting**: [docs/USAGE_MODES.md](docs/USAGE_MODES.md)
- **Copywriting Formulas**: [skills/advance-screenshots/copy-ideas.md](skills/advance-screenshots/copy-ideas.md)
- **Visual Style Specs (18 Styles)**: [skills/advance-screenshots/style-prompts.md](skills/advance-screenshots/style-prompts.md)
- **Contributing**: [CONTRIBUTING.md](CONTRIBUTING.md)
- **Credits & Bezel Notice**: [CREDITS.md](CREDITS.md)
- **License**: [MIT License](LICENSE)
