import { Skeleton } from "@bop/ui/components/skeleton";

/**
 * Full-page fallback for the home dashboard. Mirrors the real layout (hero,
 * search, three columns, analytics) so streamed-in content never
 * shifts.
 */
export default function DashboardLoading() {
  return (
    <div className="mx-auto w-full max-w-5xl space-y-12 pb-12">
      <div className="flex flex-col items-center gap-6 pt-4 md:pt-10">
        <Skeleton className="h-8 w-44 rounded-full" />
        <Skeleton className="h-10 w-96 max-w-full" />
      </div>

      <div className="space-y-8">
        <Skeleton className="h-13 w-full rounded-xl" />
        <div className="grid gap-8 md:grid-cols-3 md:gap-6">
          {Array.from({ length: 3 }).map((_, col) => (
            <div key={col} className="space-y-2">
              <Skeleton className="h-4 w-28" />
              {Array.from({ length: 4 }).map((_, row) => (
                <Skeleton key={row} className="h-12 w-full" />
              ))}
            </div>
          ))}
        </div>
      </div>

      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <Skeleton className="h-6 w-28" />
          <Skeleton className="h-9 w-72" />
        </div>
        <Skeleton className="h-24 w-full rounded-lg" />
        <Skeleton className="h-80 w-full rounded-lg" />
      </div>
    </div>
  );
}
