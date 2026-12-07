"use client";

import { useEffect, useRef, useState, useTransition } from "react";
import type { FormEvent, ReactNode } from "react";
import { useRouter } from "next/navigation";
import { Pencil } from "@bop/icons";
import { Button } from "@bop/ui/components/button";
import { Input } from "@bop/ui/components/input";
import { Label } from "@bop/ui/components/label";
import { cn } from "@bop/ui/lib/utils";
import { toast } from "sonner";

import type { ActionResult } from "@/app/(platform)/settings/actions";

/** One settings section: a title row with an optional action, then the body. */
export function SettingsSection({
  title,
  description,
  action,
  children,
  className,
}: {
  title: string;
  description?: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={cn("rounded-lg border border-border bg-card", className)}>
      <header className="flex flex-wrap items-start justify-between gap-3 border-b border-border px-4 py-3 sm:px-5">
        <div className="min-w-0 space-y-0.5">
          <h2 className="text-sm font-medium text-foreground">{title}</h2>
          {description ? <p className="text-xs text-muted-foreground">{description}</p> : null}
        </div>
        {action}
      </header>
      <div className="px-4 py-2 sm:px-5">{children}</div>
    </section>
  );
}

/**
 * A section that reads as a list and becomes a form only after "Edit", so
 * a stray tap on a phone never changes a setting. Escape or Cancel throws
 * the edit away; a successful save returns to the read view.
 */
export function EditableSection({
  title,
  description,
  view,
  fields,
  onSave,
}: {
  title: string;
  description?: string;
  view: ReactNode;
  fields: ReactNode;
  onSave: (form: FormData) => Promise<ActionResult>;
}) {
  const [editing, setEditing] = useState(false);
  const [pending, startTransition] = useTransition();
  const formRef = useRef<HTMLFormElement>(null);
  const router = useRouter();

  useEffect(() => {
    if (editing) {
      formRef.current?.querySelector<HTMLInputElement>("input:not([disabled])")?.focus();
    }
  }, [editing]);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    startTransition(async () => {
      const result = await onSave(form);
      if (!result.ok) {
        toast.error(result.message);
        return;
      }
      toast.success(result.message);
      setEditing(false);
      router.refresh();
    });
  }

  return (
    <SettingsSection
      title={title}
      description={description}
      action={
        editing ? null : (
          <Button size="sm" variant="secondary" onClick={() => setEditing(true)}>
            <Pencil aria-hidden />
            Edit
          </Button>
        )
      }
    >
      {editing ? (
        <form
          ref={formRef}
          onSubmit={submit}
          onKeyDown={(event) => {
            if (event.key === "Escape" && !pending) {
              setEditing(false);
            }
          }}
          className="space-y-5 py-3"
        >
          <div className="grid gap-4 sm:grid-cols-2">{fields}</div>
          <div className="flex flex-wrap justify-end gap-2 border-t border-border pt-4">
            <Button
              type="button"
              variant="ghost"
              onClick={() => setEditing(false)}
              disabled={pending}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={pending}>
              {pending ? "Saving…" : "Save changes"}
            </Button>
          </div>
        </form>
      ) : (
        view
      )}
    </SettingsSection>
  );
}

/** A labelled text field for an `EditableSection`. */
export function Field({
  label,
  hint,
  wide = false,
  id,
  ...input
}: {
  label: string;
  hint?: string;
  wide?: boolean;
  id: string;
} & React.ComponentProps<typeof Input>) {
  return (
    <div className={cn("space-y-1.5", wide && "sm:col-span-2")}>
      <Label htmlFor={id}>{label}</Label>
      <Input id={id} aria-describedby={hint ? `${id}-hint` : undefined} {...input} />
      {hint ? (
        <p id={`${id}-hint`} className="text-xs text-muted-foreground">
          {hint}
        </p>
      ) : null}
    </div>
  );
}

/** Common choices offered under a free-text field (time zone, currency). */
export function Suggestions({ id, options }: { id: string; options: readonly string[] }) {
  return (
    <datalist id={id}>
      {options.map((option) => (
        <option key={option} value={option} />
      ))}
    </datalist>
  );
}

export const TIME_ZONES = [
  "Asia/Kolkata",
  "Asia/Dubai",
  "Asia/Singapore",
  "Europe/London",
  "America/New_York",
  "UTC",
] as const;
