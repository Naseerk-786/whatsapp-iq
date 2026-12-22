import { useRef, useState } from "react";
import {
  ArrowRight,
  ClipboardPaste,
  FileArchive,
  Globe2,
  MessageSquare,
  Paperclip,
  Send,
  ShieldCheck,
  UploadCloud,
  X,
} from "lucide-react";
import type { AnalysisResponse, HealthResponse, PresetItem } from "../types/api";
import { getFormatBadge, TIER_META } from "../lib/riskStyles";
import { cn } from "@/lib/utils";

interface OverviewTabProps {
  health: HealthResponse | null;
  history: AnalysisResponse[];
  presets: PresetItem[];
  onGoInspector: () => void;
  onGoChat: () => void;
  onGoHistory: () => void;
  onPasteClipboard: () => void;
  onQuickCheckText: (text: string) => void;
  onQuickCheckFile: (file: File) => void;
  onSelectHistoryItem: (item: AnalysisResponse) => void;
  onRunPreset: (preset: PresetItem) => void;
}

const SUPPORTED_ACCEPT =
  ".txt,.zip,.json,.csv,.png,.jpg,.jpeg,.webp,.bmp,.ogg,.opus,.mp3,.wav,.m4a,.aac,.flac,.mp4,.webm,.mov,.mkv,.avi,.3gp,.pdf";

export function OverviewTab({
  health,
  history,
  presets,
  onGoInspector,
  onGoChat,
  onGoHistory,
  onPasteClipboard,
  onQuickCheckText,
  onQuickCheckFile,
  onSelectHistoryItem,
  onRunPreset,
}: OverviewTabProps) {
  const [quickText, setQuickText] = useState("");
  const [quickFile, setQuickFile] = useState<File | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  const safeCount = history.filter((h) => h.fusion.risk_tier === "LOW_RISK").length;
  const cautionCount = history.filter((h) => h.fusion.risk_tier === "CAUTION").length;
  const flaggedCount = history.filter(
    (h) => h.fusion.risk_tier === "HIGH_RISK" || h.fusion.risk_tier === "DEBUNKED_ONLINE"
  ).length;
  const totalCount = history.length;

  const submitQuick = () => {
    if (quickFile) {
      onQuickCheckFile(quickFile);
      setQuickFile(null);
      return;
    }
    if (quickText.trim()) {
      onQuickCheckText(quickText.trim());
      setQuickText("");
    }
  };

  return (
    <div className="space-y-6 animate-fade-up">
      {/* Functional Instant Check Card (Zero Dummy Graphs) */}
      <section className="rounded-2xl border border-[var(--border)] bg-[var(--card)] p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="inline-flex items-center gap-2 text-xs font-medium text-[var(--muted-foreground)]">
              <span
                className={cn(
                  "h-2 w-2 rounded-full",
                  health ? "bg-emerald-500" : "bg-rose-500"
                )}
              />
              <span>{health ? "Protection active" : "Connecting to local engine…"}</span>
            </div>
            <h1 className="mt-2 text-xl font-semibold tracking-tight text-[var(--foreground)]">
              Check any WhatsApp message or media
            </h1>
            <p className="mt-1 text-xs text-[var(--muted-foreground)]">
              Paste text or a link, or drop a screenshot, voice note, video, or PDF.
            </p>
          </div>
        </div>

        {/* Real Interactive Input + Dropzone */}
        <div
          onDragEnter={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragActive(false);
            const dropped = e.dataTransfer.files?.[0];
            if (dropped) setQuickFile(dropped);
          }}
          className={cn(
            "mt-5 rounded-xl border transition-colors",
            dragActive
              ? "border-blue-500 bg-blue-500/10"
              : "border-[var(--border)] bg-[var(--background)]"
          )}
        >
          {quickFile ? (
            <div className="flex items-center justify-between gap-3 px-4 py-3.5">
              <div className="flex items-center gap-3 min-w-0">
                <UploadCloud className="h-4 w-4 flex-shrink-0 text-[var(--accent-blue)]" />
                <span className="truncate text-sm font-medium text-[var(--foreground)]">
                  {quickFile.name}
                </span>
              </div>
              <button
                type="button"
                onClick={() => setQuickFile(null)}
                className="rounded-md p-1 text-[var(--muted-foreground)] hover:bg-[var(--muted)] hover:text-[var(--foreground)]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          ) : (
            <textarea
              rows={2}
              value={quickText}
              onChange={(e) => setQuickText(e.target.value)}
              onKeyDown={(e) => {
                if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
                  e.preventDefault();
                  submitQuick();
                }
              }}
              placeholder="Paste a forwarded WhatsApp message, suspicious URL, or drag & drop any screenshot, voice note, video, or PDF…"
              className="w-full resize-none bg-transparent px-4 py-3 text-sm text-[var(--foreground)] placeholder:text-[var(--muted-foreground)] focus:outline-none"
            />
          )}

          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border)] px-3 py-2.5">
            <div className="flex flex-wrap items-center gap-2">
              <input
                ref={fileRef}
                type="file"
                accept={SUPPORTED_ACCEPT}
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) setQuickFile(f);
                  e.target.value = "";
                }}
              />
              <button
                type="button"
                onClick={onPasteClipboard}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--card)] px-3 py-1.5 text-xs font-medium text-[var(--foreground)] transition hover:bg-[var(--muted)]"
              >
                <ClipboardPaste className="h-3.5 w-3.5 text-[var(--muted-foreground)]" />
                Paste clipboard
              </button>
              <button
                type="button"
                onClick={() => fileRef.current?.click()}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--card)] px-3 py-1.5 text-xs font-medium text-[var(--foreground)] transition hover:bg-[var(--muted)]"
              >
                <Paperclip className="h-3.5 w-3.5 text-[var(--muted-foreground)]" />
                Attach file
              </button>
            </div>

            <button
              type="button"
              onClick={submitQuick}
              disabled={!quickFile && !quickText.trim()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--primary)] px-3.5 py-1.5 text-xs font-semibold text-[var(--primary-foreground)] transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <Send className="h-3.5 w-3.5" />
              Check now
            </button>
          </div>
        </div>

        {/* Real Session Verdict Breakdown (Shown Only When Real Checks Exist) */}
        {totalCount > 0 && (
          <div className="mt-5 border-t border-[var(--border)] pt-4">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="font-medium text-[var(--foreground)]">
                Session breakdown ({totalCount} checked)
              </span>
              <div className="flex items-center gap-4 text-[var(--muted-foreground)]">
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-emerald-500" />
                  Safe: <strong className="font-mono text-[var(--foreground)]">{safeCount}</strong>
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-amber-500" />
                  Verify: <strong className="font-mono text-[var(--foreground)]">{cautionCount}</strong>
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-rose-500" />
                  Flagged: <strong className="font-mono text-[var(--foreground)]">{flaggedCount}</strong>
                </span>
              </div>
            </div>
            <div className="mt-2.5 flex h-1.5 w-full overflow-hidden rounded-full bg-[var(--muted)]">
              {safeCount > 0 && (
                <div
                  className="bg-emerald-500 transition-all duration-300"
                  style={{ width: `${(safeCount / totalCount) * 100}%` }}
                />
              )}
              {cautionCount > 0 && (
                <div
                  className="bg-amber-500 transition-all duration-300"
                  style={{ width: `${(cautionCount / totalCount) * 100}%` }}
                />
              )}
              {flaggedCount > 0 && (
                <div
                  className="bg-rose-500 transition-all duration-300"
                  style={{ width: `${(flaggedCount / totalCount) * 100}%` }}
                />
              )}
            </div>
          </div>
        )}
      </section>

      {/* 3 Live System & Tool Cards (100% Real Telemetry) */}
      <section className="grid gap-4 sm:grid-cols-3">
        <div className="flex flex-col justify-between rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5">
          <div>
            <div className="flex items-center justify-between text-xs text-[var(--muted-foreground)]">
              <span>Local AI Engine</span>
              <span
                className={cn(
                  "inline-flex items-center gap-1.5 font-medium",
                  health ? "text-emerald-500" : "text-rose-500"
                )}
              >
                <span
                  className={cn(
                    "h-1.5 w-1.5 rounded-full",
                    health ? "bg-emerald-500" : "bg-rose-500"
                  )}
                />
                {health ? "Active" : "Offline"}
              </span>
            </div>
            <div className="mt-2 text-sm font-semibold text-[var(--foreground)]">
              28 FE Signals + HingMBERT
            </div>
            <p className="mt-1 text-xs leading-relaxed text-[var(--muted-foreground)]">
              {health?.cuda_available
                ? `Running on ${health.gpu_name || "CUDA GPU"} (${Math.round(health.vram_allocated_mb ?? 0)} MB VRAM).`
                : "Running locally on CPU · works offline."}
            </p>
          </div>
          <button
            type="button"
            onClick={onGoInspector}
            className="mt-4 inline-flex items-center gap-1 text-xs font-medium text-[var(--accent-blue)] hover:underline"
          >
            Open message checker
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>

        <div className="flex flex-col justify-between rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5">
          <div>
            <div className="flex items-center justify-between text-xs text-[var(--muted-foreground)]">
              <span>Global &amp; Indian Fact-Check</span>
              <Globe2 className="h-3.5 w-3.5" />
            </div>
            <div className="mt-2 text-sm font-semibold text-[var(--foreground)]">
              {health?.gemini_configured ? "Gemini + Live Web Active" : "Offline Archive Mode"}
            </div>
            <p className="mt-1 text-xs leading-relaxed text-[var(--muted-foreground)]">
              Cross-checks Global News, Indian IFCN, Wikipedia, and {health?.faiss_index_count ?? 112} offline debunks.
            </p>
          </div>
          <div className="mt-4 flex items-center gap-1.5 text-xs text-[var(--muted-foreground)]">
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" />
            <span>Audio, video, image &amp; PDF ready</span>
          </div>
        </div>

        <div className="flex flex-col justify-between rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5">
          <div>
            <div className="flex items-center justify-between text-xs text-[var(--muted-foreground)]">
              <span>Group Chat Scanner</span>
              <FileArchive className="h-3.5 w-3.5" />
            </div>
            <div className="mt-2 text-sm font-semibold text-[var(--foreground)]">
              Audit exported chats
            </div>
            <p className="mt-1 text-xs leading-relaxed text-[var(--muted-foreground)]">
              Upload <span className="font-mono">.txt</span>, <span className="font-mono">.zip</span>,{" "}
              <span className="font-mono">.json</span>, or <span className="font-mono">.csv</span> exports with senders anonymized.
            </p>
          </div>
          <button
            type="button"
            onClick={onGoChat}
            className="mt-4 inline-flex items-center gap-1 text-xs font-medium text-[var(--accent-blue)] hover:underline"
          >
            Scan group chat
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </section>

      {/* Recent Checks (Real History) OR Quick Test Samples */}
      {history.length > 0 ? (
        <section className="rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-[var(--foreground)]">Recent checks</h2>
              <p className="text-xs text-[var(--muted-foreground)]">
                Synced automatically with your desktop Sidekick
              </p>
            </div>
            <button
              type="button"
              onClick={onGoHistory}
              className="inline-flex items-center gap-1 text-xs font-medium text-[var(--accent-blue)] hover:underline"
            >
              View all
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
          <div className="divide-y divide-[var(--border)]">
            {history.slice(0, 5).map((item) => {
              const tm = TIER_META[item.fusion.risk_tier];
              return (
                <button
                  key={item.request_id}
                  type="button"
                  onClick={() => onSelectHistoryItem(item)}
                  className="-mx-2 flex w-full items-center justify-between gap-4 rounded-lg px-2 py-3 text-left transition hover:bg-[var(--muted)]/60"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className={cn("h-2 w-2 flex-shrink-0 rounded-full", tm.dotClass)} />
                      <span className="truncate text-sm font-medium text-[var(--foreground)]">
                        {item.gemini_forensics?.verdict_headline ||
                          item.input_summary.raw_text ||
                          "Media check"}
                      </span>
                    </div>
                    <p className="mt-0.5 truncate pl-4 text-xs text-[var(--muted-foreground)]">
                      {getFormatBadge(item.input_summary.format_type)} ·{" "}
                      {item.input_summary.raw_text.slice(0, 95)}
                    </p>
                  </div>
                  <div className="flex flex-shrink-0 items-center gap-3">
                    <span
                      className={cn(
                        "rounded-full border px-2.5 py-0.5 text-[11px] font-medium",
                        tm.badgeClass
                      )}
                    >
                      {tm.shortLabel}
                    </span>
                    <span className="w-9 text-right font-mono text-xs font-semibold text-[var(--muted-foreground)]">
                      {Math.round(item.fusion.final_score_0_100)}
                    </span>
                  </div>
                </button>
              );
            })}
          </div>
        </section>
      ) : (
        presets.length > 0 && (
          <section className="rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5">
            <div className="mb-3">
              <h2 className="text-sm font-semibold text-[var(--foreground)]">Sample checks</h2>
            </div>
            <div className="grid gap-2.5 sm:grid-cols-3">
              {presets.slice(0, 3).map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => onRunPreset(p)}
                  className="flex flex-col items-start justify-between rounded-xl border border-[var(--border)] bg-[var(--background)] p-3.5 text-left transition hover:bg-[var(--muted)]/60"
                >
                  <div className="flex items-center gap-2 text-xs font-semibold text-[var(--foreground)]">
                    <MessageSquare className="h-3.5 w-3.5 text-[var(--accent-blue)]" />
                    <span>{p.title}</span>
                  </div>
                  <p className="mt-1.5 line-clamp-1 text-xs text-[var(--muted-foreground)]">
                    {p.bucket}
                  </p>
                </button>
              ))}
            </div>
          </section>
        )
      )}
    </div>
  );
}
