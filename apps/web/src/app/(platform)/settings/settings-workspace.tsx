"use client";

import { useState } from "react";
import type { LucideIcon } from "@bop/icons";
import { Building2, FlaskConical, Lock, Mail, User } from "@bop/icons";
import { TileTab, TileTabs } from "@bop/ui/components/tile-tabs";

import { CompanyForm } from "@/app/(platform)/settings/company-form";
import { EmailIngestionCard } from "@/app/(platform)/settings/email-ingestion-card";
import { FaceEnrollmentCard } from "@/app/(platform)/settings/face-enrollment-card";
import { ImpactBaselineCard } from "@/app/(platform)/settings/impact-baseline-card";
import { PasswordForm } from "@/app/(platform)/settings/password-form";
import { ProfileForm } from "@/app/(platform)/settings/profile-form";
import { PushNotificationsCard } from "@/app/(platform)/settings/push-notifications-card";
import { SampleDataCard } from "@/app/(platform)/settings/sample-data-card";
import { SettingsSection } from "@/app/(platform)/settings/settings-section";
import type { SettingsTab } from "@/app/(platform)/settings/settings-tabs";
import type { ImpactBaseline } from "@/lib/impact";
import type { CompanyBasics, CompanyProfile, MyProfile } from "@/lib/settings";

const TABS: { id: SettingsTab; label: string; description: string; icon: LucideIcon }[] = [
  { id: "profile", label: "You", description: "Contact, clock, alerts", icon: User },
  { id: "company", label: "Company", description: "Name, GSTIN, address", icon: Building2 },
  { id: "sign-in", label: "Sign-in", description: "Password and face", icon: Lock },
  { id: "email", label: "Email intake", description: "Bills sent by email", icon: Mail },
  { id: "sample", label: "Sample data", description: "Preview a busy company", icon: FlaskConical },
];

interface SettingsWorkspaceProps {
  initialTab: SettingsTab;
  profile: MyProfile;
  company: { basics: CompanyBasics; profile: CompanyProfile } | null;
  impactBaseline: ImpactBaseline | null;
  sampleData: boolean;
}

export function SettingsWorkspace({
  initialTab,
  profile,
  company,
  impactBaseline,
  sampleData,
}: SettingsWorkspaceProps) {
  const [tab, setTab] = useState<SettingsTab>(initialTab);

  function open(next: SettingsTab) {
    setTab(next);
    // Keep the tab in the address, so reload and back return to it.
    window.history.replaceState(null, "", next === "profile" ? "/settings" : `?tab=${next}`);
  }

  return (
    <div className="space-y-6">
      <TileTabs role="tablist" aria-label="Settings sections">
        {TABS.map((item) => (
          <TileTab
            key={item.id}
            role="tab"
            aria-selected={tab === item.id}
            active={tab === item.id}
            icon={item.icon}
            label={item.label}
            description={item.description}
            onClick={() => open(item.id)}
          />
        ))}
      </TileTabs>

      <div
        key={tab}
        role="tabpanel"
        className="space-y-4 animate-in fade-in duration-(--duration-base) ease-out-quart"
      >
        {tab === "profile" ? (
          <>
            <ProfileForm profile={profile} />
            <PushNotificationsCard />
          </>
        ) : null}

        {tab === "company" ? (
          company ? (
            <>
              <CompanyForm basics={company.basics} profile={company.profile} />
              <ImpactBaselineCard baseline={impactBaseline} />
            </>
          ) : (
            <SettingsSection title="Company details">
              <p className="py-3 text-sm text-muted-foreground">
                Company details could not be loaded. Reload the page; if this stays, check the
                connection in the sidebar footer.
              </p>
            </SettingsSection>
          )
        ) : null}

        {tab === "sign-in" ? (
          <>
            <PasswordForm />
            <FaceEnrollmentCard />
          </>
        ) : null}

        {tab === "email" ? <EmailIngestionCard initialConfig={company?.basics?.config} /> : null}

        {tab === "sample" ? <SampleDataCard on={sampleData} /> : null}
      </div>
    </div>
  );
}
