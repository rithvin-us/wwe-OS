"use client";

import { UploadCloud } from "@bop/icons";
import { useTheme } from "@bop/theme";
import { Sheet, SheetContent, SheetTitle } from "@bop/ui/components/sheet";
import { cn } from "@bop/ui/lib/utils";
import { Capacitor } from "@capacitor/core";
import { Haptics, ImpactStyle } from "@capacitor/haptics";
import { SplashScreen } from "@capacitor/splash-screen";
import { Style, StatusBar } from "@capacitor/status-bar";
import { usePathname } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";

import { AppHeader } from "@/components/app-header";
import { AppSidebar } from "@/components/app-sidebar";
import { RithuChatWidget } from "@/components/chatbot/rithu-chat-widget";
import { CommandPalette, OPEN_PALETTE_EVENT } from "@/components/command-palette";
import { MobileFabDock } from "@/components/mobile-fab-dock";
import { SessionRefresh } from "@/components/session-refresh";
import { LiveRefresh } from "@/components/live-refresh";

const SIDEBAR_HINT_SEEN_KEY = "wwe-os-sidebar-collapse-hint-seen";
const SIDEBAR_WIDTH_KEY = "wwe-os-sidebar-custom-width";
const MIN_SIDEBAR_WIDTH = 180;
const MAX_SIDEBAR_WIDTH = 480;
/** --layout-sidebar-width (16.5rem) in pixels, for keyboard resizing. */
const DEFAULT_SIDEBAR_WIDTH = 264;

/**
 * The platform shell: one sidebar, one header, one command palette.
 * Every routed page renders inside this frame — modules never build their own.
 */
export function AppShell({
  children,
  accountName,
}: {
  children: React.ReactNode;
  accountName: string | null;
}) {
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  // null = the design token width (--layout-sidebar-width); a number is the
  // operator's own width from dragging the handle.
  const [sidebarWidthPx, setSidebarWidthPx] = useState<number | null>(null);
  const [isResizingSidebar, setIsResizingSidebar] = useState(false);
  const [isDraggingOver, setIsDraggingOver] = useState(false);
  const pathname = usePathname();
  const { resolvedTheme } = useTheme();

  // Load saved sidebar width preference
  useEffect(() => {
    const saved = localStorage.getItem(SIDEBAR_WIDTH_KEY);
    if (saved) {
      const parsed = Number.parseInt(saved, 10);
      if (!Number.isNaN(parsed) && parsed >= MIN_SIDEBAR_WIDTH && parsed <= MAX_SIDEBAR_WIDTH) {
        // eslint-disable-next-line react-hooks/set-state-in-effect -- restores the saved sidebar width from localStorage on mount; browser-only, cannot run during SSR
        setSidebarWidthPx(parsed);
      }
    }
  }, []);

  // Handle drag-to-resize sidebar
  const handleMouseMove = useCallback(
    (e: MouseEvent) => {
      if (!isResizingSidebar) {
        return;
      }
      const newWidth = Math.max(MIN_SIDEBAR_WIDTH, Math.min(MAX_SIDEBAR_WIDTH, e.clientX));
      setSidebarWidthPx(newWidth);
      localStorage.setItem(SIDEBAR_WIDTH_KEY, String(newWidth));
    },
    [isResizingSidebar],
  );

  const handleMouseUp = useCallback(() => {
    setIsResizingSidebar(false);
  }, []);

  useEffect(() => {
    if (isResizingSidebar) {
      window.addEventListener("mousemove", handleMouseMove);
      window.addEventListener("mouseup", handleMouseUp);
      document.body.style.userSelect = "none";
      document.body.style.cursor = "col-resize";
    }
    return () => {
      window.removeEventListener("mousemove", handleMouseMove);
      window.removeEventListener("mouseup", handleMouseUp);
      document.body.style.userSelect = "";
      document.body.style.cursor = "";
    };
  }, [isResizingSidebar, handleMouseMove, handleMouseUp]);

  // First time the rail collapses to icon-only, explain what happened and
  // how to undo it — after that the user already knows, never show again.
  useEffect(() => {
    if (!sidebarCollapsed) {
      return;
    }
    if (window.localStorage.getItem(SIDEBAR_HINT_SEEN_KEY)) {
      return;
    }
    window.localStorage.setItem(SIDEBAR_HINT_SEEN_KEY, "1");
    toast.info("Sidebar collapsed to icons only", {
      description: "Press Ctrl/Cmd+B anytime to switch it back.",
    });
  }, [sidebarCollapsed]);

  // Match the Android status bar to the app's theme — no-ops in the browser.
  useEffect(() => {
    if (!Capacitor.isNativePlatform()) {
      return;
    }
    void StatusBar.setOverlaysWebView({ overlay: true });
    void StatusBar.setStyle({ style: resolvedTheme === "dark" ? Style.Dark : Style.Light });
  }, [resolvedTheme]);

  // Hide the splash only once the shell itself has painted, not on first
  // script execution — launchAutoHide is off in capacitor.config.ts so this
  // is the one place that decides the app is actually ready to show.
  useEffect(() => {
    if (!Capacitor.isNativePlatform()) {
      return;
    }
    void SplashScreen.hide();
  }, []);

  // Light tap feedback on every button — @bop/ui's Button always sets
  // data-slot="button", so this covers every button app-wide (submit,
  // check-in, approvals) without touching the shared component, which
  // other non-Capacitor apps in the monorepo also render.
  useEffect(() => {
    if (!Capacitor.isNativePlatform()) {
      return;
    }
    function onClick(event: MouseEvent) {
      const target = event.target as HTMLElement | null;
      if (target?.closest('[data-slot="button"]')) {
        void Haptics.impact({ style: ImpactStyle.Light });
      }
    }
    document.addEventListener("click", onClick);
    return () => document.removeEventListener("click", onClick);
  }, []);

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      // Toggle search palette with Alt+Space or Ctrl/Cmd+K
      const isCmdK = (event.key === "k" || event.key === "K") && (event.metaKey || event.ctrlKey);
      const isAltSpace =
        event.altKey && (event.code === "Space" || event.key === " " || event.key === "Spacebar");

      if (isCmdK || isAltSpace) {
        event.preventDefault();
        setPaletteOpen((open) => !open);
      }
      // Toggle sidebar with Ctrl+B
      if (event.key === "b" && (event.metaKey || event.ctrlKey)) {
        event.preventDefault();
        setSidebarCollapsed((c) => !c);
      }
    }

    // In-page search fields (the dashboard's hero search) open the one
    // command palette instead of rendering a second search surface.
    function onOpenPaletteRequest() {
      setPaletteOpen(true);
    }
    window.addEventListener(OPEN_PALETTE_EVENT, onOpenPaletteRequest);

    let dragCounter = 0;

    // A page's own upload area owns its drops: a bill dropped on the
    // Purchases dropzone must never be rerouted to the assistant.
    function isOverDropzone(e: DragEvent): boolean {
      return e.target instanceof Element && e.target.closest("[data-dropzone]") !== null;
    }

    function onDragEnter(e: DragEvent) {
      if (e.dataTransfer?.types?.includes("Files")) {
        e.preventDefault();
        dragCounter++;
        setIsDraggingOver(!isOverDropzone(e));
      }
    }

    function onDragOver(e: DragEvent) {
      if (e.dataTransfer?.types?.includes("Files")) {
        e.preventDefault();
        setIsDraggingOver(!isOverDropzone(e));
      }
    }

    function onDragLeave(e: DragEvent) {
      if (e.dataTransfer?.types?.includes("Files")) {
        e.preventDefault();
        dragCounter--;
        if (dragCounter <= 0) {
          dragCounter = 0;
          setIsDraggingOver(false);
        }
      }
    }

    function onDrop(e: DragEvent) {
      dragCounter = 0;
      setIsDraggingOver(false);
      if (isOverDropzone(e)) {
        return;
      }
      if (e.dataTransfer?.files && e.dataTransfer.files.length > 0) {
        e.preventDefault();

        const file = e.dataTransfer.files[0];
        const reader = new FileReader();

        reader.onload = (ev) => {
          const dataUrl = ev.target?.result as string;
          window.dispatchEvent(
            new CustomEvent("rithu:attach-file", {
              detail: {
                name: file.name,
                type: file.type || "application/octet-stream",
                size: file.size,
                dataUrl,
                // Attach only: the operator reviews and sends it themselves.
                autoSubmit: false,
              },
            }),
          );
        };
        reader.readAsDataURL(file);
      }
    }

    document.addEventListener("keydown", onKeyDown);
    window.addEventListener("dragenter", onDragEnter);
    window.addEventListener("dragover", onDragOver);
    window.addEventListener("dragleave", onDragLeave);
    window.addEventListener("drop", onDrop);

    return () => {
      document.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("dragenter", onDragEnter);
      window.removeEventListener("dragover", onDragOver);
      window.removeEventListener("dragleave", onDragLeave);
      window.removeEventListener("drop", onDrop);
      window.removeEventListener(OPEN_PALETTE_EVENT, onOpenPaletteRequest);
    };
  }, []);

  const sidebarWidth = sidebarCollapsed
    ? "4rem"
    : sidebarWidthPx === null
      ? "var(--layout-sidebar-width)"
      : `${sidebarWidthPx}px`;

  return (
    <div className="relative min-h-svh">
      {/* Global Drag & Drop Overlay Zone */}
      {isDraggingOver && (
        <div className="pointer-events-none fixed inset-0 z-(--z-modal) flex items-center justify-center bg-background/90 animate-in fade-in duration-(--duration-fast) ease-out-quart">
          <div className="mx-4 flex max-w-sm flex-col items-center gap-3 rounded-lg border-2 border-dashed border-primary bg-card px-8 py-10 text-center">
            <UploadCloud aria-hidden className="size-6 text-primary" />
            <h2 className="font-display text-lg font-medium text-foreground">
              Drop to attach to Rithu AI
            </h2>
            <p className="text-sm text-muted-foreground">
              The file is added to the assistant. Nothing is sent until you press send.
            </p>
          </div>
        </div>
      )}

      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-(--z-sticky) hidden border-r border-sidebar-border lg:block overflow-hidden",
          !isResizingSidebar && "transition-[width] duration-(--duration-base) ease-out-quart",
        )}
        style={{ width: sidebarWidth }}
      >
        <AppSidebar collapsed={sidebarCollapsed} />

        {/* Drag Handle to Resize Sidebar Width */}
        {!sidebarCollapsed && (
          <div
            role="separator"
            aria-label="Resize sidebar"
            aria-orientation="vertical"
            aria-valuemin={MIN_SIDEBAR_WIDTH}
            aria-valuemax={MAX_SIDEBAR_WIDTH}
            aria-valuenow={sidebarWidthPx ?? DEFAULT_SIDEBAR_WIDTH}
            tabIndex={0}
            onKeyDown={(e) => {
              if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") {
                return;
              }
              e.preventDefault();
              const step = e.key === "ArrowRight" ? 16 : -16;
              const next = Math.max(
                MIN_SIDEBAR_WIDTH,
                Math.min(MAX_SIDEBAR_WIDTH, (sidebarWidthPx ?? DEFAULT_SIDEBAR_WIDTH) + step),
              );
              setSidebarWidthPx(next);
              localStorage.setItem(SIDEBAR_WIDTH_KEY, String(next));
            }}
            onMouseDown={(e) => {
              e.preventDefault();
              setIsResizingSidebar(true);
            }}
            onDoubleClick={() => {
              setSidebarWidthPx(null);
              localStorage.removeItem(SIDEBAR_WIDTH_KEY);
            }}
            className={cn(
              "absolute top-0 right-0 bottom-0 z-(--z-dropdown) w-1 cursor-col-resize transition-colors duration-(--duration-fast)",
              "hover:bg-primary/40 focus-visible:w-1.5 focus-visible:bg-primary focus-visible:outline-none active:bg-primary/60",
              isResizingSidebar && "bg-primary/60",
            )}
            title="Drag or use the arrow keys to resize; double-click to reset"
          />
        )}
      </aside>

      <div
        className="flex min-h-svh flex-col transition-[padding-left] duration-(--duration-base) ease-out-quart"
        style={{ paddingLeft: undefined }}
      >
        {/* On lg screens, apply dynamic padding; below lg, no sidebar padding */}
        <style>{`
          @media (min-width: 1024px) {
            .shell-main-area { padding-left: ${sidebarWidth}; }
          }
        `}</style>
        <div className="shell-main-area flex min-h-svh flex-col">
          <AppHeader
            onOpenPalette={() => setPaletteOpen(true)}
            onOpenMobileNav={() => setMobileNavOpen(true)}
            onToggleSidebar={() => setSidebarCollapsed((c) => !c)}
            sidebarCollapsed={sidebarCollapsed}
            accountName={accountName}
          />
          <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 max-lg:pb-[calc(7rem+env(safe-area-inset-bottom))] md:px-6 lg:px-8">
            <div
              key={pathname}
              className="animate-in fade-in duration-(--duration-base) ease-out-quart"
            >
              {children}
            </div>
          </main>
        </div>
      </div>

      <Sheet open={mobileNavOpen} onOpenChange={setMobileNavOpen}>
        <SheetContent side="left" className="w-(--layout-sidebar-width) p-0">
          <SheetTitle className="sr-only">Navigation</SheetTitle>
          <AppSidebar onNavigate={() => setMobileNavOpen(false)} />
        </SheetContent>
      </Sheet>

      <CommandPalette open={paletteOpen} onOpenChange={setPaletteOpen} />
      <RithuChatWidget />
      <MobileFabDock />
      <SessionRefresh />
      <LiveRefresh />
    </div>
  );
}
