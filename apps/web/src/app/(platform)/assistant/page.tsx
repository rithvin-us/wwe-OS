import type { Metadata } from "next";
import { PageHeader } from "@bop/ui/components/page-header";

import { WorkspaceHeaderTabs } from "@/components/workspace-header-tabs";
import { AssistantPanel } from "./assistant-panel";

export const metadata: Metadata = { title: "Assistant" };

export default function AssistantPage() {
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader
        title="Assistant"
        description="Answers come only from your own records, with links to each one used"
      />
      <WorkspaceHeaderTabs />
      <AssistantPanel />
    </div>
  );
}
