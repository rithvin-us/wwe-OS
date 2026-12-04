import { PageHeader } from "@bop/ui/components/page-header";
import type { Metadata } from "next";

import { HelpdeskWorkspace } from "@/components/chatbot/helpdesk-workspace";
import { djangoFetch } from "@/lib/api/server";

export const metadata: Metadata = {
  title: "Assistant settings",
};

export default async function ChatbotPage() {
  const [tenant, health] = await Promise.all([
    djangoFetch<{ config?: Record<string, unknown> }>("/api/v1/tenancy/current/").catch(() => null),
    djangoFetch<{ providers: Record<string, boolean> }>("/api/v1/ai/health/").catch(() => null),
  ]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Assistant settings"
        description="How Rithu answers you in chat: what it looks at first, the rules it follows and which model replies"
      />
      <HelpdeskWorkspace initialConfig={tenant?.config} providers={health?.providers ?? null} />
    </div>
  );
}
