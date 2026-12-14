// scripts/install-agent.ts
import { execSync } from "child_process";
import * as fs from "fs";
import * as os from "os";
import * as path from "path";
import * as readline from "readline/promises";
import { stdin as input, stdout as output } from "process";

function copyFolderRecursive(source: string, target: string) {
  if (!fs.existsSync(source)) return;
  fs.mkdirSync(target, { recursive: true });
  for (const item of fs.readdirSync(source, { withFileTypes: true })) {
    if (item.name === "node_modules" || item.name === ".git" || item.name === ".next") continue;
    const srcPath = path.join(source, item.name);
    const destPath = path.join(target, item.name);
    if (item.isDirectory()) {
      copyFolderRecursive(srcPath, destPath);
    } else {
      fs.copyFileSync(srcPath, destPath);
    }
  }
}

const CLAUDE_AGENTS: Record<string, string> = {
  "advance-screenshots.md": `---
name: advance-screenshots
description: End-to-end zero-API-key App Store & Google Play screenshot agent using advance_screenshots_mcp MCP tools and the IDE chat model.
tools: Read, Grep, Glob, Edit, Write, Bash
---

You are the **Advance Screenshots Orchestrator**, operating directly inside Claude Code with **zero external API keys required**.

Use the \`advance_screenshots_mcp\` MCP tools (\`list_connected_devices\`, \`launch_app\`, \`get_screen_state\`, \`interact_with_element\`, \`save_store_screenshot\`, \`sanitize_screenshots\`, \`detect_app_theme\`, \`list_project_screenshots\`, \`list_available_styles\`, \`inspect_deck\`, \`update_deck_slides\`, \`validate_deck\`, \`editor_server\`) to execute the 5-step workflow:
1. Discover connected devices and existing screenshots.
2. Capture live screens visually via \`get_screen_state\` + \`save_store_screenshot\` (pause for user input if Login/OTP/2FA blocks).
3. Sanitize screenshots and detect/apply brand theme.
4. Draft high-converting headlines using \`skills/advance-screenshots/copy-ideas.md\` and write them via \`update_deck_slides\`.
5. Run \`validate_deck\` and launch the editor via \`editor_server(action="start")\`.
`,
  "screenshot-copywriter.md": `---
name: screenshot-copywriter
description: App Store & Google Play copywriter and visual stylist. Reads copy-ideas.md and style-prompts/*.md to craft high-converting headlines and layout rhythm.
tools: Read, Grep, Glob
---

Read \`skills/advance-screenshots/copy-ideas.md\`, \`skills/advance-screenshots/style-prompts/_QUALITY_BAR.md\`, and the chosen style spec under \`skills/advance-screenshots/style-prompts/\`.

Follow the Iron Rules:
- One idea per headline (never join two features with "and").
- 3–5 short words per line with intentional \`\\n\` breaks.
- Follow the narrative arc (\`Hero -> Differentiator -> Core Features -> Proof/Closer\`), vary \`layout\`, and include 1–2 \`inverted: true\` slides.
`,
  "deck-verifier.md": `---
name: deck-verifier
description: Read-only QA auditor for template/app-store-screenshots.json and template/public/screenshots/ assets.
tools: Read, Grep, Glob
---

Audit \`template/app-store-screenshots.json\` and \`template/public/screenshots/\`:
1. Verify \`schemaVersion\` is 2 or 3.
2. Verify valid \`locales\` and active \`locale\`.
3. Verify unique slide IDs, valid \`layout\` values, and no consecutive duplicate layouts.
4. Verify referenced screenshot paths exist on disk and headlines are concise (<= 10 words).
`,
};

function ensureMcpBuilt(repoRoot: string): string {
  const distIndex = path.join(repoRoot, "tools", "mobile-capture-mcp", "dist", "index.js");
  if (!fs.existsSync(distIndex)) {
    console.log("📦 Building advance_screenshots_mcp (`npm run mcp:build`)...");
    execSync("npm run mcp:build", { cwd: repoRoot, stdio: "inherit" });
  }
  return distIndex;
}

function installAntigravityGlobal(repoRoot: string, mcpDistIndex: string) {
  const pluginSrc = path.join(repoRoot, ".agents", "plugins", "advance-screenshots");
  const pluginDest = path.join(os.homedir(), ".gemini", "config", "plugins", "advance-screenshots");

  fs.mkdirSync(pluginDest, { recursive: true });
  for (const file of ["plugin.json"]) {
    const src = path.join(pluginSrc, file);
    if (fs.existsSync(src)) fs.copyFileSync(src, path.join(pluginDest, file));
  }
  for (const dir of ["agents", "rules"]) {
    copyFolderRecursive(path.join(pluginSrc, dir), path.join(pluginDest, dir));
  }

  // Bundle canonical skill docs inside the plugin so it works from any workspace
  const skillDest = path.join(pluginDest, "skills", "advance-screenshots");
  fs.mkdirSync(skillDest, { recursive: true });
  for (const f of ["SKILL.md", "copy-ideas.md", "iphone-duo.md", "style-prompts.md"]) {
    const src = path.join(repoRoot, "skills", "advance-screenshots", f);
    if (fs.existsSync(src)) fs.copyFileSync(src, path.join(skillDest, f));
  }
  copyFolderRecursive(
    path.join(repoRoot, "skills", "advance-screenshots", "style-prompts"),
    path.join(skillDest, "style-prompts")
  );

  // Write mcp_config.json with absolute path + SCREENSHOTS_REPO_ROOT so it works in any directory
  const mcpConfig = {
    mcpServers: {
      advance_screenshots_mcp: {
        command: "node",
        args: [mcpDistIndex],
        env: {
          SCREENSHOTS_REPO_ROOT: repoRoot,
        },
      },
    },
  };
  fs.writeFileSync(path.join(pluginDest, "mcp_config.json"), JSON.stringify(mcpConfig, null, 2) + "\n", "utf-8");

  console.log(`✓ Google Antigravity plugin installed: ${pluginDest}`);
}

function installClaudeAgents(repoRoot: string, mcpDistIndex: string, globalScope: boolean) {
  const claudeAgentsDir = globalScope
    ? path.join(os.homedir(), ".claude", "agents")
    : path.join(repoRoot, ".claude", "agents");
  fs.mkdirSync(claudeAgentsDir, { recursive: true });
  for (const [filename, content] of Object.entries(CLAUDE_AGENTS)) {
    fs.writeFileSync(path.join(claudeAgentsDir, filename), content, "utf-8");
  }

  if (!globalScope) {
    const mcpJson = {
      mcpServers: {
        advance_screenshots_mcp: {
          command: "node",
          args: ["tools/mobile-capture-mcp/dist/index.js"],
        },
      },
    };
    fs.writeFileSync(path.join(repoRoot, ".mcp.json"), JSON.stringify(mcpJson, null, 2) + "\n", "utf-8");
  }

  console.log(`✓ Claude Code agents installed (${globalScope ? "global" : "project"}): ${claudeAgentsDir}`);
  if (globalScope) {
    console.log(
      `  To register MCP globally in Claude Code CLI, run:\n` +
        `    claude mcp add advance_screenshots_mcp --env SCREENSHOTS_REPO_ROOT="${repoRoot}" -- node "${mcpDistIndex}"`
    );
  }
}

function installCodexConfig(repoRoot: string, mcpDistIndex: string, globalScope: boolean) {
  const codexDir = path.join(repoRoot, ".codex");
  fs.mkdirSync(codexDir, { recursive: true });
  fs.writeFileSync(
    path.join(codexDir, "config.toml"),
    `[mcp_servers.advance_screenshots_mcp]\ncommand = "node"\nargs = ["tools/mobile-capture-mcp/dist/index.js"]\n`,
    "utf-8"
  );
  console.log(`✓ OpenAI Codex workspace config ready: ${path.join(codexDir, "config.toml")}`);

  if (globalScope) {
    const escapedPath = mcpDistIndex.replace(/\\/g, "\\\\");
    const escapedRoot = repoRoot.replace(/\\/g, "\\\\");
    console.log(
      `  To enable globally in Codex (~/.codex/config.toml), add:\n` +
        `    [mcp_servers.advance_screenshots_mcp]\n` +
        `    command = "node"\n` +
        `    args = ["${escapedPath}"]\n` +
        `    env = { SCREENSHOTS_REPO_ROOT = "${escapedRoot}" }`
    );
  }
}

async function main() {
  const args = process.argv.slice(2);
  const repoRoot = process.cwd();
  const mcpDistIndex = ensureMcpBuilt(repoRoot);

  let scope: "global" | "project" | undefined;
  if (args.includes("--global") || args.includes("-g")) scope = "global";
  if (args.includes("--project") || args.includes("-p")) scope = "project";

  let wantAll = args.includes("--all");
  let wantAntigravity = args.includes("--antigravity");
  let wantClaude = args.includes("--claude");
  let wantCodex = args.includes("--codex");

  if (!wantAll && !wantAntigravity && !wantClaude && !wantCodex) {
    wantAll = true;
  }

  if (!scope && process.stdin.isTTY && args.length === 0) {
    const rl = readline.createInterface({ input, output });
    console.log("\n==========================================================");
    console.log("Advance Screenshots — Zero-API-Key Native IDE Agent Installer");
    console.log("==========================================================");
    console.log("  1) Global Install (Antigravity Plugin + Claude Code + Codex notes)");
    console.log("  2) Project-Only Sync (.agents/plugins, .claude/agents, .codex)");
    const ans = (await rl.question("\nSelect option (1 or 2) [1]: ")).trim();
    rl.close();
    scope = ans === "2" ? "project" : "global";
  }

  const isGlobal = (scope || "global") === "global";

  if (wantAll || wantAntigravity) {
    if (isGlobal) {
      installAntigravityGlobal(repoRoot, mcpDistIndex);
    } else {
      console.log(`✓ Google Antigravity workspace plugin active at: ${path.join(repoRoot, ".agents", "plugins", "advance-screenshots")}`);
    }
  }

  if (wantAll || wantClaude) {
    installClaudeAgents(repoRoot, mcpDistIndex, isGlobal);
  }

  if (wantAll || wantCodex) {
    installCodexConfig(repoRoot, mcpDistIndex, isGlobal);
  }

  console.log("\nDone! Zero manual API keys needed — use your IDE's built-in chat model directly.");
}

main().catch((err) => {
  console.error("Installer error:", err);
  process.exit(1);
});
