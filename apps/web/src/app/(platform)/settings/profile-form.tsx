"use client";

import { DetailItem, DetailList } from "@bop/ui/components/detail-list";

import { updateProfileAction } from "@/app/(platform)/settings/actions";
import {
  EditableSection,
  Field,
  Suggestions,
  TIME_ZONES,
} from "@/app/(platform)/settings/settings-section";
import type { MyProfile } from "@/lib/settings";

const LANGUAGES: Record<string, string> = {
  "en-in": "English (India)",
  "en-us": "English (US)",
  "en-gb": "English (UK)",
};

export function ProfileForm({ profile }: { profile: MyProfile }) {
  return (
    <EditableSection
      title="Your details"
      description="How you are reached, and the clock and language you read the platform in."
      view={
        <DetailList>
          <DetailItem label="Name">{profile.username}</DetailItem>
          <DetailItem label="Email">{profile.email}</DetailItem>
          <DetailItem label="Phone">{profile.phone}</DetailItem>
          <DetailItem label="Time zone" mono>
            {profile.timezone}
          </DetailItem>
          <DetailItem label="Language">
            {LANGUAGES[profile.language] ?? profile.language}
          </DetailItem>
        </DetailList>
      }
      fields={
        <>
          <Field
            id="p-phone"
            name="phone"
            type="tel"
            label="Phone"
            autoComplete="tel"
            defaultValue={profile.phone}
            placeholder="+91 98400 00000"
          />
          <Field
            id="p-timezone"
            name="timezone"
            label="Time zone"
            list="p-timezones"
            defaultValue={profile.timezone || "Asia/Kolkata"}
            className="font-mono"
          />
          <Suggestions id="p-timezones" options={TIME_ZONES} />
          <Field
            id="p-language"
            name="language"
            label="Language"
            list="p-languages"
            defaultValue={profile.language || "en-in"}
            hint="English (India) is en-in."
          />
          <Suggestions id="p-languages" options={Object.keys(LANGUAGES)} />
          <p className="text-xs text-muted-foreground sm:col-span-2">
            Your name and sign-in email are fixed: they are what you sign in with.
          </p>
        </>
      }
      onSave={(form) =>
        updateProfileAction({
          phone: String(form.get("phone") ?? "").trim(),
          timezone: String(form.get("timezone") ?? "").trim() || "Asia/Kolkata",
          language: String(form.get("language") ?? "").trim() || "en-in",
        })
      }
    />
  );
}
