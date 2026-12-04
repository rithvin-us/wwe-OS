import {
  ArrowRight,
  BookOpen,
  LifeBuoy,
  LogIn,
  Cpu,
  MessageSquareWarning,
  Send,
  Settings,
  ShieldCheck,
  Terminal,
  Workflow,
} from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { AreaTabs } from "@/components/area-tabs";
import { HeroSearch } from "@/components/hero-search";
import { source } from "@/lib/source";

/** Exact messages from the product, each linked to the section that fixes it. */
const COMMON_PROBLEMS = [
  {
    message: "Too many attempts. Please wait a few minutes before trying again.",
    href: "/docs/troubleshooting/sign-in#too-many-attempts-please-wait-a-few-minutes-before-trying-again",
  },
  {
    message: "Face not recognized … Stand facing camera.",
    href: "/docs/troubleshooting/face-check-in#face-not-recognized--stand-facing-camera",
  },
  {
    message: "Check-in flagged for review: …",
    href: "/docs/troubleshooting/face-check-in#check-in-flagged-for-review-",
  },
  {
    message: "Face service temporarily unavailable. Please try again.",
    href: "/docs/troubleshooting/face-check-in#face-service-temporarily-unavailable-please-try-again",
  },
  {
    message: "Document safely stored. OCR requires manual review.",
    href: "/docs/troubleshooting/purchases-and-telegram#-document-safely-stored-ocr-requires-manual-review",
  },
  {
    message: "Scans stay “reading” and never finish",
    href: "/docs/troubleshooting/invoices#scans-stay-reading-and-never-finish",
  },
  {
    message: "Backend service unavailable. Please ensure the server is running.",
    href: "/docs/troubleshooting/sign-in#backend-service-unavailable-please-ensure-the-server-is-running",
  },
  {
    message: "The assistant can't answer right now",
    href: "/docs/troubleshooting/general#the-assistant-cant-answer-right-now",
  },
];

const START_HERE = [
  {
    href: "/docs/getting-started/signing-in",
    icon: <LogIn aria-hidden className="size-5" />,
    title: "Sign in",
    body: "Password or face sign-in, and what to do when you are locked out.",
  },
  {
    href: "/docs/getting-started/navigation",
    icon: <BookOpen aria-hidden className="size-5" />,
    title: "Find your way around",
    body: "The dashboard, today's focus, approvals, deadlines and shortcuts.",
  },
  {
    href: "/docs/troubleshooting",
    icon: <LifeBuoy aria-hidden className="size-5" />,
    title: "Fix a problem",
    body: "Look up the exact message on your screen and follow the fix.",
  },
];

const GO_DEEPER = [
  {
    href: "/docs/security",
    icon: <ShieldCheck aria-hidden className="size-5" />,
    title: "Security and privacy",
    body: "Argon2 passwords, HttpOnly sessions, HSTS, liveness checks, faces that never leave your database.",
  },
  {
    href: "/docs/how-it-works/face-check-in",
    icon: <Cpu aria-hidden className="size-5" />,
    title: "How it works",
    body: "1:N face matching with a safety margin, save-first bill reading, one tax rule, verified backups.",
  },
  {
    href: "/docs/workflows/month-end-payroll",
    icon: <Workflow aria-hidden className="size-5" />,
    title: "Workflows",
    body: "Month-end payroll to locked registers, bulk invoice import, PO to invoice, email intake.",
  },
  {
    href: "/docs/administrators",
    icon: <Terminal aria-hidden className="size-5" />,
    title: "Administrators",
    body: "Run the stack, read health checks, migrate, diagnose face check-in, restore backups.",
  },
];

const BOT_COMMANDS = [
  ["/purchase", "Send a bill photo or PDF"],
  ["/status", "Your latest upload"],
  ["/history", "Your five most recent bills"],
  ["/help", "Every command"],
];

const SHORTCUTS = [
  ["Ctrl K", "Command palette in WWE OS"],
  ["Alt Space", "Command palette in WWE OS"],
  ["Ctrl B", "Collapse or expand the sidebar"],
];

function pagesIn(folder: string) {
  return source
    .getPages()
    .filter((page) => page.slugs[0] === folder && page.slugs.length > 1)
    .map((page) => ({
      url: page.url,
      title: page.data.title,
      description: page.data.description,
    }));
}

function SectionHeading({ title, href, cta }: { title: string; href?: string; cta?: string }) {
  return (
    <div className="mb-4 flex items-end justify-between gap-4">
      <h2 className="text-lg font-semibold tracking-tight">{title}</h2>
      {href && cta ? (
        <Link
          href={href}
          className="inline-flex items-center gap-1 text-sm text-fd-muted-foreground hover:text-fd-foreground"
        >
          {cta}
          <ArrowRight aria-hidden className="size-3.5" />
        </Link>
      ) : null}
    </div>
  );
}

function Panel({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`rounded-lg border bg-fd-card ${className}`}>{children}</div>;
}

export default function HomePage() {
  const apps = pagesIn("apps");
  const system = pagesIn("system");
  const troubleshooting = pagesIn("troubleshooting");

  return (
    <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-16 px-6 py-10 md:px-10">
      {/* Hero */}
      <section className="flex flex-col gap-6 pt-6 md:pt-10">
        <h1 className="max-w-3xl text-4xl font-semibold tracking-tight md:text-5xl">WWE OS Help</h1>
        <p className="max-w-2xl text-lg text-fd-muted-foreground">
          Guides for running Water Works Engineering on WWE OS, and fixes for the exact messages the
          product shows.
        </p>
        <div className="flex flex-wrap items-center gap-3">
          <Link
            href="/docs/getting-started/signing-in"
            className="inline-flex items-center gap-1.5 rounded-full bg-fd-primary px-5 py-2.5 text-sm font-medium text-fd-primary-foreground transition-opacity hover:opacity-90"
          >
            Get started
            <ArrowRight aria-hidden className="size-3.5" />
          </Link>
          <Link
            href="/docs/troubleshooting"
            className="inline-flex items-center gap-1.5 rounded-full border px-5 py-2.5 text-sm font-medium transition-colors hover:bg-fd-accent"
          >
            <LifeBuoy aria-hidden className="size-4" />
            Fix a problem
          </Link>
        </div>
        <HeroSearch />
        <div className="flex flex-wrap gap-2 text-sm">
          <span className="text-fd-muted-foreground">Popular:</span>
          {[
            ["Face check-in", "/docs/apps/attendance-check-in"],
            ["Telegram bot", "/docs/apps/purchases"],
            ["Import invoices", "/docs/apps/invoices#import-past-invoices"],
            ["Payroll", "/docs/apps/hr#payroll"],
            ["Locked out", "/docs/troubleshooting/sign-in"],
          ].map(([label, href]) => (
            <Link
              key={href}
              href={href}
              className="rounded-full border px-3 py-1 text-fd-muted-foreground transition-colors hover:bg-fd-accent hover:text-fd-accent-foreground"
            >
              {label}
            </Link>
          ))}
        </div>
      </section>

      {/* Areas */}
      <section>
        <h2 className="mb-5 text-2xl font-semibold tracking-tight md:text-3xl">
          Everything the company runs, in one place
        </h2>
        <AreaTabs />
      </section>

      {/* Go deeper */}
      <section>
        <SectionHeading title="Go deeper" />
        <div className="grid gap-4 sm:grid-cols-2">
          {GO_DEEPER.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className="flex gap-4 rounded-lg border bg-fd-card p-5 transition-colors hover:bg-fd-accent"
            >
              <span className="flex size-9 shrink-0 items-center justify-center rounded-md border bg-fd-background text-fd-primary">
                {item.icon}
              </span>
              <span>
                <span className="block font-medium">{item.title}</span>
                <span className="mt-1 block text-sm text-fd-muted-foreground">{item.body}</span>
              </span>
            </Link>
          ))}
        </div>
      </section>

      {/* Start here */}
      <section>
        <SectionHeading title="Start here" />
        <div className="grid gap-4 md:grid-cols-3">
          {START_HERE.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className="group rounded-lg border bg-fd-card p-5 transition-colors hover:bg-fd-accent"
            >
              <span className="flex size-9 items-center justify-center rounded-md border bg-fd-background text-fd-primary">
                {item.icon}
              </span>
              <h3 className="mt-4 font-medium">{item.title}</h3>
              <p className="mt-1.5 text-sm text-fd-muted-foreground">{item.body}</p>
            </Link>
          ))}
        </div>
      </section>

      {/* Guides by app */}
      <section>
        <SectionHeading title="Guides by app" href="/docs/apps/hr" cta="All guides" />
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {apps.map((page) => (
            <Link
              key={page.url}
              href={page.url}
              className="rounded-lg border bg-fd-card p-4 transition-colors hover:bg-fd-accent"
            >
              <h3 className="text-sm font-medium">{page.title}</h3>
              <p className="mt-1 text-sm text-fd-muted-foreground">{page.description}</p>
            </Link>
          ))}
        </div>
      </section>

      {/* Problems + quick reference */}
      <section className="grid gap-6 lg:grid-cols-5">
        <div className="lg:col-span-3">
          <SectionHeading
            title="Common problems"
            href="/docs/troubleshooting"
            cta="Troubleshooting"
          />
          <Panel>
            <ul className="divide-y">
              {COMMON_PROBLEMS.map((problem) => (
                <li key={problem.href}>
                  <Link
                    href={problem.href}
                    className="flex items-center gap-3 px-4 py-3 text-sm transition-colors hover:bg-fd-accent"
                  >
                    <MessageSquareWarning
                      aria-hidden
                      className="size-4 shrink-0 text-fd-muted-foreground"
                    />
                    <span className="flex-1">{problem.message}</span>
                    <ArrowRight
                      aria-hidden
                      className="size-3.5 shrink-0 text-fd-muted-foreground"
                    />
                  </Link>
                </li>
              ))}
            </ul>
          </Panel>
        </div>

        <div className="flex flex-col gap-6 lg:col-span-2">
          <div>
            <SectionHeading
              title="Telegram bot"
              href="/docs/apps/purchases#bot-commands"
              cta="All commands"
            />
            <Panel className="p-4">
              <div className="mb-3 flex items-center gap-2 text-sm text-fd-muted-foreground">
                <Send aria-hidden className="size-4" />
                Or send a bill photo straight to the bot.
              </div>
              <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
                {BOT_COMMANDS.map(([command, meaning]) => (
                  <div key={command} className="contents">
                    <dt>
                      <code className="rounded bg-fd-muted px-1.5 py-0.5 text-xs">{command}</code>
                    </dt>
                    <dd className="text-fd-muted-foreground">{meaning}</dd>
                  </div>
                ))}
              </dl>
            </Panel>
          </div>

          <div>
            <SectionHeading title="Keyboard shortcuts" />
            <Panel className="p-4">
              <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
                {SHORTCUTS.map(([keys, meaning]) => (
                  <div key={keys} className="contents">
                    <dt>
                      <kbd className="rounded border bg-fd-muted px-1.5 py-0.5 font-mono text-xs">
                        {keys}
                      </kbd>
                    </dt>
                    <dd className="text-fd-muted-foreground">{meaning}</dd>
                  </div>
                ))}
              </dl>
            </Panel>
          </div>
        </div>
      </section>

      {/* Troubleshooting areas + system */}
      <section className="grid gap-6 lg:grid-cols-2">
        <div>
          <SectionHeading title="Troubleshooting by area" />
          <Panel>
            <ul className="divide-y">
              {troubleshooting.map((page) => (
                <li key={page.url}>
                  <Link
                    href={page.url}
                    className="block px-4 py-3 transition-colors hover:bg-fd-accent"
                  >
                    <span className="text-sm font-medium">{page.title}</span>
                    <span className="mt-0.5 block text-sm text-fd-muted-foreground">
                      {page.description}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </Panel>
        </div>
        <div>
          <SectionHeading title="System pages" />
          <Panel>
            <ul className="divide-y">
              {system.map((page) => (
                <li key={page.url}>
                  <Link
                    href={page.url}
                    className="flex items-start gap-3 px-4 py-3 transition-colors hover:bg-fd-accent"
                  >
                    <Settings
                      aria-hidden
                      className="mt-0.5 size-4 shrink-0 text-fd-muted-foreground"
                    />
                    <span>
                      <span className="text-sm font-medium">{page.title}</span>
                      <span className="mt-0.5 block text-sm text-fd-muted-foreground">
                        {page.description}
                      </span>
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </Panel>
          <p className="mt-4 text-sm text-fd-muted-foreground">
            Something wrong across the board? Check{" "}
            <Link href="/docs/system/maintenance" className="underline underline-offset-4">
              Maintenance
            </Link>{" "}
            first. It shows whether the server, the assistant and face check-in are working.
          </p>
        </div>
      </section>

      <footer className="border-t pt-6 text-sm text-fd-muted-foreground">
        Every message quoted on this site is copied from the product, so you can search for the
        exact words on your screen.
      </footer>
    </main>
  );
}
