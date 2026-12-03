import { getPurchaseBillStats } from "@/lib/purchase";

/**
 * BFF for sidebar/command-palette badge counts — the sidebar is a client
 * component and can't call the server-only djangoFetch directly. Only
 * covers areas with a genuinely wired count today; anything without a real
 * backend number is left out rather than guessed at.
 */
export async function GET(): Promise<Response> {
  const purchaseStats = await getPurchaseBillStats().catch(() => null);

  return Response.json({
    purchase: purchaseStats?.needs_attention ?? 0,
  });
}
