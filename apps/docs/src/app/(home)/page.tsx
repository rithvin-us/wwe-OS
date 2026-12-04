import Link from "next/link";

const SECTIONS = [
  {
    href: "/docs/getting-started/signing-in",
    title: "Get started",
    body: "Sign in, find your way around the dashboard, and open any page fast.",
  },
  {
    href: "/docs/apps/hr",
    title: "Use the apps",
    body: "HR, attendance, purchases, invoices, documents, delivery challans and reports.",
  },
  {
    href: "/docs/troubleshooting",
    title: "Fix a problem",
    body: "The exact message you see, what it means, and what to do next.",
  },
];

export default function HomePage() {
  return (
    <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col px-6 py-16">
      <h1 className="text-3xl font-semibold tracking-tight">WWE OS Help</h1>
      <p className="mt-3 max-w-2xl text-fd-muted-foreground">
        How to use WWE OS, the operations software of Water Works Engineering, and how to fix the
        problems you may run into.
      </p>
      <div className="mt-10 grid gap-4 sm:grid-cols-3">
        {SECTIONS.map((section) => (
          <Link
            key={section.href}
            href={section.href}
            className="rounded-lg border bg-fd-card p-5 transition-colors hover:bg-fd-accent"
          >
            <h2 className="font-medium">{section.title}</h2>
            <p className="mt-2 text-sm text-fd-muted-foreground">{section.body}</p>
          </Link>
        ))}
      </div>
    </main>
  );
}
