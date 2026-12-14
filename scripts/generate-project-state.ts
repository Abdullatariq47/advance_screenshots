// scripts/generate-project-state.ts
import * as fs from "fs";
import * as path from "path";

export interface SlideConfig {
  id: string;
  order: number;
  screenshotFileName: string;
  secondaryScreenshotFileName?: string;
  topLabel: string;
  headline: string;
  subtext: string;
  inverted?: boolean;
  layoutVariant?: "hero" | "device-bottom" | "device-top" | "two-devices" | "no-device" | "split-landscape" | string;
  callout?: {
    title: string;
    description: string;
    focusX: number;
    focusY: number;
    zoom: number;
  };
}

const VALID_DECK_LAYOUTS = new Set([
  "hero",
  "device-bottom",
  "device-top",
  "two-devices",
  "no-device",
  "split-landscape",
]);

function resolvePlatformScreenshot(
  fileName: string,
  fallbackIndex: number,
  platform: "ios" | "android",
  publicScreenshotsDir: string
): string {
  const numMatch = fileName.match(/slide-(\d+)\.png$/i);
  const slideNum = numMatch ? numMatch[1] : String(fallbackIndex);
  const iosFileName = `slide-${slideNum}-ios.png`;
  const androidFileName = `slide-${slideNum}-android.png`;

  if (platform === "ios" && fs.existsSync(path.join(publicScreenshotsDir, iosFileName))) {
    return `/screenshots/${iosFileName}`;
  }
  if (platform === "android" && fs.existsSync(path.join(publicScreenshotsDir, androidFileName))) {
    return `/screenshots/${androidFileName}`;
  }
  return `/screenshots/${fileName}`;
}

export function buildAppStoreScreenshotsJson(
  appName: string,
  stylePreset: string,
  accentColor: string,
  slides: SlideConfig[],
  appId?: string
) {
  const templatePath = path.resolve(process.cwd(), "template/app-store-screenshots.json");
  const publicScreenshotsDir = path.resolve(process.cwd(), "template/public/screenshots");

  const createSlideObject = (s: SlideConfig, idx: number, platform: "ios" | "android") => {
    let layout: string = "device-bottom";
    if (s.layoutVariant && VALID_DECK_LAYOUTS.has(s.layoutVariant)) {
      layout = s.layoutVariant;
    } else if (idx === 0 || (idx === slides.length - 1 && slides.length > 3)) {
      layout = "hero";
    } else if (idx === 1 || (idx === 4 && slides.length >= 6)) {
      layout = "two-devices";
    }

    const screenshotPath = resolvePlatformScreenshot(
      s.screenshotFileName,
      idx + 1,
      platform,
      publicScreenshotsDir
    );

    const slideObj: any = {
      id: `s_pipeline_${idx + 1}`,
      layout,
      label: { en: (s.topLabel || "FEATURE").toUpperCase() },
      headline: { en: s.headline || "Headline Goes Here" },
      screenshot: screenshotPath,
    };

    if (typeof s.inverted === "boolean") {
      slideObj.inverted = s.inverted;
    }

    if (layout === "two-devices") {
      if (s.secondaryScreenshotFileName) {
        slideObj.screenshotSecondary = resolvePlatformScreenshot(
          s.secondaryScreenshotFileName,
          idx + 1,
          platform,
          publicScreenshotsDir
        );
      } else {
        const secIndex = idx === 1 ? 1 : idx === 4 ? 6 : idx + 1;
        slideObj.screenshotSecondary = resolvePlatformScreenshot(
          `slide-${secIndex}.png`,
          secIndex,
          platform,
          publicScreenshotsDir
        );
      }
    }

    if (s.callout) {
      slideObj.callout = {
        focusX: s.callout.focusX > 1 ? s.callout.focusX / 100 : s.callout.focusX,
        focusY: s.callout.focusY > 1 ? s.callout.focusY / 100 : s.callout.focusY,
        zoom: s.callout.zoom || 1.8,
        shape: "circle",
      };
    }

    return slideObj;
  };

  const templateSlidesIos = slides.map((s, idx) => createSlideObject(s, idx, "ios"));
  const templateSlidesAndroid = slides.map((s, idx) => createSlideObject(s, idx, "android"));

  const projectState = {
    schemaVersion: 3,
    appName: appName || "Mobile App",
    themeId: stylePreset || "swiss-grid-bold",
    fontId: "helvetica-neue",
    connectedCanvas: false,
    locales: ["en"],
    locale: "en",
    device: "android",
    orientation: "portrait",
    appIcon: "/mockup.png",
    scene: {
      backdrop: "grid",
      span: false,
      decoration: "none",
      shadow: 28,
      glow: 0,
      tilt: 0,
      headlineWeight: 700,
      headlineScale: 1,
      headlineCase: "as-typed",
      captionAlign: "center",
    },
    slidesByDevice: {
      iphone: templateSlidesIos,
      ipad: templateSlidesIos,
      android: templateSlidesAndroid,
      "android-7": templateSlidesAndroid,
      "android-10": templateSlidesAndroid,
    },
    meta: {
      appName: appName || "Mobile App",
      appId: appId || "default-app",
      lastModified: new Date().toISOString(),
      stylePreset: stylePreset || "swiss-grid-bold",
    },
    globalStyles: {
      fontFamily: "Inter",
      backgroundColor: "#F2F1EC",
      primaryColor: accentColor || "#C23B00",
      accentColor: accentColor || "#C23B00",
      deviceFrame: "iphone-16-pro",
      showAppIcon: true,
      appIconPath: "/mockup.png",
    },
  };

  fs.writeFileSync(templatePath, JSON.stringify(projectState, null, 2), "utf-8");
  console.log(`[State Generator] Successfully generated balanced rhythm deck in ${templatePath}`);
}
