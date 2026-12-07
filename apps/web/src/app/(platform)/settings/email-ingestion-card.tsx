"use client";

import { useState } from "react";
import { Mail, CheckCircle2, Copy, Send, Plus, Trash2, ShieldAlert, Sparkles } from "@bop/icons";
import { Button } from "@bop/ui/components/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@bop/ui/components/card";
import { Input } from "@bop/ui/components/input";
import { Label } from "@bop/ui/components/label";
import { toast } from "sonner";
import { saveEmailIngestionAction, testEmailIngestAction } from "./actions";

export interface EmailIngestionSettings {
  enabled: boolean;
  allowedSenders: string[];
  autoClassifyBills: boolean;
}

function parseInitialSettings(initialConfig?: Record<string, unknown>): EmailIngestionSettings {
  const raw = initialConfig?.email_ingestion;
  if (raw && typeof raw === "object" && !Array.isArray(raw)) {
    const obj = raw as Record<string, unknown>;
    const allowed = Array.isArray(obj.allowed_senders)
      ? obj.allowed_senders.filter((v): v is string => typeof v === "string")
      : [];
    return {
      enabled: typeof obj.enabled === "boolean" ? obj.enabled : false,
      allowedSenders: allowed,
      autoClassifyBills:
        typeof obj.auto_classify_bills === "boolean" ? obj.auto_classify_bills : true,
    };
  }
  return {
    enabled: false,
    allowedSenders: [],
    autoClassifyBills: true,
  };
}

export function EmailIngestionCard({ initialConfig }: { initialConfig?: Record<string, unknown> }) {
  const [copied, setCopied] = useState(false);
  const [newSender, setNewSender] = useState("");
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);

  const [settings, setSettings] = useState<EmailIngestionSettings>(() =>
    parseInitialSettings(initialConfig),
  );

  const saveSettings = async (updated: EmailIngestionSettings) => {
    const prev = settings;
    setSettings(updated);
    setSaving(true);
    const res = await saveEmailIngestionAction(updated);
    setSaving(false);
    if (res.ok) {
      toast.success(res.message);
    } else {
      setSettings(prev);
      toast.error(res.message);
    }
  };

  const handleAddSender = () => {
    const trimmed = newSender.trim().toLowerCase();
    if (!trimmed) {
      return;
    }
    if (settings.allowedSenders.includes(trimmed)) {
      toast.error("Email ID or domain already in the list.");
      return;
    }
    const updated = {
      ...settings,
      allowedSenders: [...settings.allowedSenders, trimmed],
    };
    setNewSender("");
    void saveSettings(updated);
  };

  const handleRemoveSender = (senderToRemove: string) => {
    const updated = {
      ...settings,
      allowedSenders: settings.allowedSenders.filter((s) => s !== senderToRemove),
    };
    void saveSettings(updated);
  };

  const webhookUrl =
    typeof window !== "undefined"
      ? `${window.location.origin}/api/ingest/email`
      : "/api/ingest/email";

  const handleCopyWebhook = () => {
    void navigator.clipboard.writeText(webhookUrl);
    setCopied(true);
    toast.success("Webhook URL copied to clipboard.");
    setTimeout(() => setCopied(false), 2000);
  };

  const handleTestIngest = async () => {
    setTesting(true);
    const testSender = settings.allowedSenders[0] || "connection-test@wwe-os.local";
    const res = await testEmailIngestAction(testSender);
    setTesting(false);
    if (res.ok) {
      toast.success(res.message);
    } else {
      toast.error(res.message);
    }
  };

  return (
    <Card className="border border-primary/20 shadow-sm">
      <CardHeader>
        <CardTitle className="text-base flex items-center gap-2">
          <Mail className="size-5 text-primary" />
          Email Ingestion & VIP Sender Rules
        </CardTitle>
        <CardDescription>
          Configure important email addresses. When an email with document attachments arrives from
          these senders, the attachments are automatically downloaded and saved to{" "}
          <strong>Document Management (DMS)</strong> with AI summaries.
        </CardDescription>
      </CardHeader>

      <CardContent className="space-y-6">
        {/* Toggle Enable */}
        <div className="flex items-center justify-between rounded-xl border border-border/80 bg-muted/30 p-4">
          <div className="space-y-0.5">
            <p className="text-xs font-semibold text-foreground">
              Auto-Ingest Attachments to Documents
            </p>
            <p className="text-[11px] text-muted-foreground">
              Automatically extract and save PDFs/images from allowed senders directly into DMS.
            </p>
          </div>
          <button
            type="button"
            disabled={saving}
            onClick={() => saveSettings({ ...settings, enabled: !settings.enabled })}
            className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-(--duration-base) ease-in-out focus:outline-none disabled:opacity-50 ${
              settings.enabled ? "bg-primary" : "bg-muted-foreground/30"
            }`}
          >
            <span
              className={`pointer-events-none inline-block size-5 transform rounded-full bg-white shadow-lg ring-0 transition duration-(--duration-base) ease-in-out ${
                settings.enabled ? "translate-x-5" : "translate-x-0"
              }`}
            />
          </button>
        </div>

        {/* Important Sender Emails Input */}
        <div className="space-y-3">
          <Label className="text-xs font-semibold">Important Sender Email IDs / Domains</Label>
          <p className="text-[11px] text-muted-foreground">
            Emails received from these exact email addresses or wildcard domains (e.g.{" "}
            <code>@company.com</code>) will have their documents auto-saved.
          </p>

          <div className="flex gap-2">
            <Input
              placeholder="e.g. billing@vendor.com or @clients.com"
              value={newSender}
              onChange={(e) => setNewSender(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleAddSender()}
              className="h-9 text-xs"
            />
            <Button
              size="sm"
              onClick={handleAddSender}
              disabled={saving}
              className="gap-1 text-xs shrink-0"
            >
              <Plus className="size-3.5" /> Add Email ID
            </Button>
          </div>

          <div className="flex flex-wrap gap-2 pt-1">
            {settings.allowedSenders.map((sender) => (
              <span
                key={sender}
                className="inline-flex items-center gap-1.5 rounded-full border border-primary/30 bg-primary/10 px-3 py-1 text-xs font-mono font-medium text-primary"
              >
                <span>{sender}</span>
                <button
                  type="button"
                  onClick={() => handleRemoveSender(sender)}
                  className="hover:text-destructive transition-colors cursor-pointer"
                  title="Remove sender"
                >
                  <Trash2 className="size-3" />
                </button>
              </span>
            ))}
          </div>
        </div>

        {/* Live Webhook Integration URL */}
        <div className="space-y-2 pt-4 border-t border-border">
          <Label className="text-xs font-semibold flex items-center gap-1.5">
            <Sparkles className="size-3.5 text-primary" />
            Inbound Email Webhook URL
          </Label>
          <p className="text-[11px] text-muted-foreground">
            Configure this endpoint in your Mailgun, SendGrid, Postmark, AWS SES, or custom email
            forwarder:
          </p>

          <div className="flex items-center gap-2">
            <Input
              readOnly
              value={webhookUrl}
              className="h-9 font-mono text-xs bg-muted/50 text-foreground"
            />
            <Button
              size="sm"
              variant="outline"
              onClick={handleCopyWebhook}
              className="gap-1 text-xs shrink-0"
            >
              {copied ? (
                <CheckCircle2 className="size-3.5 text-primary" />
              ) : (
                <Copy className="size-3.5" />
              )}
              {copied ? "Copied" : "Copy URL"}
            </Button>
          </div>
        </div>

        {/* Action: Test Webhook Button */}
        <div className="flex items-center justify-between pt-4 border-t border-border">
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            <ShieldAlert className="size-4 text-primary" />
            <span>Webhook Status: Active & Secured</span>
          </div>

          <Button
            size="sm"
            onClick={handleTestIngest}
            disabled={testing || saving || !settings.enabled}
            className="gap-1.5 bg-primary hover:bg-primary/90 text-primary-foreground text-xs"
          >
            <Send className="size-3.5" />
            {testing ? "Testing ingestion…" : "Test ingest sample attachment"}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
