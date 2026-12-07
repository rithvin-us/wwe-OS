"use client";

import { Capacitor } from "@capacitor/core";
import { SplashScreen } from "@capacitor/splash-screen";
import { useEffect } from "react";

/**
 * Hides the Android splash once the first page has painted.
 *
 * `launchAutoHide` is off in capacitor.config.ts, so the web app decides when
 * it is ready. This lives in the root layout because the first page a
 * signed-out user sees is /login, outside the platform shell: when only the
 * shell hid the splash, the app sat on it forever until someone signed in.
 */
export function NativeSplash() {
  useEffect(() => {
    if (!Capacitor.isNativePlatform()) {
      return;
    }
    void SplashScreen.hide();
  }, []);
  return null;
}
