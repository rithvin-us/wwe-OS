"use client";

import { useSearchContext } from "fumadocs-ui/contexts/search";
import { Search } from "lucide-react";

export function HeroSearch() {
  const { setOpenSearch } = useSearchContext();

  return (
    <button
      type="button"
      onClick={() => setOpenSearch(true)}
      className="flex w-full max-w-xl items-center gap-3 rounded-lg border bg-fd-card px-4 py-3 text-left text-fd-muted-foreground shadow-sm transition-colors hover:bg-fd-accent hover:text-fd-accent-foreground"
    >
      <Search aria-hidden className="size-4 shrink-0" />
      <span className="flex-1 text-sm">Search a message, a page or a task</span>
      <kbd className="hidden rounded border bg-fd-muted px-1.5 py-0.5 font-mono text-xs sm:inline">
        Ctrl K
      </kbd>
    </button>
  );
}
