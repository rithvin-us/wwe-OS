"use client";

import { DetailItem, DetailList } from "@bop/ui/components/detail-list";

import { saveCompanyAction } from "@/app/(platform)/settings/actions";
import {
  EditableSection,
  Field,
  Suggestions,
  TIME_ZONES,
} from "@/app/(platform)/settings/settings-section";
import type { CompanyBasics, CompanyProfile } from "@/lib/settings";

function countryName(code: string): string {
  if (!code) {
    return "";
  }
  try {
    return new Intl.DisplayNames(["en-IN"], { type: "region" }).of(code.toUpperCase()) ?? code;
  } catch {
    return code;
  }
}

function address(profile: CompanyProfile): string {
  return [
    profile.address_line1,
    profile.address_line2,
    [profile.city, profile.state].filter(Boolean).join(", "),
    profile.postal_code,
  ]
    .filter(Boolean)
    .join("\n");
}

export function CompanyForm({
  basics,
  profile,
}: {
  basics: CompanyBasics;
  profile: CompanyProfile;
}) {
  return (
    <EditableSection
      title="Company details"
      description="Printed on invoices, delivery challans, purchase orders and reports."
      view={
        <DetailList>
          <DetailItem label="Company name">{basics.name}</DetailItem>
          <DetailItem label="Legal name">{profile.legal_name}</DetailItem>
          <DetailItem label="GSTIN" mono>
            {profile.registration_number}
          </DetailItem>
          <DetailItem label="Billing email">{profile.contact_email}</DetailItem>
          <DetailItem label="Phone">{profile.phone}</DetailItem>
          <DetailItem label="Address">
            {address(profile) ? (
              <span className="whitespace-pre-line">{address(profile)}</span>
            ) : null}
          </DetailItem>
          <DetailItem label="Country">{countryName(profile.country)}</DetailItem>
          <DetailItem label="Currency" mono>
            {basics.currency}
          </DetailItem>
          <DetailItem label="Time zone" mono>
            {basics.timezone}
          </DetailItem>
        </DetailList>
      }
      fields={
        <>
          <Field id="c-name" name="name" label="Company name" required defaultValue={basics.name} />
          <Field
            id="c-legal"
            name="legal_name"
            label="Legal name"
            defaultValue={profile.legal_name}
          />
          <Field
            id="c-gstin"
            name="registration_number"
            label="GSTIN"
            defaultValue={profile.registration_number}
            maxLength={15}
            className="font-mono uppercase"
            hint="15 characters, for example 33ABCDE1234F1Z5."
          />
          <Field
            id="c-email"
            name="contact_email"
            type="email"
            label="Billing email"
            defaultValue={profile.contact_email}
          />
          <Field
            id="c-phone"
            name="phone"
            type="tel"
            label="Phone"
            defaultValue={profile.phone}
            placeholder="+91 44 0000 0000"
          />
          <Field
            id="c-address1"
            name="address_line1"
            label="Address"
            defaultValue={profile.address_line1}
            wide
          />
          <Field
            id="c-address2"
            name="address_line2"
            label="Address, second line"
            defaultValue={profile.address_line2}
            wide
          />
          <Field id="c-city" name="city" label="City" defaultValue={profile.city} />
          <Field id="c-state" name="state" label="State" defaultValue={profile.state} />
          <Field
            id="c-postal"
            name="postal_code"
            label="PIN code"
            inputMode="numeric"
            defaultValue={profile.postal_code}
          />
          <Field
            id="c-country"
            name="country"
            label="Country code"
            maxLength={2}
            defaultValue={profile.country}
            className="font-mono uppercase"
            hint="Two letters: IN for India."
          />
          <Field
            id="c-currency"
            name="currency"
            label="Currency"
            list="c-currencies"
            maxLength={3}
            defaultValue={basics.currency}
            className="font-mono uppercase"
          />
          <Suggestions id="c-currencies" options={["INR", "USD", "AED", "EUR"]} />
          <Field
            id="c-timezone"
            name="timezone"
            label="Time zone"
            list="c-timezones"
            defaultValue={basics.timezone}
            className="font-mono"
          />
          <Suggestions id="c-timezones" options={TIME_ZONES} />
        </>
      }
      onSave={(form) => {
        const get = (key: string) => String(form.get(key) ?? "").trim();
        return saveCompanyAction(
          {
            name: get("name") || basics.name,
            currency: (get("currency") || basics.currency).toUpperCase(),
            timezone: get("timezone") || basics.timezone,
          },
          {
            legal_name: get("legal_name"),
            registration_number: get("registration_number").toUpperCase(),
            contact_email: get("contact_email"),
            phone: get("phone"),
            address_line1: get("address_line1"),
            address_line2: get("address_line2"),
            city: get("city"),
            state: get("state"),
            postal_code: get("postal_code"),
            country: get("country").toUpperCase(),
          },
        );
      }}
    />
  );
}
