/**
 * Rithu AI settings vocabulary, shared by the settings page (client) and the
 * chatbot route (server) so a saved choice always means the same directive.
 * Client-safe: plain data only.
 */

export interface FocusMode {
  id: string;
  name: string;
  summary: string;
  /** Appended to Rithu's system prompt while this mode is saved. */
  directive: string;
}

export const FOCUS_MODES: FocusMode[] = [
  {
    id: "",
    name: "Everyday",
    summary: "No special priorities. Rithu answers what you ask",
    directive: "",
  },
  {
    id: "peak_season",
    name: "Peak season",
    summary: "Purchase orders, vendor deliveries and site work first",
    directive:
      "Operational focus: peak season. Prioritize purchase order tracking, vendor delivery deadlines and equipment deployment. Keep answers short and action-oriented.",
  },
  {
    id: "tax_audit_season",
    name: "Tax and audit",
    summary: "Invoice checks, GST reconciliation and statutory registers",
    directive:
      "Operational focus: tax and audit season. Check invoice amounts against purchase orders, flag missing delivery challans, and point out statutory HR register gaps.",
  },
  {
    id: "monsoon_surge",
    name: "Monsoon",
    summary: "Pump servicing, site readiness and emergency stock",
    directive:
      "Operational focus: monsoon. Watch water infrastructure equipment, pump servicing logs and operational readiness. Flag anomalies first.",
  },
  {
    id: "off_season_maint",
    name: "Off-season",
    summary: "Contract renewals, vendor terms and training records",
    directive:
      "Operational focus: off-season maintenance. Focus on vendor contract renewals, service-level reviews and employee training records.",
  },
];

export function focusDirective(id: string | undefined): string {
  return FOCUS_MODES.find((mode) => mode.id === (id ?? ""))?.directive ?? "";
}

export interface ModelOption {
  id: string;
  name: string;
  summary: string;
  /** Provider key reported by the platform AI health endpoint. */
  provider: "gemini" | "anthropic";
}

/** Must stay a subset of `platform/ai/providers.py` MODELS. */
export const MODEL_OPTIONS: ModelOption[] = [
  {
    id: "gemini-flash-latest",
    name: "Gemini Flash",
    summary: "Fast, reads images and scans",
    provider: "gemini",
  },
  {
    id: "claude-haiku-4-5",
    name: "Claude Haiku 4.5",
    summary: "Quick, careful with numbers",
    provider: "anthropic",
  },
  {
    id: "claude-sonnet-4-5",
    name: "Claude Sonnet 4.5",
    summary: "Slower, best for long documents",
    provider: "anthropic",
  },
];

export const DEFAULT_MODEL = "gemini-flash-latest";

export interface ToneOption {
  id: "precise" | "balanced" | "creative";
  name: string;
  temperature: number;
}

/** Temperature, presented as how freely Rithu words its answers. */
export const TONE_OPTIONS: ToneOption[] = [
  { id: "precise", name: "Precise", temperature: 0.2 },
  { id: "balanced", name: "Balanced", temperature: 0.5 },
  { id: "creative", name: "Free", temperature: 0.9 },
];

export function toneFor(temperature: number | undefined): ToneOption["id"] {
  if (typeof temperature !== "number") {
    return "balanced";
  }
  let best = TONE_OPTIONS[1];
  for (const option of TONE_OPTIONS) {
    if (Math.abs(option.temperature - temperature) < Math.abs(best.temperature - temperature)) {
      best = option;
    }
  }
  return best.id;
}
