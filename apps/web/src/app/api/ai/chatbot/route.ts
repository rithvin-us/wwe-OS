import { NextResponse } from "next/server";

import {
  currentPeriod,
  financialSummary,
  formatValue,
  type LiveFinancials,
  monthlyAmountFor,
} from "@/config/dashboard";
import { ApiRequestError } from "@/lib/api/envelope";
import { djangoFetch, isAuthenticated } from "@/lib/api/server";
import { getDocuments } from "@/lib/dms";
import { getEmployees } from "@/lib/hr";
import { getInvoiceStats } from "@/lib/invoices";
import { getPurchaseBillStats, getPurchaseInsights, getVendors } from "@/lib/purchase";

export interface ChatMessage {
  id: string;
  sender: "user" | "rithu";
  text: string;
  timestamp: string;
  fileAttachment?: {
    name: string;
    type: string;
    size: number;
    dataUrl?: string;
  };
  emailDraft?: {
    to: string;
    subject: string;
    body: string;
  };
  relatedDocs?: Array<{
    title: string;
    path: string;
    category: string;
    date: string;
  }>;
  suggestedPrompts?: string[];
}

/** Trimmed message shape the widget sends back for multi-turn context —
 * no dataUrl, so a large attachment doesn't get re-uploaded every turn. */
export interface HistoryTurn {
  sender: "user" | "rithu";
  text: string;
  fileAttachment?: { name: string; type: string };
}

type SlashIntent = "explain" | "summarize" | "email" | "docs" | "stats";

const SLASH_COMMAND_INTENTS: Record<string, SlashIntent> = {
  "/explain": "explain",
  "/summarize": "summarize",
  "/summarise": "summarize",
  "/email": "email",
  "/mail": "email",
  "/docs": "docs",
  "/stats": "stats",
};

const SEASON_DIRECTIVES: Record<string, string> = {
  peak_season:
    "Operational Focus: Peak Season. Prioritize purchase order tracking, vendor delivery deadlines, and equipment deployment. Keep answers ultra-concise and action-oriented.",
  tax_audit_season:
    "Operational Focus: Tax & Audit Season. Audit all invoice amounts against purchase orders, flag missing delivery challans, and ensure statutory HR register compliance.",
  monsoon_surge:
    "Operational Focus: Monsoon Surge. Monitor water infrastructure equipment, pump servicing logs, and operational readiness. Flag any anomalies immediately.",
  off_season_maint:
    "Operational Focus: Off-Season Maintenance. Focus on vendor contract renewals, SLA compliance reviews, and employee training records.",
};

interface AIPreferencesConfig {
  season_mode?: string;
  custom_rules?: string;
  model?: string;
  temperature?: number;
}

function parseSlashCommand(raw: string): { intent: SlashIntent | null; text: string } {
  const match = raw.trim().match(/^(\/[a-zA-Z]+)\s*([\s\S]*)$/);
  if (!match) return { intent: null, text: raw.trim() };
  const intent = SLASH_COMMAND_INTENTS[match[1].toLowerCase()] ?? null;
  return { intent, text: match[2].trim() };
}

function lastAttachmentFromHistory(
  history: HistoryTurn[] | undefined,
): { name: string; type: string } | null {
  if (!history) return null;
  for (let i = history.length - 1; i >= 0; i--) {
    const att = history[i].fileAttachment;
    if (att) return att;
  }
  return null;
}

function formatHistoryForPrompt(history: HistoryTurn[] | undefined): string {
  if (!history || history.length === 0) return "";
  const lines = history.map((turn) => {
    const who = turn.sender === "user" ? "User" : "Rithu";
    const fileNote = turn.fileAttachment ? ` [attached: ${turn.fileAttachment.name}]` : "";
    return `${who}: ${turn.text}${fileNote}`;
  });
  return `\nRecent conversation (for context — most recent last):\n${lines.join("\n")}\n`;
}

function parseModelJsonReply(rawText: string): {
  replyText?: string;
  text?: string;
  emailDraft?: ChatMessage["emailDraft"] | null;
  relatedDocs?: ChatMessage["relatedDocs"] | null;
  suggestedPrompts?: string[];
} | null {
  let cleaned = rawText.trim();
  if (cleaned.startsWith("```json")) {
    cleaned = cleaned.slice(7);
  } else if (cleaned.startsWith("```")) {
    cleaned = cleaned.slice(3);
  }
  if (cleaned.endsWith("```")) {
    cleaned = cleaned.slice(0, -3);
  }
  try {
    const parsed = JSON.parse(cleaned.trim());
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
      return parsed;
    }
  } catch {
    // Plain-text / markdown reply from provider.
  }
  return null;
}

export async function POST(request: Request) {
  if (!(await isAuthenticated())) {
    return NextResponse.json(
      {
        id: `msg_${Date.now()}`,
        sender: "rithu",
        text: "Please sign in to chat with Rithu.",
        error: "Authentication required.",
        timestamp: new Date().toISOString(),
      },
      { status: 401 },
    );
  }

  let body: Record<string, unknown>;
  try {
    body = (await request.json()) as Record<string, unknown>;
  } catch {
    return NextResponse.json(
      {
        id: `msg_${Date.now()}`,
        sender: "rithu",
        text: "Invalid JSON payload.",
        error: "Invalid JSON payload.",
        timestamp: new Date().toISOString(),
      },
      { status: 400 },
    );
  }

  const prompt: string = typeof body.prompt === "string" ? body.prompt.trim() : "";
  const fileAttachment = body.fileAttachment as
    | { name: string; type: string; size: number; dataUrl?: string }
    | undefined;
  const history: HistoryTurn[] | undefined = Array.isArray(body.history)
    ? (body.history.slice(-8) as HistoryTurn[])
    : undefined;

  const { intent: slashIntent, text: promptAfterCommand } = parseSlashCommand(prompt);
  const effectivePrompt = promptAfterCommand || prompt;
  if (!effectivePrompt && !fileAttachment) {
    return NextResponse.json(
      {
        id: `msg_${Date.now()}`,
        sender: "rithu",
        text: "Please enter a question or attach a file.",
        error: "Prompt or fileAttachment is required.",
        timestamp: new Date().toISOString(),
      },
      { status: 400 },
    );
  }

  const lowerPrompt = effectivePrompt.toLowerCase();
  const contextFile = fileAttachment ?? lastAttachmentFromHistory(history) ?? undefined;

  const [tenantData, documents, purchaseStats, purchaseInsights, invoiceStats, vendors, employees] =
    await Promise.all([
      djangoFetch<{ name?: string; config?: Record<string, unknown> }>(
        "/api/v1/tenancy/current/",
      ).catch(() => null),
      getDocuments().catch(() => []),
      getPurchaseBillStats().catch(() => null),
      getPurchaseInsights().catch(() => null),
      getInvoiceStats().catch(() => null),
      getVendors().catch(() => []),
      getEmployees().catch(() => []),
    ]);

  const aiPrefs = (tenantData?.config?.ai_preferences ?? {}) as AIPreferencesConfig;
  const seasonDirective = (aiPrefs.season_mode && SEASON_DIRECTIVES[aiPrefs.season_mode]) || "";
  const customRules = typeof aiPrefs.custom_rules === "string" ? aiPrefs.custom_rules.trim() : "";
  const preferredModel = typeof aiPrefs.model === "string" ? aiPrefs.model.trim() : "";
  const preferredTemp =
    typeof aiPrefs.temperature === "number" &&
    Number.isFinite(aiPrefs.temperature) &&
    aiPrefs.temperature >= 0 &&
    aiPrefs.temperature <= 2
      ? aiPrefs.temperature
      : undefined;

  const financials: LiveFinancials = {
    revenueMonth: invoiceStats ? invoiceStats.revenue_month : null,
    expensesMonth:
      purchaseStats === null || purchaseInsights === null
        ? null
        : monthlyAmountFor(purchaseInsights.monthly_spend, currentPeriod()),
  };
  const financialRows = financialSummary(
    financials,
    invoiceStats ? invoiceStats.outstanding : null,
  );

  const documentsIndex = documents.map((doc) => ({
    title: doc.title,
    path: `/dms/${doc.id}`,
    category: doc.category_label,
    date: doc.created_at?.slice(0, 10) ?? "",
    snippet: doc.ai_summary || doc.description || "",
  }));

  const promptKeywords = lowerPrompt.split(/\W+/).filter((w) => w.length > 2);
  const retrievedRAGDocs = documentsIndex.filter((doc) => {
    const fullText = `${doc.title} ${doc.category} ${doc.snippet}`.toLowerCase();
    return promptKeywords.some((k) => fullText.includes(k));
  });
  const activeRAGDocs = retrievedRAGDocs.length > 0 ? retrievedRAGDocs : documentsIndex.slice(0, 8);

  const activeVendors = vendors.filter((v) => v.is_active);
  const activeEmployees = employees.filter((e) => e.status === "Active");
  const companyName = tenantData?.name || "WWE OS";

  const images: Array<{ data: string; mime_type: string }> = [];
  if (
    fileAttachment?.dataUrl &&
    fileAttachment.dataUrl.startsWith("data:image/") &&
    fileAttachment.dataUrl.includes(";base64,")
  ) {
    const mimeType = fileAttachment.dataUrl.split(";")[0].replace("data:", "");
    const base64Data = fileAttachment.dataUrl.split(";base64,")[1];
    if (base64Data) {
      images.push({ data: base64Data, mime_type: mimeType });
    }
  }

  const systemPromptParts = [
    customRules || `You are Rithu, an intelligent, helpful AI assistant for ${companyName}.`,
    seasonDirective,
    "Answer concisely based on the retrieved document context and live figures below. Never invent numbers, emails, or documents that are not listed.",
  ].filter(Boolean);

  const userPrompt = `${formatHistoryForPrompt(history)}
Company & Entities Context:
- Organization: ${companyName}
- Active Team Members (${activeEmployees.length}): ${
    activeEmployees
      .slice(0, 15)
      .map((e) => `${e.employee_name} (${e.designation})`)
      .join(", ") || "none on file yet"
  }
- Active Vendors & Suppliers: ${activeVendors.map((v) => v.name).join(", ") || "none on file yet"}
${
  contextFile
    ? `File in context: "${contextFile.name}" (Type: ${contextFile.type}).${
        fileAttachment
          ? " Uploaded on this turn — inspect it, explain what it is, and suggest next actions."
          : " Uploaded earlier in this conversation."
      }`
    : ""
}

Retrieved Indexed Documents (from Document Management):
${JSON.stringify(activeRAGDocs, null, 2)}

Live Company Figures (from Purchases & Finance):
${financialRows.map((row) => `- ${row.label}: ${formatValue(row.value, row.format)}`).join("\n")}
- Purchases: ${purchaseStats?.processed ?? "—"} bills processed, ${purchaseStats?.needs_attention ?? "—"} needing review, ${purchaseStats?.unpaid ?? "—"} unpaid

User Question/Prompt: "${effectivePrompt || "What is this file and explain what's inside?"}"
${slashIntent ? `(User invoked /${slashIntent} — bias your answer toward that intent.)` : ""}

Return your response strictly as a JSON object matching this schema:
{
  "replyText": "Your markdown response text",
  "emailDraft": null or {"to": "string (empty string if unknown)", "subject": "string", "body": "string"},
  "relatedDocs": null or [{"title": "string", "path": "string", "category": "string", "date": "string"}],
  "suggestedPrompts": ["3 short follow-up prompt suggestions"]
}`;

  try {
    const generated = await djangoFetch<{
      text: string;
      model: string;
      provider: string;
    }>("/api/v1/ai/generate/", {
      method: "POST",
      body: JSON.stringify({
        system: systemPromptParts.join("\n\n").slice(0, 8000),
        user: userPrompt.slice(0, 32000),
        model: preferredModel || undefined,
        use_case: "rithu_chat",
        max_tokens: 1024,
        temperature: preferredTemp,
        images,
      }),
    });

    const parsed = parseModelJsonReply(generated.text);
    if (parsed) {
      return NextResponse.json({
        id: `msg_${Date.now()}`,
        sender: "rithu",
        text: parsed.replyText || parsed.text || generated.text,
        timestamp: new Date().toISOString(),
        emailDraft:
          parsed.emailDraft && parsed.emailDraft.to !== undefined ? parsed.emailDraft : undefined,
        relatedDocs: parsed.relatedDocs || undefined,
        suggestedPrompts: parsed.suggestedPrompts || [
          "Show indexed documents",
          "Draft an email regarding this",
          "Summarize business performance",
        ],
      });
    }

    return NextResponse.json({
      id: `msg_${Date.now()}`,
      sender: "rithu",
      text: generated.text,
      timestamp: new Date().toISOString(),
      relatedDocs: activeRAGDocs.length > 0 ? activeRAGDocs.slice(0, 4) : undefined,
      suggestedPrompts: [
        "Show indexed documents",
        "Write an email to vendor",
        "How is the business doing?",
      ],
    });
  } catch (error) {
    const status = error instanceof ApiRequestError ? error.status : 502;
    const errMessage = error instanceof Error ? error.message : "AI gateway request failed.";
    return NextResponse.json(
      {
        id: `msg_${Date.now()}`,
        sender: "rithu",
        text: errMessage,
        error: errMessage,
        timestamp: new Date().toISOString(),
      },
      { status },
    );
  }
}
