import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  IconDeviceDesktop,
  IconInbox,
  IconLayoutDashboard,
  IconMessages,
  IconMoon,
  IconSearch,
  IconSettings,
  IconSun,
} from "@tabler/icons-react";
import { AlertTriangle, Check, ClipboardPaste, Copy, Download, Menu, RefreshCw, Sparkles, X } from "lucide-react";
import type { AnalysisResponse, HealthResponse, PresetItem } from "./types/api";
import {
  analyzeText,
  analyzeUpload,
  clearHistory,
  getDefaultApiBaseUrl,
  getHealth,
  getHistory,
  getHistoryItem,
  getPresets,
  getSavedApiBaseUrl,
  setApiBaseUrl,
} from "./lib/api";
import { extractClipboardPayload, readSystemClipboard } from "./lib/clipboard";
import {
  Sidebar,
  SidebarFooter,
  SidebarHeader,
  SidebarItem,
  SidebarNav,
  SidebarSection,
  SidebarToggle,
  useSidebar,
} from "@/components/ui/sidebar";
import { OverviewTab } from "./components/OverviewTab";
import { InspectorTab } from "./components/InspectorTab";
import { GroupChatTab } from "./components/GroupChatTab";
import { RecentChecksTab } from "./components/RecentChecksTab";
import { cn } from "@/lib/utils";

type AppView = "overview" | "inspector" | "chat" | "history";

function CountBadge({ children }: { children: React.ReactNode }) {
  return (
    <span className="rounded-md bg-[color-mix(in_srgb,var(--foreground)_7%,transparent)] px-1.5 py-0.5 text-[10.5px] font-medium leading-none text-[var(--muted-foreground)] tabular-nums">
      {children}
    </span>
  );
}

function BrandMark() {
  const { collapsed } = useSidebar();
  return (
    <div className="flex min-w-0 items-center gap-2.5">
      <div className="flex size-6 shrink-0 items-center justify-center rounded-[7px] bg-[var(--color-brand)] text-[11px] font-bold tracking-tight text-[var(--color-brand-foreground)]">
        IQ
      </div>
      {!collapsed && (
        <span className="truncate text-[13.5px] font-semibold leading-none tracking-tight text-[var(--foreground)]">
          WhatsApp IQ
        </span>
      )}
    </div>
  );
}

function ProtectionFooter({ health }: { health: HealthResponse | null }) {
  const { collapsed } = useSidebar();
  const online = Boolean(health);
  return (
    <>
      <span
        title={online ? "Protection active" : "Backend offline"}
        className={cn(
          "size-2.5 shrink-0 rounded-full",
          online
            ? "bg-emerald-500 shadow-[0_0_0_3px_rgba(16,185,129,0.16)]"
            : "bg-rose-500 shadow-[0_0_0_3px_rgba(244,63,94,0.16)]"
        )}
      />
      {!collapsed && (
        <div className="min-w-0 flex-1">
          <div className="truncate text-[12px] font-medium leading-tight text-[var(--foreground)]">
            {online ? "Protection Active" : "Backend Offline"}
          </div>
          <div className="truncate text-[11px] leading-tight text-[var(--muted-foreground)]">
            {health
              ? `${health.cuda_available ? "RTX CUDA" : "CPU"} · ${
                  health.gemini_configured ? "Gemini On" : "Offline Mode"
                }`
              : "Start backend on :8000"}
          </div>
        </div>
      )}
    </>
  );
}

const VIEW_TITLES: Record<AppView, { title: string; subtitle: string }> = {
  overview: { title: "Overview", subtitle: "Protection status & recent activity" },
  inspector: { title: "Check Message", subtitle: "Paste text, screenshots, voice notes, videos, or PDFs" },
  chat: { title: "Group Chat Scan", subtitle: "Audit exported WhatsApp chats privately" },
  history: { title: "Recent Checks", subtitle: "Synced live with your WhatsApp Sidekick" },
};

export default function App() {
  const urlParams = useMemo(() => new URLSearchParams(window.location.search), []);
  const inspectIdParam = urlParams.get("inspect");

  const [activeView, setActiveView] = useState<AppView>(inspectIdParam ? "inspector" : "overview");
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [sidekickModalOpen, setSidekickModalOpen] = useState(false);
  const [copiedUrl, setCopiedUrl] = useState(false);
  const [urlDraft, setUrlDraft] = useState(() => getSavedApiBaseUrl());

  const sidekickDownloadUrl =
    (import.meta.env.VITE_SIDEKICK_DOWNLOAD_URL || "").trim() ||
    "https://github.com/Naseerk-786/whatsapp-iq/releases/latest";

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [presets, setPresets] = useState<PresetItem[]>([]);
  const [history, setHistory] = useState<AnalysisResponse[]>([]);
  const [selectedResult, setSelectedResult] = useState<AnalysisResponse | null>(null);
  const [pendingInspectText, setPendingInspectText] = useState<string | null>(null);
  const [pendingInspectFile, setPendingInspectFile] = useState<File | null>(null);
  const [liveSyncNotice, setLiveSyncNotice] = useState(false);
  const [quickPasteBusy, setQuickPasteBusy] = useState(false);

  const lastTopHistoryIdRef = useRef<string | null>(null);
  const syncTimerRef = useRef<number | null>(null);

  // Default to obsidian matte dark mode matching the Wensity aesthetic
  const [dark, setDark] = useState<boolean>(() => {
    try {
      const saved = localStorage.getItem("whatsapp_iq_theme_v3");
      if (saved) return saved === "dark";
      return true;
    } catch {
      return true;
    }
  });

  useEffect(() => {
    const root = document.documentElement;
    if (dark) {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
    try {
      localStorage.setItem("whatsapp_iq_theme_v3", dark ? "dark" : "light");
    } catch {
      // ignore
    }
  }, [dark]);

  const loadBootstrap = useCallback(async () => {
    try {
      const [h, p, hist] = await Promise.all([
        getHealth(),
        getPresets(),
        getHistory(20).catch(() => [] as AnalysisResponse[]),
      ]);
      setHealth(h);
      setPresets(p);
      setHistory(hist);
      setHealthError(null);
      if (hist.length > 0) {
        lastTopHistoryIdRef.current = hist[0].request_id;
        if (!inspectIdParam) {
          setSelectedResult((prev) => prev ?? hist[0]);
        }
      }
    } catch (err) {
      setHealth(null);
      setHealthError(err instanceof Error ? err.message : "Backend unreachable");
    }
  }, [inspectIdParam]);

  useEffect(() => {
    void loadBootstrap();
  }, [loadBootstrap]);

  useEffect(() => {
    if (!inspectIdParam) return;
    getHistoryItem(inspectIdParam)
      .then((item) => {
        setSelectedResult(item);
        setActiveView("inspector");
      })
      .catch(() => {});
  }, [inspectIdParam]);

  // Live auto-sync every 3s (catches screenshots/pastes from the Windows Sidekick overlay!)
  useEffect(() => {
    const timer = window.setInterval(() => {
      getHistory(20)
        .then((hist) => {
          setHistory(hist);
          const top = hist[0];
          if (top && top.request_id !== lastTopHistoryIdRef.current) {
            lastTopHistoryIdRef.current = top.request_id;
            setSelectedResult(top);
            setActiveView("inspector");
            setLiveSyncNotice(true);
            if (syncTimerRef.current) window.clearTimeout(syncTimerRef.current);
            syncTimerRef.current = window.setTimeout(() => setLiveSyncNotice(false), 6000);
          }
        })
        .catch(() => {});
    }, 3000);
    return () => {
      window.clearInterval(timer);
      if (syncTimerRef.current) window.clearTimeout(syncTimerRef.current);
    };
  }, []);

  const pushResult = useCallback((res: AnalysisResponse) => {
    lastTopHistoryIdRef.current = res.request_id;
    setSelectedResult(res);
    setActiveView("inspector");
    setLiveSyncNotice(false);
    setHistory((prev) => [res, ...prev.filter((i) => i.request_id !== res.request_id)].slice(0, 25));
  }, []);

  const handleClearHistory = useCallback(async () => {
    try {
      await clearHistory();
    } catch {
      // clear locally even if backend is reloading
    }
    lastTopHistoryIdRef.current = null;
    setHistory([]);
    setSelectedResult(null);
    setLiveSyncNotice(false);
  }, []);

  // Global Ctrl+V screenshot priority handler across the whole app
  useEffect(() => {
    const onGlobalPaste = (e: ClipboardEvent) => {
      const payload = extractClipboardPayload(e);
      if (!payload) return;
      const target = e.target as HTMLElement | null;
      const inEditable =
        target &&
        (target.tagName === "TEXTAREA" || target.tagName === "INPUT" || target.isContentEditable);

      if (payload.kind === "image") {
        e.preventDefault();
        setPendingInspectFile(payload.file);
        setActiveView("inspector");
      } else if (!inEditable) {
        e.preventDefault();
        setPendingInspectText(payload.text);
        setActiveView("inspector");
      }
    };
    window.addEventListener("paste", onGlobalPaste);
    return () => window.removeEventListener("paste", onGlobalPaste);
  }, []);

  const handleHeaderPaste = async () => {
    setQuickPasteBusy(true);
    try {
      const payload = await readSystemClipboard();
      if (!payload) {
        setActiveView("inspector");
        return;
      }
      if (payload.kind === "image") {
        const res = await analyzeUpload(payload.file, { run_factcheck: true });
        pushResult(res);
      } else {
        const res = await analyzeText({ text: payload.text, run_factcheck: true });
        pushResult(res);
      }
    } catch {
      setActiveView("inspector");
    } finally {
      setQuickPasteBusy(false);
    }
  };

  const navItems: Array<{ id: AppView; label: string; icon: React.ReactNode; badge?: number }> = [
    {
      id: "overview",
      label: "Overview",
      icon: <IconLayoutDashboard className="size-[18px]" stroke={1.75} />,
    },
    {
      id: "inspector",
      label: "Check Message",
      icon: <IconSearch className="size-[18px]" stroke={1.75} />,
    },
    {
      id: "chat",
      label: "Group Chat Scan",
      icon: <IconMessages className="size-[18px]" stroke={1.75} />,
    },
    {
      id: "history",
      label: "Recent Checks",
      icon: <IconInbox className="size-[18px]" stroke={1.75} />,
      badge: history.length > 0 ? history.length : undefined,
    },
  ];

  const renderSidebarBody = (onNavigate?: () => void) => (
    <>
      <SidebarHeader>
        <BrandMark />
        <SidebarToggle className="ml-auto" />
      </SidebarHeader>
      <SidebarNav>
        <SidebarSection label="Workspace">
          {navItems.map((item) => (
            <SidebarItem
              key={item.id}
              icon={item.icon}
              active={activeView === item.id}
              badge={item.badge !== undefined ? <CountBadge>{item.badge}</CountBadge> : undefined}
              onClick={() => {
                setActiveView(item.id);
                onNavigate?.();
              }}
            >
              {item.label}
            </SidebarItem>
          ))}
        </SidebarSection>

        <SidebarSection label="Preferences">
          <SidebarItem
            icon={
              dark ? (
                <IconSun className="size-[18px]" stroke={1.75} />
              ) : (
                <IconMoon className="size-[18px]" stroke={1.75} />
              )
            }
            onClick={() => setDark((d) => !d)}
          >
            {dark ? "Light Mode" : "Dark Mode"}
          </SidebarItem>
          <SidebarItem
            icon={<IconDeviceDesktop className="size-[18px]" stroke={1.75} />}
            onClick={() => {
              setCopiedUrl(false);
              setSidekickModalOpen(true);
              onNavigate?.();
            }}
          >
            Windows Sidekick
          </SidebarItem>
          <SidebarItem
            icon={<IconSettings className="size-[18px]" stroke={1.75} />}
            onClick={() => {
              setUrlDraft(getSavedApiBaseUrl());
              setSettingsOpen(true);
              onNavigate?.();
            }}
          >
            Connection
          </SidebarItem>
        </SidebarSection>
      </SidebarNav>
      <SidebarFooter>
        <ProtectionFooter health={health} />
      </SidebarFooter>
    </>
  );

  const currentMeta = VIEW_TITLES[activeView];

  return (
    <div className="flex h-screen w-full overflow-hidden bg-[var(--canvas)] text-[var(--foreground)]">
      {/* Desktop Collapsible Wensity Sidebar */}
      <div className="hidden h-full md:block">
        <Sidebar variant="collapsible" width={242} collapsedWidth={62} aria-label="Main navigation">
          {renderSidebarBody()}
        </Sidebar>
      </div>

      {/* Mobile Drawer Overlay */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <div
            className="fixed inset-0 bg-black/35 backdrop-blur-[1px]"
            onClick={() => setMobileNavOpen(false)}
          />
          <div className="relative z-10 h-full">
            <Sidebar variant="default" width={248} aria-label="Mobile navigation">
              {renderSidebarBody(() => setMobileNavOpen(false))}
            </Sidebar>
          </div>
        </div>
      )}

      {/* Main Content Column */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        {/* Quiet Minimal Top Bar */}
        <header className="flex h-[54px] shrink-0 items-center justify-between gap-3 border-b border-[var(--border)] bg-[var(--background)]/85 px-4 backdrop-blur-md sm:px-7">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileNavOpen(true)}
              aria-label="Open menu"
              className="rounded-lg p-1.5 text-[var(--muted-foreground)] hover:bg-[var(--muted)] hover:text-[var(--foreground)] md:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <h2 className="truncate text-[14px] font-semibold leading-none text-[var(--foreground)]">
                {currentMeta.title}
              </h2>
              <p className="mt-1 hidden truncate text-[11.5px] leading-none text-[var(--muted-foreground)] sm:block">
                {currentMeta.subtitle}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            {liveSyncNotice && (
              <span className="hidden items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-[11px] font-medium text-emerald-700 sm:inline-flex dark:border-emerald-800/60 dark:bg-emerald-950/50 dark:text-emerald-300">
                <Sparkles className="h-3 w-3" />
                Synced from Sidekick
              </span>
            )}

            <button
              type="button"
              disabled={quickPasteBusy}
              onClick={() => void handleHeaderPaste()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--background)] px-3 py-1.5 text-xs font-medium text-[var(--foreground)] transition hover:bg-[var(--muted)] disabled:opacity-50"
            >
              <ClipboardPaste className="h-3.5 w-3.5 text-[var(--muted-foreground)]" />
              <span>{quickPasteBusy ? "Checking…" : "Paste Check"}</span>
            </button>

            <button
              type="button"
              onClick={() => void loadBootstrap()}
              title={health ? "Connected to local WhatsApp IQ engine" : healthError || "Offline"}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11.5px] font-medium transition",
                health
                  ? "border-[var(--border)] bg-[var(--background)] text-[var(--foreground)] hover:bg-[var(--muted)]"
                  : "border-rose-300 bg-rose-50 text-rose-700 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-300"
              )}
            >
              <span
                className={cn(
                  "h-1.5 w-1.5 rounded-full",
                  health ? "bg-emerald-500" : "bg-rose-500"
                )}
              />
              <span className="hidden sm:inline">{health ? "Protected" : "Offline"}</span>
            </button>
          </div>
        </header>

        {/* Scrollable Calm Canvas */}
        <main className="min-h-0 flex-1 overflow-y-auto px-4 py-6 sm:px-8 sm:py-8">
          <div className="mx-auto max-w-5xl">
            {healthError && (
              <div className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50/80 px-4 py-3 text-xs text-amber-900 dark:border-amber-800/60 dark:bg-amber-950/35 dark:text-amber-200">
                <div className="flex items-center gap-2">
                  <AlertTriangle className="h-4 w-4 flex-shrink-0" />
                  <span>
                    Backend API is currently unreachable ({healthError}). Run{" "}
                    <code className="rounded bg-amber-100 px-1.5 py-0.5 font-mono dark:bg-amber-900/50">
                      RUN_WHATSAPP_IQ.bat
                    </code>{" "}
                    to start the local service.
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => void loadBootstrap()}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-amber-700 px-3 py-1.5 font-semibold text-white hover:bg-amber-800"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  Retry
                </button>
              </div>
            )}

            {activeView === "overview" && (
              <OverviewTab
                health={health}
                history={history}
                presets={presets}
                onGoInspector={() => setActiveView("inspector")}
                onGoChat={() => setActiveView("chat")}
                onGoHistory={() => setActiveView("history")}
                onPasteClipboard={() => void handleHeaderPaste()}
                onQuickCheckText={(txt) => {
                  setPendingInspectText(txt);
                  setActiveView("inspector");
                }}
                onQuickCheckFile={(f) => {
                  setPendingInspectFile(f);
                  setActiveView("inspector");
                }}
                onSelectHistoryItem={(item) => {
                  setSelectedResult(item);
                  setActiveView("inspector");
                }}
                onRunPreset={(preset) => {
                  setPendingInspectText(preset.text);
                  setActiveView("inspector");
                }}
              />
            )}

            {activeView === "inspector" && (
              <InspectorTab
                presets={presets}
                externalResult={selectedResult}
                externalInspectText={pendingInspectText}
                externalInspectFile={pendingInspectFile}
                onExternalInspectConsumed={() => {
                  setPendingInspectText(null);
                  setPendingInspectFile(null);
                }}
                liveSynced={liveSyncNotice}
                onClearResult={() => setSelectedResult(null)}
                onAnalysisComplete={pushResult}
              />
            )}

            {activeView === "chat" && (
              <GroupChatTab
                onInspectMessage={(msgText) => {
                  setPendingInspectText(msgText);
                  setActiveView("inspector");
                }}
              />
            )}

            {activeView === "history" && (
              <RecentChecksTab
                history={history}
                onSelect={(item) => {
                  setSelectedResult(item);
                  setActiveView("inspector");
                }}
                onClearAll={() => void handleClearHistory()}
                onGoInspector={() => setActiveView("inspector")}
              />
            )}
          </div>
        </main>
      </div>

      {/* Clean Windows Sidekick Modal */}
      {sidekickModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4 backdrop-blur-[1px]">
          <div className="w-full max-w-md rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5 shadow-2xl">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-[var(--foreground)]">Windows Floating Sidekick</h3>
              <button
                type="button"
                onClick={() => setSidekickModalOpen(false)}
                className="rounded-lg p-1 text-[var(--muted-foreground)] hover:bg-[var(--muted)]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <p className="mt-1.5 text-xs leading-relaxed text-[var(--muted-foreground)]">
              Run the floating Snap, Paste, and WhatsApp IQ sidebar above WhatsApp Desktop or WhatsApp Web on any Windows PC without installing Python or API keys.
            </p>
            <div className="mt-3.5 rounded-xl border border-[var(--border)] bg-[var(--background)] p-3">
              <div className="text-[11px] font-medium text-[var(--muted-foreground)]">Active Backend URL</div>
              <div className="mt-1 flex items-center justify-between gap-2">
                <code className="truncate font-mono text-xs text-[var(--foreground)]">
                  {getSavedApiBaseUrl() || getDefaultApiBaseUrl() || window.location.origin}
                </code>
                <button
                  type="button"
                  onClick={() => {
                    const active = getSavedApiBaseUrl() || getDefaultApiBaseUrl() || window.location.origin;
                    void navigator.clipboard?.writeText(active);
                    setCopiedUrl(true);
                    window.setTimeout(() => setCopiedUrl(false), 1800);
                  }}
                  className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-[var(--border)] px-2 py-1 text-[11px] font-medium text-[var(--foreground)] hover:bg-[var(--muted)]"
                >
                  {copiedUrl ? <Check className="h-3.5 w-3.5 text-emerald-500" /> : <Copy className="h-3.5 w-3.5" />}
                  {copiedUrl ? "Copied" : "Copy"}
                </button>
              </div>
            </div>
            <div className="mt-4 flex items-center justify-between gap-2">
              <span className="text-[11px] text-[var(--muted-foreground)]">
                Tray menu -&gt; Configure Server URL
              </span>
              <a
                href={sidekickDownloadUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 rounded-xl bg-[var(--primary)] px-4 py-2 text-xs font-semibold text-[var(--primary-foreground)] transition hover:opacity-90"
              >
                <Download className="h-3.5 w-3.5" />
                Download .exe
              </a>
            </div>
          </div>
        </div>
      )}

      {/* Clean Connection Settings Modal */}
      {settingsOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/35 p-4 backdrop-blur-[1px]">
          <div className="w-full max-w-md rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5 shadow-2xl">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-[var(--foreground)]">Backend Connection</h3>
              <button
                type="button"
                onClick={() => setSettingsOpen(false)}
                className="rounded-lg p-1 text-[var(--muted-foreground)] hover:bg-[var(--muted)]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <p className="mt-1.5 text-xs leading-relaxed text-[var(--muted-foreground)]">
              Leave blank to use the default backend ({getDefaultApiBaseUrl() || "same origin"}). Paste another URL to switch servers.
            </p>
            <input
              type="url"
              value={urlDraft}
              onChange={(e) => setUrlDraft(e.target.value)}
              placeholder={getDefaultApiBaseUrl() || "http://127.0.0.1:8000"}
              className="mt-3 w-full rounded-xl border border-[var(--border)] bg-[var(--background)] px-3 py-2 font-mono text-xs text-[var(--foreground)] outline-none focus:border-teal-500"
            />
            <div className="mt-4 flex items-center justify-between">
              <button
                type="button"
                onClick={() => {
                  setUrlDraft("");
                  setApiBaseUrl("");
                  setSettingsOpen(false);
                  void loadBootstrap();
                }}
                className="text-xs font-medium text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
              >
                Reset default
              </button>
              <button
                type="button"
                onClick={() => {
                  setApiBaseUrl(urlDraft);
                  setSettingsOpen(false);
                  void loadBootstrap();
                }}
                className="rounded-xl bg-[var(--primary)] px-4 py-2 text-xs font-semibold text-[var(--primary-foreground)] transition hover:opacity-90"
              >
                Save &amp; reconnect
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
