"use client";

import { ArrowRight, FileText, Folder, LineChart, Users } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import type { ReactNode } from "react";

interface Area {
  id: string;
  label: string;
  icon: ReactNode;
  heading: string;
  body: string;
  /** A short, real thing to try, shown in a mono box. */
  tryLabel: string;
  tryValue: string;
  cta: { label: string; href: string };
  related: { label: string; href: string }[];
}

const AREAS: Area[] = [
  {
    id: "people",
    label: "People",
    icon: <Users aria-hidden className="size-4" />,
    heading: "Employees, attendance and payroll",
    body: "Keep the employee master, let staff check in with their face, run payroll and generate statutory registers such as Form B and Form XXVI.",
    tryLabel: "Send employees the check-in link",
    tryValue: "HR → Attendance → Share check-in link",
    cta: { label: "Set up face check-in", href: "/docs/apps/attendance-check-in" },
    related: [
      { label: "Employees", href: "/docs/apps/hr#employees" },
      { label: "Payroll", href: "/docs/apps/hr#payroll" },
      { label: "Deductions", href: "/docs/apps/hr#deductions" },
      { label: "Registers", href: "/docs/apps/hr#statutory-registers" },
    ],
  },
  {
    id: "money",
    label: "Money",
    icon: <FileText aria-hidden className="size-4" />,
    heading: "Purchases in, invoices out",
    body: "Bills sent to the Telegram bot are read automatically. Raise AMC and sales invoices on the company format, convert purchase orders, and back-fill past invoices from scans.",
    tryLabel: "Send a bill to the Telegram bot",
    tryValue: "/purchase",
    cta: { label: "Send your first bill", href: "/docs/apps/purchases" },
    related: [
      { label: "Review a bill", href: "/docs/apps/purchases#review-and-correct-a-bill" },
      { label: "Raise an invoice", href: "/docs/apps/invoices#raise-an-invoice" },
      {
        label: "PO to invoice",
        href: "/docs/apps/invoices#raise-an-invoice-from-a-purchase-order",
      },
      { label: "Import invoices", href: "/docs/apps/invoices#import-past-invoices" },
    ],
  },
  {
    id: "documents",
    label: "Documents & delivery",
    icon: <Folder aria-hidden className="size-4" />,
    heading: "Files, versions and delivery challans",
    body: "Store contracts and outside files with versions and AI summaries, receive email attachments automatically, and generate PDF delivery challans for equipment sent to sites.",
    tryLabel: "Generate a delivery challan",
    tryValue: "Delivery Challans → Generate DC",
    cta: { label: "Upload a document", href: "/docs/apps/documents" },
    related: [
      { label: "Versions", href: "/docs/apps/documents#versions" },
      { label: "Share links", href: "/docs/apps/documents#share-a-document" },
      {
        label: "Email intake",
        href: "/docs/apps/documents#receive-email-attachments-automatically",
      },
      { label: "Delivery Challans", href: "/docs/apps/delivery-challans" },
    ],
  },
  {
    id: "insight",
    label: "Insight",
    icon: <LineChart aria-hidden className="size-4" />,
    heading: "Reports, the timeline and the assistant",
    body: "Run ready-made reports, follow everything recorded across the company in one feed, and ask the assistant questions answered only from your own records.",
    tryLabel: "Ask the assistant",
    tryValue: "Which invoices are still unpaid?",
    cta: { label: "Ask your first question", href: "/docs/apps/assistant" },
    related: [
      { label: "Reports", href: "/docs/apps/reports" },
      { label: "Business Timeline", href: "/docs/apps/business-timeline" },
      { label: "Maintenance", href: "/docs/system/maintenance" },
    ],
  },
];

export function AreaTabs() {
  const [active, setActive] = useState(AREAS[0].id);
  const area = AREAS.find((a) => a.id === active) ?? AREAS[0];

  return (
    <div className="overflow-hidden rounded-lg border bg-fd-card">
      <div role="tablist" aria-label="Business areas" className="flex overflow-x-auto border-b">
        {AREAS.map((a) => {
          const selected = a.id === active;
          return (
            <button
              key={a.id}
              type="button"
              role="tab"
              aria-selected={selected}
              aria-controls={`area-${a.id}`}
              onClick={() => setActive(a.id)}
              className={`shrink-0 border-b-2 px-5 py-3 text-sm transition-colors ${
                selected
                  ? "border-fd-primary font-medium text-fd-foreground"
                  : "border-transparent text-fd-muted-foreground hover:text-fd-foreground"
              }`}
            >
              {a.label}
            </button>
          );
        })}
      </div>

      <div id={`area-${area.id}`} role="tabpanel" className="flex flex-col gap-5 p-6 md:p-8">
        <div className="flex items-center gap-3">
          <span className="flex size-8 items-center justify-center rounded-md border bg-fd-background text-fd-primary">
            {area.icon}
          </span>
          <h3 className="text-lg font-medium">{area.heading}</h3>
        </div>
        <p className="max-w-3xl text-fd-muted-foreground">{area.body}</p>

        <div className="max-w-xl">
          <p className="mb-1.5 text-xs text-fd-muted-foreground">{area.tryLabel}</p>
          <div className="rounded-md border bg-fd-background px-4 py-3 font-mono text-sm">
            {area.tryValue}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
          <Link
            href={area.cta.href}
            className="inline-flex items-center gap-1.5 rounded-full border px-4 py-2 text-sm font-medium transition-colors hover:bg-fd-accent"
          >
            {area.cta.label}
            <ArrowRight aria-hidden className="size-3.5" />
          </Link>
          {area.related.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              className="text-sm text-fd-muted-foreground hover:text-fd-foreground"
            >
              {link.label}
            </Link>
          ))}
        </div>
      </div>
    </div>
  );
}
