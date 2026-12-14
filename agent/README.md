# Advance Screenshots Agent (`google-antigravity` SDK)

> [!TIP]
> **Using Google Antigravity, Claude Code, or OpenAI Codex?** You do **not** need an API key or this Python runner — run `npm run install:agent:global` in the repo root to use your IDE's built-in chat model directly via `advance_screenshots_mcp` and native IDE agents (`AGENTS.md`, `CLAUDE.md`, `.agents/plugins/advance-screenshots/`). Use this `agent/` Python SDK package only for headless CLI/CI automation or offline local models (LiteRT / Ollama).

Autonomous AI agent and multi-agent orchestrator built on the **Google Antigravity Python SDK (`google-antigravity`)** for mobile app capture, cross-platform system-bar sanitization, conversion copywriting, visual theming, and Next.js deck generation.

## Architecture

```text
+-------------------------------------------------------------------+
|  CLI / Python API (`screenshots_agent.cli` / `ScreenshotAgentRunner`)
+-------------------------------------------------------------------+
        |
        v
+-------------------------------------------------------------------+
|  Google Antigravity SDK (`Agent` / `Conversation` / `Connection`) |
|  - Backends: Gemini API (default) | Vertex AI | LiteRT | Ollama   |
|  - Modes: AUTONOMOUS (one-shot/pipeline) & INTERACTIVE (REPL)     |
|  - Subagents: mobile_capturer, copywriter_stylist, deck_verifier  |
|  - Policies: deny-by-default + workspace_only + shell guardrails  |
|  - Hooks: JSONL audit log, error recovery, stop verification      |
|  - Skill loader: `skills/advance-screenshots/SKILL.md`            |
+-------------------------------------------------------------------+
   |                                |                            |
   v                                v                            v
Custom Tools                  MCP Stdio Server             Next.js Editor
(`tools/*.py` -> `scripts/`)  (`tools/mobile-capture-mcp`) (`template/`)
```

## Quick Start

### 1. Create Virtual Environment & Install

```powershell
python -m venv agent\.venv
agent\.venv\Scripts\python.exe -m pip install -r agent\requirements.txt
agent\.venv\Scripts\python.exe -m pip install setuptools
agent\.venv\Scripts\python.exe -m pip install --no-build-isolation --no-deps -e agent
```

On macOS / Linux:

```bash
python3 -m venv agent/.venv
agent/.venv/bin/python -m pip install -r agent/requirements.txt setuptools
agent/.venv/bin/python -m pip install --no-build-isolation --no-deps -e agent
```

### 2. Configure Credentials (Choose One Backend)

#### Option A: Gemini Developer API (Default)
1. Get an API key from Google AI Studio: https://aistudio.google.com/app/api-keys
2. Copy `.env.example` to `.env` and set:
   ```dotenv
   GEMINI_API_KEY=your-api-key
   AGENT_BACKEND=gemini
   ```

#### Option B: Gemini Enterprise Agent Platform (Vertex AI)
- **Express Mode (API Key):**
  ```dotenv
  AGENT_BACKEND=vertex
  GEMINI_API_KEY=your-express-api-key
  ```
- **Standard Mode (ADC):**
  ```bash
  gcloud auth application-default login
  ```
  ```dotenv
  AGENT_BACKEND=vertex
  VERTEX_PROJECT=your-gcp-project
  VERTEX_LOCATION=us-central1
  ```

#### Option C: On-Device Local Model via LiteRT (No API Key)
```bash
pip install litert-lm
litert-lm import \
  --from-huggingface-repo=litert-community/gemma-4-26B-A4B-it-litert-lm \
  gemma-4-26B-A4B-it-web.litertlm \
  gemma4-26b
```
```dotenv
AGENT_BACKEND=litert
LITERT_MODEL_PATH=~/.litert-lm/models/gemma4-26b/model.litertlm
LITERT_BACKEND=gpu
```

#### Option D: Local OpenAI-Compatible Server (Ollama / LM Studio)
```dotenv
AGENT_BACKEND=local_openai
LOCAL_OPENAI_BASE_URL=http://localhost:11434/v1
LOCAL_OPENAI_MODEL=gemma4:26b
```

## CLI Commands

```powershell
# Check Python, SDK, Node/TSX, MCP server, connected devices, and credentials
npm run agent:doctor

# Validate resolved SDK config without calling an LLM
npm run agent:config-check

# Start interactive conversational session
agent\.venv\Scripts\python.exe -m screenshots_agent chat

# Run an autonomous task (with optional multimodal screenshot inputs)
agent\.venv\Scripts\python.exe -m screenshots_agent run "Inspect template/app-store-screenshots.json and validate all slides."
agent\.venv\Scripts\python.exe -m screenshots_agent run "Critique this screenshot" --image projects\com.example.app\screenshots\slide-1.png

# Run the full mobile screenshot pipeline
agent\.venv\Scripts\python.exe -m screenshots_agent pipeline --app-id com.example.app --app-name "My App" --platform android --style swiss-grid-bold
```

## Programmatic Usage

```python
import asyncio
from screenshots_agent import AgentSettings, ScreenshotAgentRunner

async def main() -> None:
    settings = AgentSettings.from_env(mode="autonomous")
    async with ScreenshotAgentRunner(settings) as runner:
        result = await runner.run_turn(
            "List connected devices and validate template/app-store-screenshots.json."
        )
        print(result.text)
        print("Total tokens:", result.total_tokens)

asyncio.run(main())
```

## Custom Tools Exposed to the Agent

- **Device Tools**: `list_connected_devices`, `launch_mobile_app`, `capture_device_screen`
- **Media & Theme Tools**: `sanitize_screenshots_cross_platform`, `detect_app_theme_palette`, `list_project_screenshots`
- **Deck Tools**: `inspect_deck_state`, `update_deck_slides`, `generate_deck_from_captures`, `validate_deck_integrity`
- **Editor & Style Tools**: `list_available_styles`, `get_editor_status`, `start_editor_server`, `stop_editor_server`
- **MCP Server (`mobile_capture`)**: `launch_app`, `get_screen_state`, `interact_with_element`, `save_store_screenshot`

## Safety & Observability

- **Deny-by-default policies**: Only workspace-scoped file tools, registered custom tools, and `mobile_capture` MCP tools are permitted. Destructive shell patterns (`rm -rf`, `Remove-Item -Recurse -Force`, `git push --force`, etc.) are explicitly denied, and `run_command` is off unless `--allow-shell` is passed (or confirmed interactively).
- **Session persistence & audit logs**: Saved under `agent/.agent-data/sessions/` and `agent/.agent-data/audit/` (gitignored). Resume any session with `--resume <conversation_id>`.

## Running Tests

```powershell
agent\.venv\Scripts\python.exe -m pytest agent\tests -v
```
