"use client";

import { ArrowUp, ChevronRight, FileText, Loader2, RotateCcw } from "@bop/icons";
import { Button } from "@bop/ui/components/button";
import { cn } from "@bop/ui/lib/utils";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { indexLabel } from "@/config/search";

interface Source {
  title: string;
  url: string;
  index: string;
  excerpt: string;
}

interface Answer {
  answer: string;
  sources: Source[];
  grounded: boolean;
}

interface Turn {
  id: number;
  question: string;
  answer: Answer | null;
  error: string | null;
}

const SUGGESTIONS = [
  { question: "Which invoices are still unpaid?", area: "Invoices" },
  { question: "Which contracts end in the next 30 days?", area: "Contracts" },
  { question: "Which of our sites are in an SEZ?", area: "Sites" },
  { question: "Show the documents filed this month", area: "Documents" },
];

function Composer({
  value,
  onChange,
  onSubmit,
  busy,
  autoFocus,
}: {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  busy: boolean;
  autoFocus?: boolean;
}) {
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
      className="rounded-xl border border-border bg-muted/60 p-1"
    >
      <div className="flex items-end gap-2 rounded-lg border border-border bg-card p-2 focus-within:border-ring/60">
        <textarea
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              onSubmit();
            }
          }}
          rows={2}
          autoFocus={autoFocus}
          aria-label="Your question"
          placeholder="Ask about invoices, customers, sites, contracts or documents"
          className="max-h-48 min-h-12 flex-1 resize-none bg-transparent px-2 py-1.5 text-sm text-foreground placeholder:text-muted-foreground focus-visible:outline-none"
        />
        <Button type="submit" size="icon" disabled={busy || !value.trim()} aria-label="Ask">
          {busy ? (
            <Loader2 aria-hidden className="size-4 animate-spin" />
          ) : (
            <ArrowUp aria-hidden className="size-4" />
          )}
        </Button>
      </div>
    </form>
  );
}

function TurnView({ turn }: { turn: Turn }) {
  return (
    <article className="space-y-4">
      <h2 className="text-base font-medium text-foreground">{turn.question}</h2>

      {turn.answer === null && turn.error === null ? (
        <p className="flex items-center gap-2 text-sm text-muted-foreground">
          <Loader2 aria-hidden className="size-4 animate-spin" />
          Looking through your records
        </p>
      ) : null}

      {turn.error ? (
        <p className="rounded-lg border border-destructive/30 px-4 py-3 text-sm text-destructive">
          {turn.error}
        </p>
      ) : null}

      {turn.answer ? (
        <>
          <p className="text-sm leading-relaxed whitespace-pre-wrap text-foreground">
            {turn.answer.answer}
          </p>
          <p className="flex items-center gap-2 text-xs text-muted-foreground">
            <span
              aria-hidden
              className={cn(
                "size-1.5 rounded-full",
                turn.answer.grounded ? "bg-success" : "bg-muted-foreground-subtle",
              )}
            />
            {turn.answer.grounded
              ? `From your records · ${turn.answer.sources.length} ${turn.answer.sources.length === 1 ? "source" : "sources"}`
              : "No matching records found"}
          </p>

          {turn.answer.sources.length > 0 ? (
            <ol className="divide-y divide-border rounded-lg border border-border bg-card">
              {turn.answer.sources.map((source, index) => (
                <li key={`${source.index}-${source.url}-${source.title}`}>
                  <Link
                    href={source.url || "/search"}
                    className="group flex items-start gap-3 px-4 py-3 transition-colors duration-(--duration-fast) hover:bg-accent focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none"
                  >
                    <span className="mt-0.5 w-4 shrink-0 font-mono text-xs text-muted-foreground tabular-nums">
                      {index + 1}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm text-foreground">{source.title}</span>
                      <span className="block truncate text-xs text-muted-foreground">
                        {indexLabel(source.index)}
                        {source.excerpt ? ` · ${source.excerpt}` : ""}
                      </span>
                    </span>
                    <ChevronRight
                      aria-hidden
                      className="mt-0.5 size-4 shrink-0 text-muted-foreground group-hover:text-foreground"
                    />
                  </Link>
                </li>
              ))}
            </ol>
          ) : null}
        </>
      ) : null}
    </article>
  );
}

/**
 * The grounded assistant: questions answered only from company records, each
 * answer listing the records it came from. Turns stack in this session so a
 * follow-up keeps the earlier answer in view.
 */
export function AssistantPanel() {
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const nextId = useRef(1);
  const endRef = useRef<HTMLDivElement>(null);
  const busy = turns.some((turn) => turn.answer === null && turn.error === null);

  useEffect(() => {
    if (turns.length > 0) {
      endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
    }
  }, [turns]);

  async function ask(raw: string) {
    const trimmed = raw.trim();
    if (!trimmed || busy) {
      return;
    }
    const id = nextId.current++;
    setTurns((prev) => [...prev, { id, question: trimmed, answer: null, error: null }]);
    setQuestion("");

    let answer: Answer | null = null;
    let error: string | null = null;
    try {
      const response = await fetch("/api/ai/assistant", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: trimmed }),
      });
      const data = await response.json();
      if (response.ok) {
        answer = data as Answer;
      } else {
        error = data.error ?? "The assistant can't answer right now";
      }
    } catch {
      error = "The assistant can't answer right now";
    }
    setTurns((prev) => prev.map((turn) => (turn.id === id ? { ...turn, answer, error } : turn)));
  }

  if (turns.length === 0) {
    return (
      <div className="space-y-8 pt-4">
        <Composer
          value={question}
          onChange={setQuestion}
          onSubmit={() => ask(question)}
          busy={busy}
          autoFocus
        />
        <section aria-label="Try asking" className="space-y-2">
          <h2 className="text-sm text-muted-foreground">Try asking</h2>
          <ul>
            {SUGGESTIONS.map((item) => (
              <li key={item.question} className="border-b border-border last:border-b-0">
                <button
                  type="button"
                  onClick={() => ask(item.question)}
                  className="group -mx-2 flex w-[calc(100%+1rem)] items-center gap-3 rounded-md px-2 py-3 text-left text-sm transition-colors duration-(--duration-fast) hover:bg-accent focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none"
                >
                  <FileText aria-hidden className="size-4 shrink-0 text-muted-foreground" />
                  <span className="min-w-0 flex-1 truncate text-foreground">{item.question}</span>
                  <span className="shrink-0 text-xs text-muted-foreground">{item.area}</span>
                  <ChevronRight
                    aria-hidden
                    className="size-4 shrink-0 text-muted-foreground group-hover:text-foreground"
                  />
                </button>
              </li>
            ))}
          </ul>
        </section>
      </div>
    );
  }

  return (
    <div className="space-y-10">
      {turns.map((turn) => (
        <TurnView key={turn.id} turn={turn} />
      ))}
      <div ref={endRef} className="sticky bottom-4 space-y-2">
        <Composer
          value={question}
          onChange={setQuestion}
          onSubmit={() => ask(question)}
          busy={busy}
        />
        <div className="flex justify-end">
          <Button variant="ghost" size="sm" onClick={() => setTurns([])} disabled={busy}>
            <RotateCcw aria-hidden />
            New conversation
          </Button>
        </div>
      </div>
    </div>
  );
}
