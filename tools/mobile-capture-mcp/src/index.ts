// tools/mobile-capture-mcp/src/index.ts
import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { CallToolRequestSchema, ListToolsRequestSchema } from "@modelcontextprotocol/sdk/types.js";
import { execFileSync, execSync, spawn } from "child_process";
import * as fs from "fs";
import * as http from "http";
import * as os from "os";
import * as path from "path";
import { fileURLToPath } from "url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

function resolveRepoRoot(): string {
  if (process.env.SCREENSHOTS_REPO_ROOT && fs.existsSync(process.env.SCREENSHOTS_REPO_ROOT)) {
    return path.resolve(process.env.SCREENSHOTS_REPO_ROOT);
  }
  const fromDist = path.resolve(__dirname, "../../..");
  if (fs.existsSync(path.join(fromDist, "template")) && fs.existsSync(path.join(fromDist, "scripts"))) {
    return fromDist;
  }
  return process.cwd();
}

const REPO_ROOT = resolveRepoRoot();

const VALID_LAYOUTS = new Set([
  "hero",
  "device-bottom",
  "device-top",
  "two-devices",
  "no-device",
  "split-landscape",
  "feature-graphic",
]);

const VALID_DEVICE_KEYS = new Set([
  "iphone",
  "ipad",
  "duo-outer",
  "duo-outer-landscape",
  "duo-inner",
  "duo-inner-landscape",
  "tvos",
  "watchos",
  "carplay",
  "mac",
  "android",
  "android-7",
  "android-10",
  "feature-graphic",
  "creative-universal",
  "creative-header",
  "creative-search",
]);

const LOCALE_RE = /^[a-zA-Z0-9]+(?:[-_][a-zA-Z0-9]+)*$/;

const server = new Server(
  { name: "advance-screenshots-mcp", version: "2.0.0" },
  { capabilities: { tools: {} } }
);

function textResponse(payload: unknown) {
  return {
    content: [{ type: "text" as const, text: typeof payload === "string" ? payload : JSON.stringify(payload, null, 2) }],
  };
}

function isCommandAvailable(cmd: string): boolean {
  try {
    const checkCmd = process.platform === "win32" ? `where ${cmd}` : `which ${cmd}`;
    execSync(checkCmd, { stdio: "ignore" });
    return true;
  } catch {
    return false;
  }
}

function resolveAdbPath(): string {
  try {
    execSync("adb version", { stdio: "ignore" });
    return "adb";
  } catch {}

  const candidates = [
    path.join(process.env.LOCALAPPDATA || "", "Android/Sdk/platform-tools/adb.exe"),
    path.join(process.env.ANDROID_HOME || "", "platform-tools/adb.exe"),
    path.join(process.env.ANDROID_SDK_ROOT || "", "platform-tools/adb.exe"),
    path.join(process.env.HOME || "", "Library/Android/sdk/platform-tools/adb"),
    path.join(process.env.HOME || "", "Android/Sdk/platform-tools/adb"),
  ];

  for (const candidate of candidates) {
    if (candidate && fs.existsSync(candidate)) {
      return candidate;
    }
  }
  return "adb";
}

function ensureWithinRepo(targetPath: string): string {
  const resolvedRoot = path.resolve(REPO_ROOT);
  const resolvedTarget = path.resolve(targetPath);
  const rel = path.relative(resolvedRoot, resolvedTarget);
  if (rel.startsWith("..") || path.isAbsolute(rel)) {
    throw new Error(`Path "${resolvedTarget}" is outside repository root "${resolvedRoot}".`);
  }
  return resolvedTarget;
}

function sanitizeAppId(appId: string): string {
  const cleaned = appId.trim();
  if (!cleaned || cleaned.includes("..") || cleaned.includes("/") || cleaned.includes("\\")) {
    throw new Error(`Invalid appId "${appId}".`);
  }
  return cleaned;
}

function runTsxScript(scriptRelPath: string, args: string[] = [], envExtra?: Record<string, string>) {
  const scriptPath = ensureWithinRepo(path.join(REPO_ROOT, scriptRelPath));
  const tsxCli = path.join(REPO_ROOT, "node_modules", "tsx", "dist", "cli.mjs");
  const execArgs = fs.existsSync(tsxCli) ? [tsxCli, scriptPath, ...args] : [scriptPath, ...args];
  const bin = fs.existsSync(tsxCli) ? process.execPath : (process.platform === "win32" ? "npx.cmd" : "npx");
  const finalArgs = fs.existsSync(tsxCli) ? execArgs : ["tsx", ...execArgs];

  return execFileSync(bin, finalArgs, {
    cwd: REPO_ROOT,
    env: { ...process.env, ...envExtra },
    encoding: "utf-8",
    timeout: 120_000,
  });
}

function runInlineTsx(tsCode: string, envExtra?: Record<string, string>): string {
  const tmpName = `.tmp_mcp_${Date.now()}_${Math.random().toString(36).slice(2, 8)}.mts`;
  const tmpPath = path.join(REPO_ROOT, tmpName);
  const tsxCli = path.join(REPO_ROOT, "node_modules", "tsx", "dist", "cli.mjs");
  fs.writeFileSync(tmpPath, tsCode, "utf-8");

  try {
    if (fs.existsSync(tsxCli)) {
      return execFileSync(process.execPath, [tsxCli, tmpPath], {
        cwd: REPO_ROOT,
        env: { ...process.env, ...envExtra },
        encoding: "utf-8",
        timeout: 90_000,
      });
    }
    const npxBin = process.platform === "win32" ? "npx.cmd" : "npx";
    return execFileSync(npxBin, ["tsx", tmpPath], {
      cwd: REPO_ROOT,
      env: { ...process.env, ...envExtra },
      encoding: "utf-8",
      timeout: 90_000,
    });
  } finally {
    try {
      if (fs.existsSync(tmpPath)) fs.unlinkSync(tmpPath);
    } catch {}
  }
}

function extractLastJson(stdout: string): any {
  const lines = stdout.split(/\r?\n/);
  for (let i = lines.length - 1; i >= 0; i--) {
    const trimmed = lines[i].trim();
    if (trimmed.startsWith("{") || trimmed.startsWith("[")) {
      return JSON.parse(trimmed);
    }
  }
  throw new Error("No JSON payload found in script output.");
}

function parseCoordinates(coordStr: string, screenWidth = 1080, screenHeight = 2400): { x: number; y: number } {
  if (coordStr.includes("%")) {
    const parts = coordStr.split(",").map((p) => p.trim().replace("%", ""));
    const xPct = parseFloat(parts[0]) / 100;
    const yPct = parseFloat(parts[1]) / 100;
    return {
      x: Math.round(xPct * screenWidth),
      y: Math.round(yPct * screenHeight),
    };
  }
  const parts = coordStr.split(",").map((p) => parseInt(p.trim(), 10));
  return { x: parts[0] || 0, y: parts[1] || 0 };
}

function validateDeckState(state: any) {
  const issues: Array<{ severity: "error" | "warning"; device?: string; slideId?: string; message: string }> = [];

  if (state?.schemaVersion !== 2 && state?.schemaVersion !== 3) {
    issues.push({
      severity: "error",
      message: `Expected schemaVersion 2 or 3, got ${JSON.stringify(state?.schemaVersion)}.`,
    });
  }

  const locales: string[] = Array.isArray(state?.locales) ? state.locales : [];
  if (locales.length === 0) {
    issues.push({ severity: "error", message: "`locales` must be a non-empty array." });
  } else {
    for (const loc of locales) {
      if (typeof loc !== "string" || !LOCALE_RE.test(loc)) {
        issues.push({ severity: "error", message: `Invalid locale code: ${JSON.stringify(loc)}.` });
      }
    }
  }

  if (typeof state?.locale !== "string" || (locales.length > 0 && !locales.includes(state.locale))) {
    issues.push({
      severity: "error",
      message: `Active \`locale\` (${JSON.stringify(state?.locale)}) must exist in \`locales\`.`,
    });
  }

  const deviceCounts: Record<string, number> = {};
  const slidesByDevice = state?.slidesByDevice;
  if (!slidesByDevice || typeof slidesByDevice !== "object" || Array.isArray(slidesByDevice)) {
    issues.push({ severity: "error", message: "`slidesByDevice` must be an object mapping device keys to slide arrays." });
  } else {
    const publicDir = path.join(REPO_ROOT, "template", "public");
    for (const [deviceKey, slides] of Object.entries(slidesByDevice)) {
      if (!VALID_DEVICE_KEYS.has(deviceKey)) {
        issues.push({ severity: "warning", device: deviceKey, message: `Unknown device key "${deviceKey}".` });
      }
      if (!Array.isArray(slides)) {
        issues.push({ severity: "error", device: deviceKey, message: `Device "${deviceKey}" slides must be an array.` });
        continue;
      }

      deviceCounts[deviceKey] = slides.length;
      const seenIds = new Set<string>();
      let prevLayout: string | null = null;

      slides.forEach((slide: any, idx: number) => {
        if (!slide || typeof slide !== "object") {
          issues.push({ severity: "error", device: deviceKey, message: `Slide ${idx} must be an object.` });
          return;
        }
        const sid = slide.id;
        if (typeof sid !== "string" || !sid.trim()) {
          issues.push({ severity: "error", device: deviceKey, message: `Slide ${idx} has empty or invalid id.` });
        } else if (seenIds.has(sid)) {
          issues.push({ severity: "error", device: deviceKey, slideId: sid, message: `Duplicate slide id "${sid}".` });
        } else {
          seenIds.add(sid);
        }

        if (!VALID_LAYOUTS.has(slide.layout)) {
          issues.push({
            severity: "error",
            device: deviceKey,
            slideId: String(sid || idx),
            message: `Invalid layout ${JSON.stringify(slide.layout)}.`,
          });
        } else if (prevLayout === slide.layout && slides.length >= 3) {
          issues.push({
            severity: "warning",
            device: deviceKey,
            slideId: String(sid || idx),
            message: `Consecutive slides share layout "${slide.layout}". Vary layouts for visual rhythm.`,
          });
        }
        prevLayout = typeof slide.layout === "string" ? slide.layout : null;

        if (typeof slide.screenshot === "string" && slide.screenshot.trim()) {
          const relAsset = slide.screenshot.replace(/^\/+/, "");
          const absAsset = path.resolve(publicDir, relAsset);
          if (!fs.existsSync(absAsset)) {
            issues.push({
              severity: "warning",
              device: deviceKey,
              slideId: String(sid || idx),
              message: `Referenced screenshot missing on disk: ${slide.screenshot}`,
            });
          }
        }

        if (slide.headline && typeof slide.headline === "object" && typeof state?.locale === "string") {
          const headlineText = slide.headline[state.locale];
          if (typeof headlineText === "string" && headlineText.replace(/\n/g, " ").trim().split(/\s+/).length > 10) {
            issues.push({
              severity: "warning",
              device: deviceKey,
              slideId: String(sid || idx),
              message: `Headline exceeds 10 words and may look cramped at thumbnail scale: ${JSON.stringify(headlineText)}`,
            });
          }
        }
      });
    }
  }

  return {
    valid: !issues.some((i) => i.severity === "error"),
    schemaVersion: state?.schemaVersion ?? null,
    appName: state?.appName || "",
    themeId: state?.themeId || "",
    connectedCanvas: Boolean(state?.connectedCanvas),
    deviceCounts,
    issues,
  };
}

function checkEditorHttp(port = 3000): Promise<{ running: boolean; statusCode: number | null }> {
  return new Promise((resolve) => {
    const req = http.get(`http://localhost:${port}`, (res) => {
      const code = res.statusCode ?? null;
      res.resume();
      resolve({ running: code === 200 || code === 304, statusCode: code });
    });
    req.on("error", () => resolve({ running: false, statusCode: null }));
    req.setTimeout(900, () => {
      req.destroy();
      resolve({ running: false, statusCode: null });
    });
  });
}

server.setRequestHandler(ListToolsRequestSchema, async () => {
  return {
    tools: [
      {
        name: "list_connected_devices",
        description: "List all connected Android devices/emulators and iOS simulators/physical devices.",
        inputSchema: { type: "object", properties: {} },
      },
      {
        name: "launch_app",
        description: "Launch the target mobile app on an active Android device/emulator or iOS simulator.",
        inputSchema: {
          type: "object",
          properties: {
            appId: { type: "string", description: "Package name (Android) or Bundle ID (iOS)" },
            platform: { type: "string", enum: ["android", "ios"] },
          },
          required: ["appId", "platform"],
        },
      },
      {
        name: "get_screen_state",
        description: "Capture the current screen PNG and UI accessibility hierarchy so the IDE chat model can visually inspect it.",
        inputSchema: {
          type: "object",
          properties: {
            outputFilename: { type: "string", description: "Optional temporary PNG filename" },
          },
        },
      },
      {
        name: "interact_with_element",
        description: "Perform tap, type, scroll_down, scroll_up, back, or wait actions on the connected mobile device.",
        inputSchema: {
          type: "object",
          properties: {
            action: { type: "string", enum: ["tap", "type", "scroll_down", "scroll_up", "back", "wait"] },
            targetText: { type: "string", description: "Visible text or accessibility identifier" },
            coordinates: { type: "string", description: "Coordinates e.g. '50%,80%' or '540,1920'" },
            inputValue: { type: "string", description: "Text value for 'type' action" },
          },
          required: ["action"],
        },
      },
      {
        name: "save_store_screenshot",
        description: "Capture a screenshot into projects/<appId>/screenshots/ and template/public/screenshots/, optionally sanitizing iOS/Android variants.",
        inputSchema: {
          type: "object",
          properties: {
            slideIndex: { type: "number", description: "1-based slide order number (1, 2, 3...)" },
            featureTag: { type: "string", description: "Descriptive label (e.g., 'dashboard', 'analytics')" },
            appId: { type: "string", description: "Optional project/app identifier under projects/<appId>/" },
            platform: { type: "string", enum: ["android", "ios"], description: "Source device platform (default: android)" },
            sanitize: { type: "boolean", description: "When true and appId is set, generate -ios.png and -android.png variants (default: true)" },
          },
          required: ["slideIndex", "featureTag"],
        },
      },
      {
        name: "sanitize_screenshots",
        description: "Run cross-platform system-bar sanitization on projects/<appId>/screenshots/ to generate clean iOS 9:41 and Android assets.",
        inputSchema: {
          type: "object",
          properties: {
            appId: { type: "string", description: "Project identifier under projects/<appId>/" },
          },
          required: ["appId"],
        },
      },
      {
        name: "detect_app_theme",
        description: "Analyze captured screenshots in projects/<appId>/screenshots/ to extract brand colors and optionally apply the matching themeId.",
        inputSchema: {
          type: "object",
          properties: {
            appId: { type: "string", description: "Project identifier under projects/<appId>/" },
            apply: { type: "boolean", description: "If true, writes detected themeId to template/app-store-screenshots.json" },
          },
          required: ["appId"],
        },
      },
      {
        name: "list_project_screenshots",
        description: "List all project folders, raw/sanitized screenshots, and template/public/screenshots assets.",
        inputSchema: {
          type: "object",
          properties: {
            appId: { type: "string", description: "Optional project identifier under projects/<appId>/" },
          },
        },
      },
      {
        name: "inspect_deck",
        description: "Inspect template/app-store-screenshots.json (or a specific project's app-store-screenshots.json).",
        inputSchema: {
          type: "object",
          properties: {
            appId: { type: "string", description: "Optional project identifier under projects/<appId>/" },
          },
        },
      },
      {
        name: "update_deck_slides",
        description: "Atomically update a device deck in template/app-store-screenshots.json after validating all invariants.",
        inputSchema: {
          type: "object",
          properties: {
            device: { type: "string", description: "Target device key (e.g. 'iphone', 'android', 'ipad', 'mac')" },
            slides: { type: "array", description: "Array of slide objects ({ id, layout, label, headline, screenshot, inverted, ... })" },
            appName: { type: "string", description: "Optional appName override" },
            themeId: { type: "string", description: "Optional themeId override" },
            connectedCanvas: { type: "boolean", description: "Optional connectedCanvas boolean" },
            syncAppId: { type: "string", description: "Optional project id under projects/<syncAppId>/ to sync" },
          },
          required: ["device", "slides"],
        },
      },
      {
        name: "validate_deck",
        description: "Validate template/app-store-screenshots.json (or a specified deckPath) for schemaVersion, locales, unique IDs, layouts, and missing images.",
        inputSchema: {
          type: "object",
          properties: {
            deckPath: { type: "string", description: "Optional workspace-relative or absolute path to an app-store-screenshots.json file" },
          },
        },
      },
      {
        name: "list_available_styles",
        description: "List all 18 named visual style specs under skills/advance-screenshots/style-prompts/.",
        inputSchema: { type: "object", properties: {} },
      },
      {
        name: "editor_server",
        description: "Check status, start, or stop the Next.js connected-canvas visual editor server.",
        inputSchema: {
          type: "object",
          properties: {
            action: { type: "string", enum: ["status", "start", "stop"] },
            port: { type: "number", description: "HTTP port (default: 3000)" },
          },
          required: ["action"],
        },
      },
    ],
  };
});

server.setRequestHandler(CallToolRequestSchema, async (request) => {
  const { name, arguments: rawArgs } = request.params;
  const args = (rawArgs || {}) as Record<string, any>;
  const projectScreenshotsDir = path.join(REPO_ROOT, "template", "public", "screenshots");
  if (!fs.existsSync(projectScreenshotsDir)) {
    fs.mkdirSync(projectScreenshotsDir, { recursive: true });
  }

  const hasMaestro = isCommandAvailable("maestro");
  const adbCmd = resolveAdbPath();
  const hasAdb = (() => {
    try {
      execFileSync(adbCmd, ["version"], { stdio: "ignore" });
      return true;
    } catch {
      return false;
    }
  })();

  switch (name) {
    case "list_connected_devices": {
      try {
        const out = runInlineTsx(
          'import { detectAllConnectedDevices } from "./scripts/device-detector.js";\n' +
            "const devices = detectAllConnectedDevices();\n" +
            "console.log(JSON.stringify({ ok: true, count: devices.length, devices }));\n"
        );
        return textResponse(extractLastJson(out));
      } catch (err: any) {
        return textResponse({ ok: false, error: err?.message || String(err), devices: [] });
      }
    }

    case "launch_app": {
      const appId = sanitizeAppId(String(args.appId || ""));
      const platform = String(args.platform || "android");
      try {
        if (platform === "android") {
          if (hasAdb) {
            execFileSync(adbCmd, ["shell", "monkey", "-p", appId, "-c", "android.intent.category.LAUNCHER", "1"], {
              stdio: "pipe",
            });
            return textResponse({ ok: true, platform: "android", appId, message: `App ${appId} launched on Android via ADB.` });
          }
          return textResponse({ ok: false, simulated: true, message: `[Simulated] ADB not found in PATH for ${appId}.` });
        }
        if (process.platform === "darwin") {
          execFileSync("xcrun", ["simctl", "launch", "booted", appId], { stdio: "pipe" });
          return textResponse({ ok: true, platform: "ios", appId, message: `App ${appId} launched on iOS Simulator.` });
        }
        return textResponse({ ok: false, simulated: true, message: `iOS Simulator launch requires macOS (requested ${appId}).` });
      } catch (err: any) {
        return textResponse({ ok: false, error: err?.message || String(err) });
      }
    }

    case "get_screen_state": {
      const outputFilename = path.basename(String(args.outputFilename || "screen-state.png"));
      const tempPath = path.resolve(os.tmpdir(), outputFilename);
      let hierarchy = "";

      if (hasMaestro) {
        try {
          execSync(`maestro screenshot "${tempPath}"`, { stdio: "pipe" });
          hierarchy = execSync("maestro hierarchy", { encoding: "utf-8", stdio: "pipe" });
        } catch {
          hierarchy = "Maestro hierarchy unavailable.";
        }
      } else if (hasAdb) {
        try {
          const buf = execFileSync(adbCmd, ["exec-out", "screencap", "-p"], { maxBuffer: 30 * 1024 * 1024 });
          fs.writeFileSync(tempPath, buf);
          try {
            execFileSync(adbCmd, ["shell", "uiautomator", "dump", "/sdcard/adv_window_dump.xml"], { stdio: "ignore", timeout: 8000 });
            hierarchy = execFileSync(adbCmd, ["shell", "cat", "/sdcard/adv_window_dump.xml"], { encoding: "utf-8", timeout: 5000 });
          } catch {
            hierarchy = "Captured via ADB screencap. UI XML dump unavailable.";
          }
        } catch {
          hierarchy = "ADB screencap failed.";
        }
      }

      if (!fs.existsSync(tempPath) || fs.statSync(tempPath).size === 0) {
        const fallbackPng = path.join(REPO_ROOT, "example.png");
        if (fs.existsSync(fallbackPng)) {
          fs.copyFileSync(fallbackPng, tempPath);
        }
        hierarchy = hierarchy || "No live device detected; returned fallback preview image.";
      }

      const base64Img = fs.existsSync(tempPath) ? fs.readFileSync(tempPath).toString("base64") : "";
      const content: Array<{ type: "text"; text: string } | { type: "image"; data: string; mimeType: string }> = [
        { type: "text", text: JSON.stringify({ repoRoot: REPO_ROOT, hierarchySummary: hierarchy.slice(0, 2500) }) },
      ];
      if (base64Img) {
        content.push({ type: "image", data: base64Img, mimeType: "image/png" });
      }
      return { content };
    }

    case "interact_with_element": {
      const { action, targetText, coordinates, inputValue } = args;
      const scriptsDir = path.join(REPO_ROOT, "scripts");

      if (action === "wait") {
        await new Promise((r) => setTimeout(r, 1500));
        return textResponse({ ok: true, action: "wait", waitedMs: 1500 });
      }

      if (hasMaestro) {
        try {
          if (action === "tap") {
            if (targetText) {
              execSync(`maestro test -e TARGET="${targetText}" "${path.join(scriptsDir, "tap-text.yaml")}"`, { stdio: "pipe" });
            } else if (coordinates) {
              execSync(`maestro test -e POINT="${coordinates}" "${path.join(scriptsDir, "tap-point.yaml")}"`, { stdio: "pipe" });
            }
          } else if (action === "type") {
            execSync(`maestro test -e TEXT="${inputValue}" "${path.join(scriptsDir, "input-text.yaml")}"`, { stdio: "pipe" });
          } else if (action === "scroll_down") {
            execSync(`maestro test "${path.join(scriptsDir, "scroll-down.yaml")}"`, { stdio: "pipe" });
          } else if (action === "scroll_up") {
            execSync(`maestro test "${path.join(scriptsDir, "scroll-up.yaml")}"`, { stdio: "pipe" });
          } else if (action === "back") {
            execSync(`maestro test -e KEY="Back" "${path.join(scriptsDir, "back.yaml")}"`, { stdio: "pipe" });
          }
          return textResponse({ ok: true, backend: "maestro", action });
        } catch {}
      }

      if (hasAdb) {
        try {
          if (action === "tap" && coordinates) {
            const { x, y } = parseCoordinates(String(coordinates));
            execFileSync(adbCmd, ["shell", "input", "tap", String(x), String(y)], { stdio: "pipe" });
          } else if (action === "type" && inputValue) {
            const escaped = String(inputValue).replace(/ /g, "%s");
            execFileSync(adbCmd, ["shell", "input", "text", escaped], { stdio: "pipe" });
          } else if (action === "scroll_down") {
            execFileSync(adbCmd, ["shell", "input", "swipe", "540", "1800", "540", "600", "300"], { stdio: "pipe" });
          } else if (action === "scroll_up") {
            execFileSync(adbCmd, ["shell", "input", "swipe", "540", "600", "540", "1800", "300"], { stdio: "pipe" });
          } else if (action === "back") {
            execFileSync(adbCmd, ["shell", "input", "keyevent", "4"], { stdio: "pipe" });
          } else {
            return textResponse({ ok: false, error: `Action '${action}' requires coordinates or inputValue when using ADB.` });
          }
          return textResponse({ ok: true, backend: "adb", action });
        } catch (adbErr: any) {
          return textResponse({ ok: false, backend: "adb", error: adbErr?.message || String(adbErr) });
        }
      }

      return textResponse({ ok: false, simulated: true, action, message: "No Maestro or ADB device available." });
    }

    case "save_store_screenshot": {
      const slideIndex = Number(args.slideIndex);
      const featureTag = String(args.featureTag || "screen");
      const appId = args.appId ? sanitizeAppId(String(args.appId)) : "";
      const platform = args.platform === "ios" ? "ios" : "android";
      const sanitize = args.sanitize !== false;

      if (!Number.isInteger(slideIndex) || slideIndex < 1 || slideIndex > 20) {
        return textResponse({ ok: false, error: "slideIndex must be an integer between 1 and 20." });
      }

      const templateDest = path.join(projectScreenshotsDir, `slide-${slideIndex}.png`);
      let targetRaw = templateDest;
      if (appId) {
        const projShotsDir = ensureWithinRepo(path.join(REPO_ROOT, "projects", appId, "screenshots"));
        fs.mkdirSync(projShotsDir, { recursive: true });
        targetRaw = path.join(projShotsDir, `slide-${slideIndex}.png`);
      }

      let captured = false;
      if (hasMaestro) {
        try {
          execSync(`maestro screenshot "${targetRaw}"`, { stdio: "pipe" });
          captured = fs.existsSync(targetRaw) && fs.statSync(targetRaw).size > 1000;
        } catch {}
      }
      if (!captured && hasAdb) {
        try {
          const buf = execFileSync(adbCmd, ["exec-out", "screencap", "-p"], { maxBuffer: 30 * 1024 * 1024 });
          if (buf.length > 1000) {
            fs.writeFileSync(targetRaw, buf);
            captured = true;
          }
        } catch {}
      }

      if (!captured) {
        return textResponse({
          ok: false,
          error: "Could not capture screenshot from a connected device (Maestro/ADB unavailable or failed).",
        });
      }

      if (targetRaw !== templateDest) {
        fs.copyFileSync(targetRaw, templateDest);
      }

      let variants: unknown = null;
      if (appId && sanitize) {
        try {
          const out = runInlineTsx(
            'import { processScreenshotCrossPlatform } from "./scripts/system-bar-cropper.js";\n' +
              'import * as fs from "fs";\n' +
              "const raw = process.env.RAW_PATH!;\n" +
              "const pIos = process.env.P_IOS!;\n" +
              "const pAnd = process.env.P_AND!;\n" +
              'const plat = process.env.PLAT as "android" | "ios";\n' +
              "const res = await processScreenshotCrossPlatform(raw, pIos, pAnd, plat);\n" +
              "fs.copyFileSync(pIos, process.env.T_IOS!);\n" +
              "fs.copyFileSync(pAnd, process.env.T_AND!);\n" +
              "console.log(JSON.stringify(res));\n",
            {
              RAW_PATH: targetRaw,
              P_IOS: path.join(path.dirname(targetRaw), `slide-${slideIndex}-ios.png`),
              P_AND: path.join(path.dirname(targetRaw), `slide-${slideIndex}-android.png`),
              T_IOS: path.join(projectScreenshotsDir, `slide-${slideIndex}-ios.png`),
              T_AND: path.join(projectScreenshotsDir, `slide-${slideIndex}-android.png`),
              PLAT: platform,
            }
          );
          variants = extractLastJson(out);
        } catch (err: any) {
          variants = { warning: err?.message || String(err) };
        }
      }

      return textResponse({
        ok: true,
        slideIndex,
        featureTag,
        rawPath: targetRaw,
        templatePath: templateDest,
        variants,
      });
    }

    case "sanitize_screenshots": {
      const appId = sanitizeAppId(String(args.appId || ""));
      try {
        const stdout = runTsxScript("scripts/reprocess-existing-slides.ts", [appId]);
        return textResponse({ ok: true, appId, output: stdout.trim() });
      } catch (err: any) {
        return textResponse({ ok: false, appId, error: err?.message || String(err) });
      }
    }

    case "detect_app_theme": {
      const appId = sanitizeAppId(String(args.appId || ""));
      const apply = Boolean(args.apply);
      const projectDir = ensureWithinRepo(path.join(REPO_ROOT, "projects", appId));
      const templateDir = path.join(REPO_ROOT, "template");
      if (!fs.existsSync(path.join(projectDir, "screenshots"))) {
        return textResponse({ ok: false, error: `Screenshots folder not found for "${appId}".` });
      }
      try {
        const out = runInlineTsx(
          'import { detectAppPalette, applyAutoThemeToProject } from "./scripts/auto-theme-detector.js";\n' +
            "const projectDir = process.env.PROJECT_DIR!;\n" +
            "const templateDir = process.env.TEMPLATE_DIR!;\n" +
            'const apply = process.env.APPLY === "1";\n' +
            "const palette = apply ? await applyAutoThemeToProject(projectDir, templateDir) : await detectAppPalette(`${projectDir}/screenshots`);\n" +
            "console.log(JSON.stringify({ ok: true, applied: apply, palette }));\n",
          { PROJECT_DIR: projectDir, TEMPLATE_DIR: templateDir, APPLY: apply ? "1" : "0" }
        );
        return textResponse(extractLastJson(out));
      } catch (err: any) {
        return textResponse({ ok: false, error: err?.message || String(err) });
      }
    }

    case "list_project_screenshots": {
      const projectsRoot = path.join(REPO_ROOT, "projects");
      const projects = fs.existsSync(projectsRoot)
        ? fs
            .readdirSync(projectsRoot, { withFileTypes: true })
            .filter((d) => d.isDirectory() && !d.name.startsWith("."))
            .map((d) => d.name)
            .sort()
        : [];

      const appId = args.appId ? sanitizeAppId(String(args.appId)) : "";
      const projectScreenshots: Array<{ name: string; path: string; sizeBytes: number }> = [];
      if (appId) {
        const shotsDir = ensureWithinRepo(path.join(projectsRoot, appId, "screenshots"));
        if (fs.existsSync(shotsDir)) {
          for (const entry of fs.readdirSync(shotsDir).sort()) {
            if (entry.toLowerCase().endsWith(".png")) {
              const full = path.join(shotsDir, entry);
              projectScreenshots.push({ name: entry, path: full, sizeBytes: fs.statSync(full).size });
            }
          }
        }
      }

      const templateScreenshots: Array<{ publicPath: string; sizeBytes: number }> = [];
      const walk = (dir: string) => {
        if (!fs.existsSync(dir)) return;
        for (const item of fs.readdirSync(dir, { withFileTypes: true })) {
          const full = path.join(dir, item.name);
          if (item.isDirectory()) {
            walk(full);
          } else if (item.name.toLowerCase().endsWith(".png")) {
            const rel = path.relative(path.join(REPO_ROOT, "template", "public"), full).replace(/\\/g, "/");
            templateScreenshots.push({ publicPath: `/${rel}`, sizeBytes: fs.statSync(full).size });
          }
        }
      };
      walk(projectScreenshotsDir);

      return textResponse({
        ok: true,
        repoRoot: REPO_ROOT,
        projects,
        requestedAppId: appId || null,
        projectScreenshots,
        templateScreenshots,
      });
    }

    case "inspect_deck": {
      const appId = args.appId ? sanitizeAppId(String(args.appId)) : "";
      const deckPath = appId
        ? ensureWithinRepo(path.join(REPO_ROOT, "projects", appId, "app-store-screenshots.json"))
        : path.join(REPO_ROOT, "template", "app-store-screenshots.json");

      if (!fs.existsSync(deckPath)) {
        return textResponse({ ok: false, error: `Deck file not found: ${deckPath}` });
      }
      const state = JSON.parse(fs.readFileSync(deckPath, "utf-8"));
      return textResponse({
        ok: true,
        path: deckPath,
        schemaVersion: state.schemaVersion,
        appName: state.appName,
        themeId: state.themeId,
        connectedCanvas: state.connectedCanvas,
        device: state.device,
        locale: state.locale,
        locales: state.locales,
        scene: state.scene,
        slidesByDevice: state.slidesByDevice,
      });
    }

    case "update_deck_slides": {
      const device = String(args.device || "");
      const slides = args.slides;
      if (!VALID_DEVICE_KEYS.has(device)) {
        return textResponse({ ok: false, error: `Unsupported device key "${device}".` });
      }
      if (!Array.isArray(slides) || slides.length === 0) {
        return textResponse({ ok: false, error: "`slides` must be a non-empty array." });
      }

      const targetPath = path.join(REPO_ROOT, "template", "app-store-screenshots.json");
      if (!fs.existsSync(targetPath)) {
        return textResponse({ ok: false, error: `Deck file not found: ${targetPath}` });
      }

      const state = JSON.parse(fs.readFileSync(targetPath, "utf-8"));
      if (typeof args.appName === "string" && args.appName.trim()) {
        state.appName = args.appName.trim();
      }
      if (typeof args.themeId === "string" && args.themeId.trim()) {
        state.themeId = args.themeId.trim();
      }
      if (typeof args.connectedCanvas === "boolean") {
        state.connectedCanvas = args.connectedCanvas;
      }
      state.slidesByDevice = state.slidesByDevice || {};
      state.slidesByDevice[device] = slides;

      const validation = validateDeckState(state);
      if (!validation.valid) {
        return textResponse({ ok: false, error: "Validation failed; deck was not overwritten.", validation });
      }

      const tmpPath = path.join(path.dirname(targetPath), `.deck_${Date.now()}.tmp`);
      fs.writeFileSync(tmpPath, JSON.stringify(state, null, 2) + "\n", "utf-8");
      fs.renameSync(tmpPath, targetPath);

      let syncedProjectPath: string | null = null;
      if (typeof args.syncAppId === "string" && args.syncAppId.trim()) {
        const cleanSync = sanitizeAppId(args.syncAppId);
        const projJson = ensureWithinRepo(path.join(REPO_ROOT, "projects", cleanSync, "app-store-screenshots.json"));
        fs.mkdirSync(path.dirname(projJson), { recursive: true });
        fs.copyFileSync(targetPath, projJson);
        syncedProjectPath = projJson;
      }

      return textResponse({ ok: true, updatedPath: targetPath, syncedProjectPath, validation });
    }

    case "validate_deck": {
      const rawDeckPath = typeof args.deckPath === "string" ? args.deckPath.trim() : "";
      const targetPath = rawDeckPath
        ? ensureWithinRepo(path.isAbsolute(rawDeckPath) ? rawDeckPath : path.join(REPO_ROOT, rawDeckPath))
        : path.join(REPO_ROOT, "template", "app-store-screenshots.json");

      if (!fs.existsSync(targetPath)) {
        return textResponse({
          valid: false,
          issues: [{ severity: "error", message: `Deck file not found: ${targetPath}` }],
        });
      }
      try {
        const state = JSON.parse(fs.readFileSync(targetPath, "utf-8"));
        return textResponse(validateDeckState(state));
      } catch (err: any) {
        return textResponse({
          valid: false,
          issues: [{ severity: "error", message: `Invalid JSON: ${err?.message || String(err)}` }],
        });
      }
    }

    case "list_available_styles": {
      const stylesDir = path.join(REPO_ROOT, "skills", "advance-screenshots", "style-prompts");
      const styles: Array<{ slug: string; fileSlug: string; title: string; path: string }> = [];
      if (fs.existsSync(stylesDir)) {
        for (const file of fs.readdirSync(stylesDir).sort()) {
          if (!file.endsWith(".md") || file.startsWith("_")) continue;
          const fileSlug = file.replace(/\.md$/, "");
          const slug = fileSlug.replace(/^\d+-/, "");
          const full = path.join(stylesDir, file);
          let title = slug.replace(/-/g, " ");
          try {
            const firstHeading = fs
              .readFileSync(full, "utf-8")
              .split(/\r?\n/)
              .find((l) => l.startsWith("# "));
            if (firstHeading) title = firstHeading.slice(2).trim();
          } catch {}
          styles.push({ slug, fileSlug, title, path: full });
        }
      }
      return textResponse({
        ok: true,
        count: styles.length,
        qualityBarPath: path.join(stylesDir, "_QUALITY_BAR.md"),
        styles,
      });
    }

    case "editor_server": {
      const action = String(args.action || "status");
      const port = Number(args.port || 3000);
      const url = `http://localhost:${port}`;

      if (action === "status") {
        const status = await checkEditorHttp(port);
        return textResponse({ ok: true, url, ...status });
      }

      if (action === "stop") {
        try {
          const out = runTsxScript("scripts/kill-server.ts");
          return textResponse({ ok: true, port, output: out.trim() });
        } catch (err: any) {
          return textResponse({ ok: false, error: err?.message || String(err) });
        }
      }

      if (action === "start") {
        const current = await checkEditorHttp(port);
        if (current.running) {
          return textResponse({ ok: true, alreadyRunning: true, url });
        }
        const templateDir = path.join(REPO_ROOT, "template");
        const nextBin = path.join(templateDir, "node_modules", "next", "dist", "bin", "next");
        const cmd = fs.existsSync(nextBin) ? process.execPath : (process.platform === "win32" ? "npm.cmd" : "npm");
        const cmdArgs = fs.existsSync(nextBin) ? [nextBin, "dev", "-p", String(port)] : ["run", "dev", "--", "-p", String(port)];

        const child = spawn(cmd, cmdArgs, {
          cwd: templateDir,
          detached: true,
          stdio: "ignore",
          shell: false,
        });
        child.unref();

        let ready = false;
        for (let i = 0; i < 16; i++) {
          await new Promise((r) => setTimeout(r, 500));
          const check = await checkEditorHttp(port);
          if (check.running) {
            ready = true;
            break;
          }
        }
        return textResponse({ ok: true, alreadyRunning: false, pid: child.pid, ready, url });
      }

      return textResponse({ ok: false, error: `Unknown editor_server action "${action}".` });
    }

    default:
      throw new Error(`Tool ${name} not recognized.`);
  }
});

const transport = new StdioServerTransport();
await server.connect(transport);
