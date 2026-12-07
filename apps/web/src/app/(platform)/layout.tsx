import { AppShell } from "@/components/app-shell";
import { djangoFetch, isAuthenticated } from "@/lib/api/server";
import { isSampleSession } from "@/lib/auth/sample-session";
import { redirect } from "next/navigation";

export default async function PlatformLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  if (!(await isAuthenticated())) {
    redirect("/login");
  }

  // The header shows who is signed in. A failed lookup hides the name rather
  // than blocking the page; the session itself was already checked above.
  const accountName = await djangoFetch<{ user: { username: string } }>("/api/v1/auth/me/")
    .then((me) => me.user.username)
    .catch(() => null);

  return (
    <AppShell accountName={accountName} sampleData={await isSampleSession()}>
      {children}
    </AppShell>
  );
}
