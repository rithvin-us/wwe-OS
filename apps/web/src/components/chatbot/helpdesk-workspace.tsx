"use client";

import { ArrowUp, Check, Loader2 } from "@bop/icons";
import { Button } from "@bop/ui/components/button";
import { Textarea } from "@bop/ui/components/textarea";
import { cn } from "@bop/ui/lib/utils";
import { useState } from "react";
import type { ReactNode } from "react";
import { toast } from "sonner";

import { saveAssistantPreferencesAction } from "@/app/(platform)/chatbot/actions";
import type { ChatMessage } from "@/app/api/ai/chatbot/route";
import {
  DEFAULT_MODEL,
  FOCUS_MODES,
  MODEL_OPTIONS,
  TONE_OPTIONS,
  toneFor,
} from "@/config/assistant";
import type { ToneOption } from "@/config/assistant";

interface SavedAIPrefs {
  season_mode?: string;
  custom_rules?: string;
  model?: string;
  temperature?: number;
}

/** One settings group: a heading and plain description, then its controls. */
function SettingsSection({
  title,
  description,
  children,
}: {
  title: string;
  description: string;
  children: ReactNode;
}) {
  return (
    <section className="rounded-lg border border-border bg-card">
      <header className="space-y-1 border-b border-border px-5 py-4">
        <h2 className="text-sm font-medium text-foreground">{title}</h2>
        <p className="text-sm text-muted-foreground">{description}</p>
      </header>
      <div className="p-2">{children}</div>
    </section>
  );
}

/** A selectable row with a radio mark — used for focus and model choices. */
function ChoiceRow({
  name,
  selected,
  disabled = false,
  title,
  summary,
  meta,
  onSelect,
}: {
  name: string;
  selected: boolean;
  disabled?: boolean;
  title: string;
  summary: string;
  meta?: string;
  onSelect: () => void;
}) {
  return (
    <label
      className={cn(
        "flex items-start gap-3 rounded-md px-3 py-3 transition-colors duration-(--duration-fast)",
        disabled ? "cursor-not-allowed opacity-60" : "cursor-pointer hover:bg-accent",
        selected && "bg-accent",
      )}
    >
      <input
        type="radio"
        name={name}
        checked={selected}
        disabled={disabled}
        onChange={onSelect}
        className="peer sr-only"
      />
      <span
        aria-hidden
        className={cn(
          "mt-0.5 flex size-4 shrink-0 items-center justify-center rounded-full border peer-focus-visible:ring-[3px] peer-focus-visible:ring-ring/50",
          selected ? "border-primary bg-primary" : "border-input bg-card",
        )}
      >
        {selected ? <span className="size-1.5 rounded-full bg-primary-foreground" /> : null}
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-sm text-foreground">{title}</span>
        <span className="block text-sm text-muted-foreground">{summary}</span>
      </span>
      {meta ? <span className="shrink-0 text-xs text-muted-foreground">{meta}</span> : null}
    </label>
  );
}

function renderBold(text: string) {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
    part.startsWith("**") && part.endsWith("**") ? (
      <strong key={i} className="font-medium">
        {part.slice(2, -2)}
      </strong>
    ) : (
      part
    ),
  );
}

/** Ask Rithu a test question. Uses the settings as last saved on the server. */
function TryPanel({ dirty }: { dirty: boolean }) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);

  async function send() {
    const text = input.trim();
    if (!text || busy) {
      return;
    }
    const stamp = new Date().toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
    setMessages((prev) => [
      ...prev,
      { id: `usr_${Date.now()}`, sender: "user", text, timestamp: stamp },
    ]);
    setInput("");
    setBusy(true);
    try {
      const res = await fetch("/api/ai/chatbot", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: text }),
      });
      const data = (await res.json()) as ChatMessage & { error?: string };
      if (!res.ok) {
        toast.error(data.error || "Rithu couldn't answer just now");
        return;
      }
      setMessages((prev) => [...prev, { ...data, timestamp: stamp }]);
    } catch {
      toast.error("Rithu couldn't answer just now");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="flex h-[min(36rem,calc(100svh-10rem))] flex-col rounded-lg border border-border bg-card">
      <header className="space-y-1 border-b border-border px-5 py-4">
        <h2 className="text-sm font-medium text-foreground">Try it</h2>
        <p className="text-sm text-muted-foreground">
          {dirty
            ? "Save first — Rithu answers with your saved settings"
            : "Uses your saved settings"}
        </p>
      </header>

      <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4">
        {messages.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            Ask something you&rsquo;d ask on a normal day, like &ldquo;Which bills are
            unpaid?&rdquo;
          </p>
        ) : (
          messages.map((msg) =>
            msg.sender === "user" ? (
              <p
                key={msg.id}
                className="ml-auto w-fit max-w-[85%] rounded-lg bg-muted px-3 py-2 text-sm text-foreground"
              >
                {msg.text}
              </p>
            ) : (
              <p
                key={msg.id}
                className="text-sm leading-relaxed whitespace-pre-wrap text-foreground"
              >
                {renderBold(msg.text)}
              </p>
            ),
          )
        )}
        {busy ? (
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <Loader2 aria-hidden className="size-4 animate-spin" />
            Thinking
          </p>
        ) : null}
      </div>

      <form
        onSubmit={(event) => {
          event.preventDefault();
          void send();
        }}
        className="flex items-center gap-2 border-t border-border p-3"
      >
        <input
          value={input}
          onChange={(event) => setInput(event.target.value)}
          placeholder="Ask Rithu"
          disabled={busy}
          className="h-9 min-w-0 flex-1 rounded-md bg-transparent px-2 text-sm text-foreground placeholder:text-muted-foreground focus-visible:outline-none"
        />
        <Button type="submit" size="icon" disabled={!input.trim() || busy} aria-label="Send">
          <ArrowUp aria-hidden className="size-4" />
        </Button>
      </form>
    </section>
  );
}

/**
 * Rithu's settings. Every control here is read by the chatbot route
 * (`/api/ai/chatbot`): the focus directive, the instructions, the model and
 * the temperature. Nothing is shown that the assistant does not use.
 */
export function HelpdeskWorkspace({
  initialConfig,
  providers,
}: {
  initialConfig?: Record<string, unknown>;
  /** Which AI providers have a key configured; null when unknown. */
  providers: Record<string, boolean> | null;
}) {
  const saved = (initialConfig?.ai_preferences ?? {}) as SavedAIPrefs;
  const initial = {
    focus: FOCUS_MODES.some((m) => m.id === saved.season_mode) ? (saved.season_mode ?? "") : "",
    rules: saved.custom_rules ?? "",
    model: saved.model || DEFAULT_MODEL,
    tone: toneFor(saved.temperature),
  };

  const [baseline, setBaseline] = useState(initial);
  const [focus, setFocus] = useState(initial.focus);
  const [rules, setRules] = useState(initial.rules);
  const [model, setModel] = useState(initial.model);
  const [tone, setTone] = useState<ToneOption["id"]>(initial.tone);
  const [saving, setSaving] = useState(false);

  const dirty =
    focus !== baseline.focus ||
    rules !== baseline.rules ||
    model !== baseline.model ||
    tone !== baseline.tone;

  async function save() {
    setSaving(true);
    const temperature = TONE_OPTIONS.find((t) => t.id === tone)?.temperature ?? 0.5;
    const res = await saveAssistantPreferencesAction({
      season_mode: focus,
      custom_rules: rules.trim(),
      model,
      temperature,
    });
    setSaving(false);
    if (res.ok) {
      setBaseline({ focus, rules, model, tone });
      toast.success(res.message);
    } else {
      toast.error(res.message);
    }
  }

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
      <div className="space-y-6">
        <SettingsSection
          title="Focus"
          description="What Rithu looks at first. Change it as the season changes"
        >
          <div role="radiogroup" aria-label="Focus" className="space-y-0.5">
            {FOCUS_MODES.map((mode) => (
              <ChoiceRow
                key={mode.id || "everyday"}
                name="focus"
                selected={focus === mode.id}
                title={mode.name}
                summary={mode.summary}
                onSelect={() => setFocus(mode.id)}
              />
            ))}
          </div>
        </SettingsSection>

        <SettingsSection
          title="Instructions"
          description="Standing rules Rithu follows in every answer, in your own words"
        >
          <div className="space-y-2 p-3">
            <Textarea
              value={rules}
              onChange={(event) => setRules(event.target.value)}
              rows={6}
              maxLength={4000}
              placeholder={
                "Reply in short bullet points.\nShow amounts in lakhs.\nMention the vendor name with every bill."
              }
            />
            <p className="flex justify-between gap-4 text-xs text-muted-foreground">
              <span>Leave empty to use Rithu&rsquo;s default manner</span>
              <span className="font-mono tabular-nums">{rules.length} / 4000</span>
            </p>
          </div>
        </SettingsSection>

        <SettingsSection
          title="Answers"
          description="Which model answers, and how freely it words things"
        >
          <div role="radiogroup" aria-label="Model" className="space-y-0.5">
            {MODEL_OPTIONS.map((option) => {
              const available = providers === null || providers[option.provider] === true;
              return (
                <ChoiceRow
                  key={option.id}
                  name="model"
                  selected={model === option.id}
                  disabled={!available && model !== option.id}
                  title={option.name}
                  summary={option.summary}
                  meta={available ? undefined : "Not set up"}
                  onSelect={() => setModel(option.id)}
                />
              );
            })}
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border px-3 pt-4 pb-2 mt-2">
            <span className="text-sm text-foreground">Wording</span>
            <div
              role="radiogroup"
              aria-label="Wording"
              className="inline-flex rounded-lg border border-border bg-muted p-1"
            >
              {TONE_OPTIONS.map((option) => (
                <button
                  key={option.id}
                  type="button"
                  role="radio"
                  aria-checked={tone === option.id}
                  onClick={() => setTone(option.id)}
                  className={cn(
                    "rounded-md px-3 py-1 text-sm transition-colors duration-(--duration-fast) focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none",
                    tone === option.id
                      ? "bg-card text-foreground shadow-xs"
                      : "text-muted-foreground hover:text-foreground",
                  )}
                >
                  {option.name}
                </button>
              ))}
            </div>
          </div>
        </SettingsSection>

        <div className="flex items-center justify-end gap-3">
          {!dirty && !saving ? (
            <span className="flex items-center gap-1.5 text-sm text-muted-foreground">
              <Check aria-hidden className="size-4" />
              All changes saved
            </span>
          ) : null}
          <Button onClick={save} disabled={!dirty || saving}>
            {saving ? <Loader2 aria-hidden className="animate-spin" /> : null}
            Save changes
          </Button>
        </div>
      </div>

      <div className="lg:sticky lg:top-20">
        <TryPanel dirty={dirty} />
      </div>
    </div>
  );
}
