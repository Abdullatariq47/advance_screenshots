// scripts/test-mcp-server.ts
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StdioClientTransport } from "@modelcontextprotocol/sdk/client/stdio.js";
import * as assert from "assert";
import * as path from "path";

const EXPECTED_TOOLS = [
  "list_connected_devices",
  "launch_app",
  "get_screen_state",
  "interact_with_element",
  "save_store_screenshot",
  "sanitize_screenshots",
  "detect_app_theme",
  "list_project_screenshots",
  "inspect_deck",
  "update_deck_slides",
  "validate_deck",
  "list_available_styles",
  "editor_server",
];

async function main() {
  const repoRoot = process.cwd();
  const entry = path.join(repoRoot, "tools", "mobile-capture-mcp", "dist", "index.js");

  const transport = new StdioClientTransport({
    command: process.execPath,
    args: [entry],
    cwd: repoRoot,
    env: { ...process.env, SCREENSHOTS_REPO_ROOT: repoRoot } as Record<string, string>,
  });

  const client = new Client({ name: "mcp-test-client", version: "1.0.0" });
  await client.connect(transport);

  try {
    const listed = await client.listTools();
    const names = listed.tools.map((t) => t.name);
    for (const expected of EXPECTED_TOOLS) {
      assert.ok(names.includes(expected), `Missing MCP tool: ${expected}`);
    }
    assert.strictEqual(names.length, EXPECTED_TOOLS.length, `Expected ${EXPECTED_TOOLS.length} tools, got ${names.length}`);

    const stylesRes: any = await client.callTool({ name: "list_available_styles", arguments: {} });
    const stylesJson = JSON.parse(stylesRes.content[0].text);
    assert.strictEqual(stylesJson.ok, true);
    assert.ok(stylesJson.count >= 10);
    assert.ok(stylesJson.styles.some((s: any) => s.slug === "swiss-grid-bold"));

    const valRes: any = await client.callTool({ name: "validate_deck", arguments: {} });
    const valJson = JSON.parse(valRes.content[0].text);
    assert.strictEqual(valJson.valid, true);

    const inspectRes: any = await client.callTool({ name: "inspect_deck", arguments: {} });
    const inspectJson = JSON.parse(inspectRes.content[0].text);
    assert.strictEqual(inspectJson.ok, true);
    assert.ok(inspectJson.slidesByDevice?.iphone);

    const devRes: any = await client.callTool({ name: "list_connected_devices", arguments: {} });
    const devJson = JSON.parse(devRes.content[0].text);
    assert.strictEqual(devJson.ok, true);
    assert.ok(Array.isArray(devJson.devices));

    console.log(
      JSON.stringify(
        {
          ok: true,
          toolCount: names.length,
          stylesCount: stylesJson.count,
          deckValid: valJson.valid,
          connectedDeviceCount: devJson.devices.length,
        },
        null,
        2
      )
    );
  } finally {
    await client.close();
  }
}

main().catch((err) => {
  console.error("MCP test failed:", err);
  process.exit(1);
});
