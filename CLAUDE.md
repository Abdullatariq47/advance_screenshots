# Advance Screenshots — Claude Code Guide

Follow `@AGENTS.md` for the full zero-API-key screenshot agent workflow.

## MCP Server & Agents

- **MCP Server**: Configured in `.mcp.json` (`advance_screenshots_mcp` -> `tools/mobile-capture-mcp/dist/index.js`).
- **Subagents**: Defined in `.claude/agents/` (`advance-screenshots`, `screenshot-copywriter`, `deck-verifier`).
- **Canonical Skill**: `skills/advance-screenshots/SKILL.md` (with `copy-ideas.md`, `iphone-duo.md`, `style-prompts.md`, and `style-prompts/`).

## Quick Verification Commands

```bash
npm run mcp:build   # Rebuild the 13-tool MCP server
npm run mcp:test    # Verify all 13 MCP tools over live Stdio
npm run editor:dev  # Launch Next.js connected-canvas editor (http://localhost:3000)
```
