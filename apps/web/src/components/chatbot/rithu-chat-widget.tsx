"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  AtSign,
  Check,
  ChevronRight,
  Copy,
  FileText,
  Image as ImageIcon,
  Loader2,
  Mail,
  MessageSquare,
  Paperclip,
  Send,
  Settings2,
  Terminal,
  X,
} from "@bop/icons";

import { Button } from "@bop/ui/components/button";
import { Input } from "@bop/ui/components/input";
import { cn } from "@bop/ui/lib/utils";
import Link from "next/link";
import { toast } from "sonner";

import type { ChatMessage } from "@/app/api/ai/chatbot/route";

interface FileAttachment {
  name: string;
  type: string;
  size: number;
  dataUrl?: string;
}

interface CommandItem {
  key: string;
  label: string;
  desc: string;
  type: "slash" | "at";
}

const SLASH_COMMANDS: CommandItem[] = [
  {
    key: "/explain",
    label: "/explain",
    desc: "Explain uploaded file, diagram, or text query",
    type: "slash",
  },
  {
    key: "/summarize",
    label: "/summarize",
    desc: "Summarize contract, document or report",
    type: "slash",
  },
  {
    key: "/email",
    label: "/email",
    desc: "Draft professional vendor or internal email",
    type: "slash",
  },
  {
    key: "/docs",
    label: "/docs",
    desc: "Look up indexed company knowledge documents",
    type: "slash",
  },
  {
    key: "/stats",
    label: "/stats",
    desc: "Fetch live company revenue, expenses & stats",
    type: "slash",
  },
];

const AT_MENTIONS: CommandItem[] = [
  { key: "@file", label: "@file", desc: "Attach or reference uploaded document", type: "at" },
  {
    key: "@employee",
    label: "@employee",
    desc: "Query HR employee attendance or payroll",
    type: "at",
  },
  { key: "@invoice", label: "@invoice", desc: "Query finance & purchase bill details", type: "at" },
  { key: "@contract", label: "@contract", desc: "Search contract agreement terms", type: "at" },
];

function renderMarkdownText(text: string) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      return <strong key={i}>{part.slice(2, -2)}</strong>;
    }
    return part;
  });
}

const INITIAL_MESSAGES: ChatMessage[] = [
  {
    id: "init_1",
    sender: "rithu",
    text: "Ask about invoices, bills, payroll or documents.\n\nDrop a file anywhere on the screen to file it, type `/` for commands, or `@` to point at a record.",
    timestamp: "Just now",
  },
];

function handleSendEmail(to: string) {
  toast.success(`Email draft dispatched to ${to}!`);
}

export function RithuChatWidget() {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>(INITIAL_MESSAGES);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [attachedFile, setAttachedFile] = useState<FileAttachment | null>(null);
  const [showCommandMenu, setShowCommandMenu] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const triggerSendWithAttachment = useCallback(
    async (promptText: string, attachmentToUse?: FileAttachment | null) => {
      if (busy) {
        return;
      }

      const fileToAttach = attachmentToUse !== undefined ? attachmentToUse : attachedFile;
      const userMsg: ChatMessage = {
        id: `usr_${Date.now()}`,
        sender: "user",
        text: promptText,
        timestamp: new Date().toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit" }),
        fileAttachment: fileToAttach ? { ...fileToAttach } : undefined,
      };

      setMessages((prev) => [...prev, userMsg]);
      setInput("");
      setAttachedFile(null);
      setShowCommandMenu(false);
      setBusy(true);

      try {
        const history = messages.slice(-8).map((m) => ({
          sender: m.sender,
          text: m.text,
          fileAttachment: m.fileAttachment
            ? { name: m.fileAttachment.name, type: m.fileAttachment.type }
            : undefined,
        }));
        const res = await fetch("/api/ai/chatbot", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            prompt: promptText,
            fileAttachment: fileToAttach || undefined,
            history,
          }),
        });
        const data = (await res.json()) as ChatMessage & { error?: string };
        if (!res.ok) {
          toast.error(data.error || data.text || "Rithu AI request failed.");
          return;
        }
        data.timestamp = new Date().toLocaleTimeString("en-US", {
          hour: "2-digit",
          minute: "2-digit",
        });
        setMessages((prev) => [...prev, data]);
      } catch {
        toast.error("Could not reach Rithu AI service.");
      } finally {
        setBusy(false);
      }
    },
    [attachedFile, busy, messages],
  );

  useEffect(() => {
    function onAttachEvent(e: Event) {
      const customEv = e as CustomEvent<{
        name: string;
        type: string;
        size: number;
        dataUrl?: string;
        autoSubmit?: boolean;
      }>;
      if (customEv.detail) {
        setOpen(true);
        const fileInfo: FileAttachment = {
          name: customEv.detail.name,
          type: customEv.detail.type,
          size: customEv.detail.size,
          dataUrl: customEv.detail.dataUrl,
        };
        setAttachedFile(fileInfo);
        toast.success(`Attached "${fileInfo.name}" to Rithu AI!`);

        if (customEv.detail.autoSubmit) {
          void triggerSendWithAttachment(
            `I dropped "${fileInfo.name}". Please inspect this file, explain what it is, and extract key insights.`,
            fileInfo,
          );
        }
      }
    }
    window.addEventListener("rithu:attach-file", onAttachEvent);
    return () => window.removeEventListener("rithu:attach-file", onAttachEvent);
  }, [triggerSendWithAttachment]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  useEffect(() => {
    if (open && !busy) {
      inputRef.current?.focus();
    }
  }, [open, busy]);

  function handleInputChange(text: string) {
    setInput(text);
    if (text.startsWith("/") || text.includes("@")) {
      setShowCommandMenu(true);
    } else {
      setShowCommandMenu(false);
    }
  }

  function selectCommand(cmd: CommandItem) {
    if (cmd.type === "slash") {
      setInput(`${cmd.key} `);
    } else {
      setInput((prev) => {
        const lastAt = prev.lastIndexOf("@");
        if (lastAt !== -1) {
          return prev.slice(0, lastAt) + `${cmd.key} `;
        }
        return `${prev} ${cmd.key} `;
      });
    }
    setShowCommandMenu(false);
    inputRef.current?.focus();
  }

  async function handleSend() {
    const promptText = input.trim();
    if (!promptText && !attachedFile) {
      return;
    }

    const defaultPrompt = attachedFile
      ? `Inspect attached file "${attachedFile.name}" and explain what it is.`
      : promptText;

    await triggerSendWithAttachment(promptText || defaultPrompt, attachedFile);
  }

  function handleFileInputChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) {
      return;
    }

    const reader = new FileReader();
    reader.onload = (ev) => {
      const dataUrl = ev.target?.result as string;
      setAttachedFile({
        name: file.name,
        type: file.type || "application/octet-stream",
        size: file.size,
        dataUrl,
      });
      toast.success(`Attached "${file.name}"`);
      inputRef.current?.focus();
    };
    reader.readAsDataURL(file);
  }

  function handleCopyEmail(bodyText: string, id: string) {
    void navigator.clipboard.writeText(bodyText);
    setCopiedId(id);
    toast.success("Email text copied");
    setTimeout(() => setCopiedId(null), 2000);
  }

  const filteredSlashCommands = SLASH_COMMANDS.filter((c) =>
    c.key.toLowerCase().includes(input.toLowerCase()),
  );
  const filteredAtMentions = AT_MENTIONS.filter((c) =>
    c.key.toLowerCase().includes(input.slice(input.lastIndexOf("@")).toLowerCase()),
  );

  return (
    <>
      <input ref={fileInputRef} type="file" className="hidden" onChange={handleFileInputChange} />

      {/* Floating Action Trigger Button - Compact & Non-Intrusive */}
      <div className="fixed right-4 bottom-[calc(1.25rem+env(safe-area-inset-bottom))] z-(--z-sticky)">
        <button
          type="button"
          onClick={() => setOpen((prev) => !prev)}
          className={cn(
            "flex size-11 items-center justify-center rounded-full bg-primary text-primary-foreground shadow-md transition-colors duration-(--duration-fast) ease-out-quart hover:bg-primary/90 focus-visible:ring-[3px] focus-visible:ring-ring focus-visible:outline-none",
          )}
          title="Rithu assistant"
          aria-label={open ? "Close the assistant" : "Open the assistant"}
        >
          {open ? <X className="size-5" /> : <MessageSquare className="size-5" />}
        </button>
      </div>

      {/* Floating chat window */}
      {open && (
        <div className="fixed right-5 bottom-[calc(5rem+env(safe-area-inset-bottom))] z-(--z-modal) flex h-[520px] max-h-[calc(100svh-7rem)] w-[360px] max-w-[calc(100vw-2rem)] flex-col rounded-xl border border-border bg-card shadow-lg animate-in slide-in-from-bottom-4 duration-(--duration-base) ease-out-quart overflow-hidden">
          {/* Header */}
          <div className="flex items-center justify-between border-b border-border px-4 py-3">
            <div>
              <h3 className="text-sm font-medium text-foreground">Rithu</h3>
              <p className="text-xs text-muted-foreground">Answers from your records</p>
            </div>
            <div className="flex items-center gap-1">
              <Button asChild size="icon-xs" variant="ghost" title="Assistant settings">
                <Link
                  href="/chatbot"
                  aria-label="Assistant settings"
                  onClick={() => setOpen(false)}
                >
                  <Settings2 className="size-3.5" />
                </Link>
              </Button>
              <Button
                size="icon-xs"
                variant="ghost"
                onClick={() => setOpen(false)}
                aria-label="Close the assistant"
              >
                <X className="size-3.5" />
              </Button>
            </div>
          </div>

          {/* Messages Thread */}
          <div className="flex-1 space-y-4 overflow-y-auto p-4 text-sm">
            {messages.map((msg) => (
              <div
                key={msg.id}
                className={cn(
                  "flex flex-col gap-1.5",
                  msg.sender === "user" ? "items-end" : "items-start",
                )}
              >
                <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                  <span>{msg.sender === "user" ? "You" : "Rithu"}</span>
                  <span className="font-mono tabular-nums">{msg.timestamp}</span>
                </div>

                {/* User Attachment Badge in Thread */}
                {msg.fileAttachment && (
                  <div className="flex items-center gap-2 rounded-lg border border-border bg-muted px-3 py-1.5 text-xs text-foreground max-w-[85%]">
                    {msg.fileAttachment.type.startsWith("image/") ? (
                      <ImageIcon className="size-3.5 text-muted-foreground shrink-0" />
                    ) : (
                      <FileText className="size-3.5 text-muted-foreground shrink-0" />
                    )}
                    <span className="truncate">{msg.fileAttachment.name}</span>
                    <span className="text-xs text-muted-foreground shrink-0 font-mono tabular-nums">
                      ({(msg.fileAttachment.size / 1024).toFixed(0)}KB)
                    </span>
                  </div>
                )}

                <div
                  className={cn(
                    "max-w-[88%] text-sm leading-relaxed",
                    msg.sender === "user"
                      ? "rounded-lg bg-muted px-3 py-2 text-foreground"
                      : "text-foreground",
                  )}
                >
                  <p className="whitespace-pre-wrap">{renderMarkdownText(msg.text)}</p>
                </div>

                {/* Email Draft Card */}
                {msg.emailDraft && (
                  <div className="mt-1 w-full space-y-2 rounded-lg border border-border bg-card p-3 text-xs">
                    <div className="flex items-center gap-1.5 border-b border-border pb-2 text-sm font-medium text-foreground">
                      <Mail className="size-4 text-muted-foreground" />
                      <span>Email draft</span>
                    </div>

                    <div className="space-y-0.5 text-xs">
                      <p>
                        <span className="text-muted-foreground">To:</span> {msg.emailDraft.to}
                      </p>
                      <p>
                        <span className="text-muted-foreground">Subject:</span>{" "}
                        {msg.emailDraft.subject}
                      </p>
                    </div>

                    <div className="rounded-md border border-border bg-muted/50 p-2 text-xs leading-relaxed text-foreground max-h-32 overflow-y-auto whitespace-pre-wrap">
                      {msg.emailDraft.body}
                    </div>

                    <div className="flex items-center justify-end gap-2 pt-1">
                      <Button
                        size="sm"
                        variant="outline"
                        className="h-7 gap-1 px-2 text-xs"
                        onClick={() => handleCopyEmail(msg.emailDraft?.body ?? "", msg.id)}
                      >
                        {copiedId === msg.id ? (
                          <Check className="size-3" />
                        ) : (
                          <Copy className="size-3" />
                        )}
                        {copiedId === msg.id ? "Copied" : "Copy"}
                      </Button>
                      <Button
                        size="sm"
                        className="h-7 gap-1 px-2 text-xs"
                        onClick={() => handleSendEmail(msg.emailDraft?.to ?? "")}
                      >
                        <Send className="size-3" />
                        Send
                      </Button>
                    </div>
                  </div>
                )}

                {/* Related Documents Card */}
                {msg.relatedDocs && (
                  <div className="mt-1 w-full space-y-1 rounded-lg border border-border bg-card p-2 text-xs">
                    <p className="px-1.5 pb-1 text-xs text-muted-foreground">Related documents</p>

                    <div className="space-y-1">
                      {msg.relatedDocs.map((doc) => (
                        <Link
                          key={doc.title}
                          href={doc.path}
                          onClick={() => setOpen(false)}
                          className="group flex items-center gap-2 rounded-md px-1.5 py-1.5 text-sm transition-colors hover:bg-accent"
                        >
                          <FileText className="size-4 shrink-0 text-muted-foreground" />
                          <span className="min-w-0 flex-1 truncate text-foreground">
                            {doc.title}
                          </span>
                          <ChevronRight className="size-4 shrink-0 text-muted-foreground group-hover:text-foreground" />
                        </Link>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ))}

            {busy && (
              <div className="flex items-center gap-2 text-xs text-muted-foreground">
                <Loader2 className="size-4 animate-spin" />
                <span>Thinking</span>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Autocomplete Menu Popover for / and @ */}
          {showCommandMenu && (
            <div className="mx-3 mb-1 rounded-lg border border-border bg-popover p-1 shadow-md animate-in slide-in-from-bottom-2 duration-(--duration-fast) ease-out-quart">
              <p className="px-2 pt-1 pb-1.5 text-xs text-muted-foreground">
                Commands and mentions
              </p>
              <div className="max-h-40 overflow-y-auto space-y-0.5">
                {filteredSlashCommands.map((cmd) => (
                  <button
                    key={cmd.key}
                    type="button"
                    onClick={() => selectCommand(cmd)}
                    className="w-full flex items-center justify-between rounded-md px-2 py-1.5 text-left text-xs transition-colors hover:bg-accent"
                  >
                    <div className="flex items-center gap-1.5">
                      <Terminal className="size-3.5 text-muted-foreground shrink-0" />
                      <span className="font-mono text-foreground">{cmd.key}</span>
                    </div>
                    <span className="text-xs text-muted-foreground truncate max-w-44">
                      {cmd.desc}
                    </span>
                  </button>
                ))}
                {filteredAtMentions.map((cmd) => (
                  <button
                    key={cmd.key}
                    type="button"
                    onClick={() => selectCommand(cmd)}
                    className="w-full flex items-center justify-between rounded-md px-2 py-1.5 text-left text-xs transition-colors hover:bg-accent"
                  >
                    <div className="flex items-center gap-1.5">
                      <AtSign className="size-3.5 text-muted-foreground shrink-0" />
                      <span className="font-mono text-foreground">{cmd.key}</span>
                    </div>
                    <span className="text-xs text-muted-foreground truncate max-w-44">
                      {cmd.desc}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Attached File Bar Preview */}
          {attachedFile && (
            <div className="mx-3 mb-1 flex items-center justify-between rounded-md border border-border bg-muted px-2.5 py-1.5 text-xs text-foreground">
              <div className="flex items-center gap-2 min-w-0">
                <Paperclip className="size-3.5 text-muted-foreground shrink-0" />
                <span className="truncate">{attachedFile.name}</span>
                <span className="text-xs text-muted-foreground shrink-0 font-mono tabular-nums">
                  ({(attachedFile.size / 1024).toFixed(0)}KB)
                </span>
              </div>
              <button
                type="button"
                onClick={() => setAttachedFile(null)}
                aria-label="Remove attachment"
                className="text-muted-foreground hover:text-foreground shrink-0 ml-1"
              >
                <X className="size-3.5" />
              </button>
            </div>
          )}

          {/* Input Bar */}
          <div className="border-t border-border p-2.5 bg-card">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void handleSend();
              }}
              className="flex items-center gap-1.5"
            >
              <Button
                type="button"
                size="icon-xs"
                variant="ghost"
                onClick={() => fileInputRef.current?.click()}
                title="Attach file"
                aria-label="Attach file"
                className="shrink-0 text-muted-foreground hover:text-foreground"
              >
                <Paperclip className="size-3.5" />
              </Button>
              <Input
                ref={inputRef}
                value={input}
                onChange={(e) => handleInputChange(e.target.value)}
                placeholder="Ask Rithu, or type / for commands"
                className="h-9 flex-1 text-sm"
                disabled={busy}
                autoFocus
              />
              <Button
                type="submit"
                size="icon-xs"
                disabled={(!input.trim() && !attachedFile) || busy}
                aria-label="Send"
                className="size-9 shrink-0"
              >
                <ArrowUp className="size-4" />
              </Button>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
