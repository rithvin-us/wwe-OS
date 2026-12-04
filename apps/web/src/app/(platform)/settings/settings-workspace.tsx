"use client";

import { TileTab, TileTabs } from "@bop/ui/components/tile-tabs";

import { useState } from "react";
import { User, ScanFace, Building2, Lock, Mail } from "@bop/icons";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@bop/ui/components/card";
import { motion, AnimatePresence } from "motion/react";

import { CompanyForm } from "@/app/(platform)/settings/company-form";
import { PasswordForm } from "@/app/(platform)/settings/password-form";
import { ProfileForm } from "@/app/(platform)/settings/profile-form";
import { FaceEnrollmentCard } from "@/app/(platform)/settings/face-enrollment-card";
import { EmailIngestionCard } from "@/app/(platform)/settings/email-ingestion-card";
import { ImpactBaselineCard } from "@/app/(platform)/settings/impact-baseline-card";
import { PushNotificationsCard } from "@/app/(platform)/settings/push-notifications-card";
import type { ImpactBaseline } from "@/lib/impact";
import type { CompanyBasics, CompanyProfile, MyProfile } from "@/lib/settings";

interface SettingsWorkspaceProps {
  profile: MyProfile;
  company: { basics: CompanyBasics; profile: CompanyProfile } | null;
  impactBaseline: ImpactBaseline | null;
}

export function SettingsWorkspace({ profile, company, impactBaseline }: SettingsWorkspaceProps) {
  const [activeTab, setActiveTab] = useState<
    "profile" | "face_id" | "email_ingest" | "company" | "security"
  >("profile");

  const tabs = [
    {
      id: "profile",
      label: "Profile",
      description: "Name, phone, time zone",
      icon: User,
    },
    {
      id: "face_id",
      label: "Face sign-in",
      description: "Sign in with your face",
      icon: ScanFace,
    },
    {
      id: "email_ingest",
      label: "Email intake",
      description: "File attachments from senders",
      icon: Mail,
    },
    {
      id: "company",
      label: "Company",
      description: "Name, GSTIN, address",
      icon: Building2,
    },
    {
      id: "security",
      label: "Password",
      description: "Change your password",
      icon: Lock,
    },
  ];

  return (
    <div className="space-y-6">
      <TileTabs>
        {tabs.map((tab) => (
          <TileTab
            key={tab.id}
            active={activeTab === tab.id}
            icon={tab.icon}
            label={tab.label}
            description={tab.description}
            onClick={() => setActiveTab(tab.id as typeof activeTab)}
          />
        ))}
      </TileTabs>

      {/* Active Tab Workspace Content */}
      <AnimatePresence mode="wait">
        {activeTab === "profile" && (
          <motion.div
            key="profile"
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: 0.15 }}
            className="space-y-4"
          >
            <Card>
              <CardHeader className="border-b border-border/40 pb-4">
                <CardTitle className="text-base font-semibold flex items-center gap-2">
                  <User className="h-4 w-4 text-primary" />
                  Profile
                </CardTitle>
                <CardDescription>
                  Manage how your business identity appears across the platform and configure your
                  localized preferences.
                </CardDescription>
              </CardHeader>
              <CardContent className="pt-6">
                <ProfileForm profile={profile} />
              </CardContent>
            </Card>
            <PushNotificationsCard />
          </motion.div>
        )}

        {activeTab === "face_id" && (
          <motion.div
            key="face_id"
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: 0.15 }}
          >
            <FaceEnrollmentCard />
          </motion.div>
        )}

        {activeTab === "email_ingest" && (
          <motion.div
            key="email_ingest"
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: 0.15 }}
          >
            <EmailIngestionCard initialConfig={company?.basics?.config} />
          </motion.div>
        )}

        {activeTab === "company" && (
          <motion.div
            key="company"
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: 0.15 }}
            className="space-y-4"
          >
            {company ? (
              <>
                <Card>
                  <CardHeader className="border-b border-border/40 pb-4">
                    <CardTitle className="text-base font-semibold flex items-center gap-2">
                      <Building2 className="h-4 w-4 text-primary" />
                      Company & Tenant Profile
                    </CardTitle>
                    <CardDescription>
                      Official organization details used across purchase orders, documents,
                      invoices, and reports.
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="pt-6">
                    <CompanyForm basics={company.basics} profile={company.profile} />
                  </CardContent>
                </Card>
                <ImpactBaselineCard baseline={impactBaseline} />
              </>
            ) : (
              <div className="p-8 rounded-2xl border border-dashed border-border text-center text-xs text-muted-foreground">
                You do not have administrative permission to modify company profile details.
              </div>
            )}
          </motion.div>
        )}

        {activeTab === "security" && (
          <motion.div
            key="security"
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: 0.15 }}
          >
            <Card>
              <CardHeader className="border-b border-border/40 pb-4">
                <CardTitle className="text-base font-semibold flex items-center gap-2">
                  <Lock className="h-4 w-4 text-primary" />
                  Security & Authentication Rules
                </CardTitle>
                <CardDescription>
                  Update your account password and review device authentication enforcement
                  settings.
                </CardDescription>
              </CardHeader>
              <CardContent className="pt-6">
                <PasswordForm />
              </CardContent>
            </Card>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
