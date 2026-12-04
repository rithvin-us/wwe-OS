import type { Metadata } from "next";
import Link from "next/link";
import { COMPANY } from "@/config/company";
import { PageHeader } from "@bop/ui/components/page-header";

import { SettingsWorkspace } from "@/app/(platform)/settings/settings-workspace";
import { getImpactBaseline } from "@/lib/impact";
import { getCompany, getMyProfile } from "@/lib/settings";

export const metadata: Metadata = {
  title: "Settings",
};

export default async function SettingsPage() {
  const [profile, company, impactBaseline] = await Promise.all([
    getMyProfile(),
    getCompany(),
    getImpactBaseline(),
  ]);

  return (
    <div className="space-y-8 max-w-6xl">
      <PageHeader
        title="Settings"
        description="Your profile, face sign-in, email intake, company details and password."
      />

      {/* Tabbed Executive Settings Workspace */}
      <SettingsWorkspace profile={profile} company={company} impactBaseline={impactBaseline} />

      {/* Footer Legal Link */}
      <div className="flex items-center justify-between text-xs text-muted-foreground pt-4 border-t border-border/40">
        <span>{COMPANY.name}</span>
        <Link href="/privacy" className="hover:text-foreground hover:underline font-medium">
          Platform Privacy Policy & Biometric Compliance →
        </Link>
      </div>
    </div>
  );
}
