import type { Metadata } from "next";
import Link from "next/link";
import { PageHeader } from "@bop/ui/components/page-header";

import { settingsTab } from "@/app/(platform)/settings/settings-tabs";
import { SettingsWorkspace } from "@/app/(platform)/settings/settings-workspace";
import { isSampleSession } from "@/lib/auth/sample-session";
import { getImpactBaseline } from "@/lib/impact";
import { getCompany, getMyProfile } from "@/lib/settings";

export const metadata: Metadata = {
  title: "Settings",
};

export default async function SettingsPage({
  searchParams,
}: {
  searchParams: Promise<{ tab?: string }>;
}) {
  const [{ tab }, profile, company, impactBaseline, sampleData] = await Promise.all([
    searchParams,
    getMyProfile(),
    getCompany(),
    getImpactBaseline(),
    isSampleSession(),
  ]);
  return (
    <div className="max-w-5xl space-y-6">
      <PageHeader
        title="Settings"
        description="Your details, the company's, how you sign in, and the sample company."
      />

      <SettingsWorkspace
        initialTab={settingsTab(tab)}
        profile={profile}
        company={company}
        impactBaseline={impactBaseline}
        sampleData={sampleData}
      />

      <p className="border-t border-border pt-4 text-xs text-muted-foreground">
        How face sign-in and personal data are handled:{" "}
        <Link href="/privacy" className="font-medium text-foreground hover:underline">
          privacy policy
        </Link>
        .
      </p>
    </div>
  );
}
