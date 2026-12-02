import type { CapacitorConfig } from "@capacitor/cli";

// The Android app is a wrapper around the deployed web app. Set
// CAP_SERVER_URL to the production web URL when running `cap sync`.
// CAP_DEBUG=1 (debug builds only) turns on WebView debugging and lets the
// wrapper load plain-HTTP pages, e.g. a dev server on the local network.
const SERVER_URL = process.env.CAP_SERVER_URL || "https://web-vert-six-63.vercel.app";
const DEBUG = process.env.CAP_DEBUG === "1";

const config: CapacitorConfig = {
  appId: "com.wweos.web",
  appName: "WWE OS Web",
  webDir: "public",
  server: {
    url: SERVER_URL,
    cleartext: DEBUG,
  },
  android: {
    allowMixedContent: DEBUG,
    captureInput: true,
    webContentsDebuggingEnabled: DEBUG,
  },
  plugins: {
    SplashScreen: {
      // Held open until the app shell explicitly hides it (see app-shell.tsx)
      // so the fade never happens over a blank WebView mid-load.
      launchAutoHide: false,
      launchFadeOutDuration: 300,
      androidScaleType: "CENTER_CROP",
    },
  },
};

export default config;
