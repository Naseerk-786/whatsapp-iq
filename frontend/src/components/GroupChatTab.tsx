import { useMemo, useRef, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertCircle,
  ArrowRight,
  Download,
  FileArchive,
  Loader2,
  ShieldCheck,
  Sparkles,
  UploadCloud,
} from "lucide-react";
import type { BatchChatResponse, RiskTier } from "../types/api";
import { analyzeBatchChat } from "../lib/api";
import {
  SAMPLE_FAMILY_CHAT_FILENAME,
  SAMPLE_FAMILY_CHAT_TXT,
} from "../data/sampleGroupChat";
import {
  buildHighlightedSegments,
  formatScore,
  getSpanMeta,
  TIER_META,
} from "../lib/riskStyles";
import { cn } from "@/lib/utils";

type FilterMode = "flagged" | "all" | RiskTier;

interface GroupChatTabProps {
  onInspectMessage?: (text: string) => void;
}

export function GroupChatTab({ onInspectMessage }: GroupChatTabProps) {
  const [anonymize, setAnonymize] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<BatchChatResponse | null>(null);
  const [filter, setFilter] = useState<FilterMode>("flagged");
  const fileRef = useRef<HTMLInputElement>(null);

  const runScan = async (file: File) => {
    setLoading(true);
    setError(null);
    try {
      const data = await analyzeBatchChat(file, {
        anonymize_senders: anonymize,
        max_messages: 200,
      });
      setReport(data);
      setFilter("flagged");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to scan chat export.");
    } finally {
      setLoading(false);
    }
  };

  const loadSample = () => {
    const sampleFile = new File([SAMPLE_FAMILY_CHAT_TXT], SAMPLE_FAMILY_CHAT_FILENAME, {
      type: "text/plain",
    });
    void runScan(sampleFile);
  };

  const visibleMessages = useMemo(() => {
    if (!report) return [];
    if (filter === "flagged") return report.flagged_messages;
    if (filter === "all") return report.all_messages;
    return report.all_messages.filter((m) => m.risk_tier === filter);
  }, [report, filter]);

  const exportJson = () => {
    if (!report) return;
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `whatsapp_iq_chat_report_${report.request_id}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6 animate-fade-up">
      {/* Clean Upload Card */}
      <section className="rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5 shadow-[var(--primitive-shadow-raised)]">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-[var(--foreground)]">
              Upload exported WhatsApp chat
            </h2>
            <p className="mt-0.5 text-xs text-[var(--muted-foreground)]">
              Supports Android &amp; iOS <span className="font-mono">.txt</span>,{" "}
              <span className="font-mono">.zip</span>, <span className="font-mono">.json</span>, and{" "}
              <span className="font-mono">.csv</span> exports.
            </p>
          </div>
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--canvas)] px-3 py-1.5 text-xs font-medium text-[var(--foreground)]">
            <input
              type="checkbox"
              checked={anonymize}
              onChange={(e) => setAnonymize(e.target.checked)}
              className="h-3.5 w-3.5 rounded accent-blue-600"
            />
            <ShieldCheck className="h-3.5 w-3.5 text-[var(--accent-blue)]" />
            Anonymize sender names
          </label>
        </div>

        <div className="mt-4 flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-[var(--border)] bg-[var(--canvas)]/70 px-6 py-8 text-center">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-[var(--muted)] text-[var(--accent-blue)]">
            {loading ? <Loader2 className="h-5 w-5 animate-spin" /> : <FileArchive className="h-5 w-5" />}
          </div>
          <div>
            <p className="text-sm font-semibold text-[var(--foreground)]">
              {loading
                ? "Scanning messages and generating summary…"
                : "Upload an exported WhatsApp chat (.txt, .zip, .json, .csv)"}
            </p>
          </div>

          <div className="mt-1 flex flex-wrap items-center justify-center gap-2">
            <input
              ref={fileRef}
              type="file"
              accept=".txt,.zip,.json,.csv"
              className="hidden"
              onChange={(e) => {
                const picked = e.target.files?.[0];
                if (picked) void runScan(picked);
                e.target.value = "";
              }}
            />
            <button
              type="button"
              disabled={loading}
              onClick={() => fileRef.current?.click()}
              className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-4 py-2 text-xs font-semibold text-[var(--primary-foreground)] transition hover:opacity-90 disabled:opacity-50"
            >
              <UploadCloud className="h-3.5 w-3.5" />
              Choose file
            </button>
            <button
              type="button"
              disabled={loading}
              onClick={loadSample}
              className="inline-flex items-center gap-2 rounded-xl border border-[var(--border)] bg-[var(--background)] px-4 py-2 text-xs font-semibold text-[var(--foreground)] transition hover:bg-[var(--muted)] disabled:opacity-50"
            >
              <Sparkles className="h-3.5 w-3.5 text-[var(--accent-blue)]" />
              Try sample family chat
            </button>
          </div>
        </div>

        {error && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50/70 px-3.5 py-2.5 text-xs text-rose-700 dark:border-rose-800/60 dark:bg-rose-950/40 dark:text-rose-200">
            <AlertCircle className="h-4 w-4 flex-shrink-0" />
            <span>{error}</span>
          </div>
        )}
      </section>

      {/* Calm Report Canvas */}
      {report && (
        <div className="space-y-5 animate-fade-up">
          {/* Gemini Executive Summary */}
          {report.gemini_chat_summary && (
            <div className="rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-[var(--accent-blue)]" />
                  <h3 className="text-sm font-semibold text-[var(--foreground)]">
                    Chat safety summary
                  </h3>
                </div>
                {report.gemini_model_used && (
                  <span className="rounded-md bg-[var(--muted)] px-2 py-0.5 font-mono text-[10.5px] text-[var(--muted-foreground)]">
                    {report.gemini_model_used}
                  </span>
                )}
              </div>
              <p className="mt-2.5 text-sm leading-relaxed text-[var(--foreground)]">
                {report.gemini_chat_summary}
              </p>
            </div>
          )}

          {/* 4 Quiet Metric Tiles */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-2xl border border-[var(--border)] bg-[var(--card)] p-4">
              <div className="text-xs text-[var(--muted-foreground)]">Messages scanned</div>
              <div className="mt-1 font-mono text-2xl font-bold text-[var(--foreground)]">
                {report.total_messages_parsed}
              </div>
              <div className="mt-1 truncate font-mono text-[11px] text-[var(--muted-foreground)]">
                {report.filename}
              </div>
            </div>
            <div className="rounded-2xl border border-[var(--border)] bg-[var(--card)] p-4">
              <div className="text-xs text-[var(--muted-foreground)]">High risk</div>
              <div className="mt-1 font-mono text-2xl font-bold text-rose-600 dark:text-rose-400">
                {report.high_risk_count}
              </div>
              <div className="mt-1 text-[11px] text-[var(--muted-foreground)]">
                Strong misinformation signs
              </div>
            </div>
            <div className="rounded-2xl border border-[var(--border)] bg-[var(--card)] p-4">
              <div className="text-xs text-[var(--muted-foreground)]">Verify first</div>
              <div className="mt-1 font-mono text-2xl font-bold text-amber-600 dark:text-amber-400">
                {report.caution_count}
              </div>
              <div className="mt-1 text-[11px] text-[var(--muted-foreground)]">
                Moderate viral cues
              </div>
            </div>
            <div className="rounded-2xl border border-[var(--border)] bg-[var(--card)] p-4">
              <div className="text-xs text-[var(--muted-foreground)]">Safe</div>
              <div className="mt-1 font-mono text-2xl font-bold text-emerald-600 dark:text-emerald-400">
                {report.low_risk_count}
              </div>
              <div className="mt-1 text-[11px] text-[var(--muted-foreground)]">
                Everyday chat &amp; notices
              </div>
            </div>
          </div>

          {/* Top Triggers Chart */}
          {report.top_triggers.length > 0 && (
            <div className="rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-[var(--foreground)]">
                  Most common warning patterns
                </h3>
                <button
                  type="button"
                  onClick={exportJson}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--background)] px-3 py-1.5 text-xs font-medium text-[var(--foreground)] hover:bg-[var(--muted)]"
                >
                  <Download className="h-3.5 w-3.5 text-[var(--muted-foreground)]" />
                  Export JSON
                </button>
              </div>
              <div className="h-48 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={report.top_triggers}
                    layout="vertical"
                    margin={{ top: 4, right: 20, left: 6, bottom: 4 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.18)" horizontal={false} />
                    <XAxis type="number" allowDecimals={false} tick={{ fill: "#64748b", fontSize: 11 }} />
                    <YAxis
                      type="category"
                      dataKey="reason"
                      width={220}
                      tick={{ fill: "#64748b", fontSize: 11 }}
                    />
                    <Tooltip
                      contentStyle={{ borderRadius: 10, border: "1px solid #e2e8f0", fontSize: 12 }}
                    />
                    <Bar dataKey="count" fill="#2563eb" radius={[0, 5, 5, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          {/* Filtered Message List */}
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <div className="inline-flex flex-wrap gap-1 rounded-xl border border-[var(--border)] bg-[var(--canvas)] p-1">
                {(
                  [
                    { id: "flagged", label: `Flagged (${report.flagged_count})` },
                    { id: "all", label: `All (${report.all_messages.length})` },
                    { id: "HIGH_RISK", label: `High Risk (${report.high_risk_count})` },
                    { id: "CAUTION", label: `Verify (${report.caution_count})` },
                    { id: "LOW_RISK", label: `Safe (${report.low_risk_count})` },
                  ] as Array<{ id: FilterMode; label: string }>
                ).map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setFilter(item.id)}
                    className={cn(
                      "rounded-lg px-3 py-1 text-xs font-medium transition",
                      filter === item.id
                        ? "bg-[var(--card)] text-[var(--foreground)] shadow-xs"
                        : "text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
                    )}
                  >
                    {item.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-3">
              {visibleMessages.length === 0 ? (
                <div className="rounded-xl bg-[var(--canvas)] py-10 text-center text-xs text-[var(--muted-foreground)]">
                  No messages match this filter.
                </div>
              ) : (
                visibleMessages.map((msg) => {
                  const tm = TIER_META[msg.risk_tier];
                  const segs = buildHighlightedSegments(msg.text, msg.spans);
                  return (
                    <div
                      key={`${msg.index}-${msg.sender}`}
                      className="rounded-xl border border-[var(--border)] bg-[var(--canvas)]/60 p-4"
                    >
                      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2 text-xs">
                          <span className="rounded-md bg-[var(--muted)] px-2 py-0.5 font-mono font-semibold text-[var(--foreground)]">
                            {msg.sender}
                          </span>
                          <span className="font-mono text-[11px] text-[var(--muted-foreground)]">
                            {msg.timestamp}
                          </span>
                        </div>
                        <span
                          className={cn(
                            "rounded-full border px-2.5 py-0.5 text-[11px] font-semibold",
                            tm.badgeClass
                          )}
                        >
                          {tm.shortLabel} · {formatScore(msg.risk_score_0_100)}
                        </span>
                      </div>

                      <p className="whitespace-pre-wrap break-words text-sm leading-relaxed text-[var(--foreground)]">
                        {segs.map((s, idx) =>
                          s.span ? (
                            <mark
                              key={idx}
                              title={`${s.span.label}: ${s.span.reason}`}
                              className={cn(
                                "rounded-xs px-0.5 font-medium",
                                getSpanMeta(s.span.category).highlightClass
                              )}
                            >
                              {s.text}
                            </mark>
                          ) : (
                            <span key={idx}>{s.text}</span>
                          )
                        )}
                      </p>

                      <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap gap-1.5">
                          {msg.flag_reasons.map((r, i) => (
                            <span
                              key={i}
                              className="rounded-md border border-[var(--border)] bg-[var(--background)] px-2 py-0.5 text-[11px] text-[var(--muted-foreground)]"
                            >
                              {r}
                            </span>
                          ))}
                        </div>
                        {onInspectMessage && (
                          <button
                            type="button"
                            onClick={() => onInspectMessage(msg.text)}
                            className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--accent-blue)] hover:underline"
                          >
                            Deep fact-check
                            <ArrowRight className="h-3.5 w-3.5" />
                          </button>
                        )}
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
