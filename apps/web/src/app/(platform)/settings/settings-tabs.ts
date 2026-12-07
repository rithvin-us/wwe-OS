/** Settings sections, in tab order. A plain module: the server page and the
 * client workspace both read it. */
export const SETTINGS_TABS = ["profile", "company", "sign-in", "email", "sample"] as const;
export type SettingsTab = (typeof SETTINGS_TABS)[number];

export function settingsTab(value: string | undefined): SettingsTab {
  return SETTINGS_TABS.find((tab) => tab === value) ?? "profile";
}
