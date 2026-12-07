import { Skeleton } from "@bop/ui/components/skeleton";

/**
 * Neutral fallback for every platform page that has no loader of its own:
 * a page header and a content block, so no page flashes another page's
 * layout while it streams in. The home dashboard has its own skeleton in
 * (home)/loading.tsx.
 */
export default function PlatformLoading() {
  return (
    <div className="space-y-6" aria-busy="true" aria-label="Loading">
      <div className="space-y-2">
        <Skeleton className="h-7 w-56 max-w-full" />
        <Skeleton className="h-4 w-80 max-w-full" />
      </div>
      <Skeleton className="h-64 w-full rounded-lg" />
    </div>
  );
}
