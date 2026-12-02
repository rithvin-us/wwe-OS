"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Badge } from "@bop/ui/components/badge";
import { Button } from "@bop/ui/components/button";
import { Input } from "@bop/ui/components/input";
import { Label } from "@bop/ui/components/label";
import { toast } from "sonner";
import type { TenantConfig } from "@/lib/maintenance";
import { updateTenantConfigAction } from "./actions";

const INTEGRATION_LABELS: { key: string; label: string; envHint: string }[] = [
  { key: "gemini", label: "Google Gemini AI", envHint: "GEMINI_API_KEY" },
  { key: "anthropic", label: "Anthropic Claude", envHint: "ANTHROPIC_API_KEY" },
  { key: "telegram", label: "Telegram Bot", envHint: "TELEGRAM_BOT_TOKEN" },
  { key: "smtp", label: "Outbound SMTP", envHint: "SMTP_PASSWORD / SMTP_HOST" },
  { key: "email_ingest", label: "Email Ingest Webhook", envHint: "EMAIL_INGEST_WEBHOOK_SECRET" },
  { key: "face_ai", label: "Face AI Service", envHint: "FACE_AI_URL" },
];

export function ConfigForm({
  config,
  integrations,
  telegramBillsCount,
  notificationsSentCount,
}: {
  config: TenantConfig;
  integrations?: Record<string, boolean>;
  telegramBillsCount?: number | null;
  notificationsSentCount?: number | null;
}) {
  const [loading, setLoading] = useState(false);
  const router = useRouter();

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setLoading(true);
    const fd = new FormData(e.currentTarget);
    try {
      const nextConfig: Record<string, unknown> = {
        ...config,
        ocr_model: (fd.get("ocr_model") as string) || "gemini-flash-latest",
        telegram_chat_id: fd.get("telegram_chat_id") as string,
        smtp_host: fd.get("smtp_host") as string,
        smtp_port: fd.get("smtp_port") as string,
        smtp_user: fd.get("smtp_user") as string,
        smtp_from: fd.get("smtp_from") as string,
      };
      const res = await updateTenantConfigAction({ config: nextConfig });
      if (res.success) {
        router.refresh();
        toast.success("Integration preferences saved.");
      } else {
        toast.error(`Failed to save configuration: ${res.error}`);
      }
    } catch (err: unknown) {
      toast.error(
        `Failed to save configuration: ${err instanceof Error ? err.message : "Unknown error"}`,
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      {/* Server-side Environment Secret Status (Read-Only) */}
      <div className="space-y-2 rounded-lg border border-border/80 bg-muted/20 p-4">
        <div>
          <Label>Server Credentials (Environment-Managed)</Label>
          <p className="text-xs text-muted-foreground">
            API keys, bot tokens, and SMTP passwords are configured via server environment variables
            and are never stored in tenant settings.
          </p>
        </div>
        <div className="grid gap-2 pt-1 sm:grid-cols-2 lg:grid-cols-3">
          {INTEGRATION_LABELS.map((item) => {
            const configured = integrations ? Boolean(integrations[item.key]) : undefined;
            return (
              <div
                key={item.key}
                className="flex items-center justify-between gap-2 rounded-md border border-border/60 bg-background px-3 py-2 text-xs"
              >
                <div className="min-w-0">
                  <p className="font-medium truncate">{item.label}</p>
                  <p className="font-mono text-[10px] text-muted-foreground truncate">
                    {item.envHint}
                  </p>
                </div>
                <Badge
                  variant="outline"
                  className={
                    configured === undefined
                      ? "shrink-0 text-muted-foreground"
                      : configured
                        ? "shrink-0 border-emerald-500/30 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
                        : "shrink-0 border-amber-500/30 bg-amber-500/10 text-amber-600 dark:text-amber-400"
                  }
                >
                  {configured === undefined
                    ? "Unknown"
                    : configured
                      ? "Configured"
                      : "Not configured"}
                </Badge>
              </div>
            );
          })}
        </div>
      </div>

      {/* OCR Model Selection */}
      <div className="space-y-1.5">
        <Label htmlFor="ocr_model">Vision OCR Engine Model</Label>
        <select
          id="ocr_model"
          name="ocr_model"
          defaultValue={(config?.ocr_model as string) || "gemini-flash-latest"}
          className="flex h-9 w-full rounded-md border border-input bg-transparent px-3 py-1 text-sm shadow-sm transition-colors file:border-0 file:bg-transparent file:text-sm file:font-medium placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50"
        >
          <option value="gemini-flash-latest">Gemini Flash Latest (Recommended)</option>
          <option value="gemini-2.0-flash">Gemini 2.0 Flash (pinned — may be retired)</option>
          <option value="gemini-1.5-pro">Gemini 1.5 Pro (pinned — may be retired)</option>
          <option value="gemini-1.5-flash">Gemini 1.5 Flash (pinned — may be retired)</option>
        </select>
        <p className="text-xs text-muted-foreground">
          Selects the default multimodal vision model used for receipts and scanned bills. Google
          retires dated snapshots (2.0-flash, 1.5-*) without notice — &quot;-latest&quot; tracks
          whatever is currently live and won&apos;t 404 out from under you.
        </p>
      </div>

      {/* Telegram Bot */}
      <div className="space-y-3 border-t border-border pt-4">
        <div>
          <Label>Telegram Alert Target</Label>
          <p className="text-xs text-muted-foreground">
            Powers bill intake and outbound alerts.
            {telegramBillsCount ? ` ${telegramBillsCount} bill(s) received so far.` : ""}
          </p>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="telegram_chat_id">Alert Chat ID</Label>
          <Input
            id="telegram_chat_id"
            name="telegram_chat_id"
            placeholder="-1001234567890"
            defaultValue={(config?.telegram_chat_id as string) ?? ""}
          />
          <p className="text-xs text-muted-foreground">
            Where alerts are delivered. Message the bot, then check its /getUpdates response for
            this chat&apos;s id.
          </p>
        </div>
      </div>

      {/* Email (SMTP) */}
      <div className="space-y-3 border-t border-border pt-4">
        <div>
          <Label>Email (SMTP) Routing</Label>
          <p className="text-xs text-muted-foreground">
            Sends platform notifications and reports by email.
            {notificationsSentCount
              ? ` ${notificationsSentCount} notification(s) sent so far.`
              : ""}
          </p>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="smtp_host">SMTP Host</Label>
            <Input
              id="smtp_host"
              name="smtp_host"
              placeholder="smtp.gmail.com"
              defaultValue={(config?.smtp_host as string) ?? ""}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="smtp_port">SMTP Port</Label>
            <Input
              id="smtp_port"
              name="smtp_port"
              type="number"
              placeholder="587"
              defaultValue={(config?.smtp_port as string) ?? ""}
            />
          </div>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="smtp_user">SMTP Username</Label>
          <Input
            id="smtp_user"
            name="smtp_user"
            placeholder="you@company.com"
            defaultValue={(config?.smtp_user as string) ?? ""}
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="smtp_from">From Address</Label>
          <Input
            id="smtp_from"
            name="smtp_from"
            placeholder="notifications@yourcompany.com"
            defaultValue={(config?.smtp_from as string) ?? ""}
          />
        </div>
      </div>

      <div className="flex justify-end pt-2">
        <Button type="submit" disabled={loading}>
          {loading ? "Saving Configuration..." : "Save Configuration"}
        </Button>
      </div>
    </form>
  );
}
