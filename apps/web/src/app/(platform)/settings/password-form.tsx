"use client";

import { useRef, useState, useTransition } from "react";
import type { FormEvent } from "react";
import { Eye, EyeOff, KeyRound } from "@bop/icons";
import { Button } from "@bop/ui/components/button";
import { DetailItem, DetailList } from "@bop/ui/components/detail-list";
import { Input } from "@bop/ui/components/input";
import { Label } from "@bop/ui/components/label";
import { toast } from "sonner";

import { changePasswordAction } from "@/app/(platform)/settings/actions";
import { SettingsSection } from "@/app/(platform)/settings/settings-section";

/** Password: hidden behind "Change password"; a change signs other devices out. */
export function PasswordForm() {
  const formRef = useRef<HTMLFormElement>(null);
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [show, setShow] = useState(false);
  const [pending, startTransition] = useTransition();

  function close() {
    formRef.current?.reset();
    setError(null);
    setOpen(false);
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const current = String(form.get("current_password") ?? "");
    const next = String(form.get("new_password") ?? "");
    if (next.length < 8) {
      setError("Use at least 8 characters.");
      return;
    }
    if (next !== String(form.get("confirm") ?? "")) {
      setError("The two new passwords are different. Type the same one twice.");
      return;
    }
    setError(null);
    startTransition(async () => {
      const result = await changePasswordAction({ current_password: current, new_password: next });
      if (result.ok) {
        toast.success(result.message);
        close();
      } else {
        setError(result.message);
      }
    });
  }

  return (
    <SettingsSection
      title="Password"
      description="Changing it signs you out on every other device."
      action={
        open ? null : (
          <Button size="sm" variant="secondary" onClick={() => setOpen(true)}>
            <KeyRound aria-hidden />
            Change password
          </Button>
        )
      }
    >
      {open ? (
        <form ref={formRef} onSubmit={submit} className="space-y-4 py-3">
          <div className="space-y-1.5">
            <Label htmlFor="s-current">Current password</Label>
            <Input
              id="s-current"
              name="current_password"
              type="password"
              autoComplete="current-password"
              required
              autoFocus
            />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="s-new">New password</Label>
              <div className="relative">
                <Input
                  id="s-new"
                  name="new_password"
                  type={show ? "text" : "password"}
                  autoComplete="new-password"
                  minLength={8}
                  required
                  aria-describedby="s-new-hint"
                  className="pr-10"
                />
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-sm"
                  className="absolute inset-y-0 right-0 my-auto"
                  aria-label={show ? "Hide password" : "Show password"}
                  onClick={() => setShow((value) => !value)}
                >
                  {show ? <EyeOff aria-hidden /> : <Eye aria-hidden />}
                </Button>
              </div>
              <p id="s-new-hint" className="text-xs text-muted-foreground">
                At least 8 characters. A number or symbol makes it harder to guess.
              </p>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="s-confirm">New password again</Label>
              <Input
                id="s-confirm"
                name="confirm"
                type={show ? "text" : "password"}
                autoComplete="new-password"
                required
              />
            </div>
          </div>
          {error ? (
            <p role="alert" className="text-xs text-destructive">
              {error}
            </p>
          ) : null}
          <div className="flex flex-wrap justify-end gap-2 border-t border-border pt-4">
            <Button type="button" variant="ghost" onClick={close} disabled={pending}>
              Cancel
            </Button>
            <Button type="submit" disabled={pending}>
              {pending ? "Changing…" : "Change password"}
            </Button>
          </div>
        </form>
      ) : (
        <DetailList>
          <DetailItem label="Password">Set. Only you know it.</DetailItem>
        </DetailList>
      )}
    </SettingsSection>
  );
}
