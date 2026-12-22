import { useMemo, useState } from "react";
import { ArrowRight, Clock, Search, ShieldCheck, Trash2 } from "lucide-react";
import type { AnalysisResponse, RiskTier } from "../types/api";
import { getFormatBadge, TIER_META } from "../lib/riskStyles";
import { cn } from "@/lib/utils";

interface RecentChecksTabProps {
  history: AnalysisResponse[];
  onSelect: (item: AnalysisResponse) => void;
  onClearAll?: () => void;
  onGoInspector: () => void;
}

type HistoryFilter = "all" | "safe" | "caution" | "risky";

export function RecentChecksTab({ history, onSelect, onClearAll, onGoInspector }: RecentChecksTabProps) {
  const [filter, setFilter] = useState<HistoryFilter>("all");
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return history.filter((item) => {
      const tier: RiskTier = item.fusion.risk_tier;
      if (filter === "safe" && tier !== "LOW_RISK") return false;
      if (filter === "caution" && tier !== "CAUTION") return false;
      if (filter === "risky" && tier !== "HIGH_RISK" && tier !== "DEBUNKED_ONLINE") return false;
      if (q) {
        const hay = `${item.input_summary.raw_text} ${item.gemini_forensics?.verdict_headline ?? ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [history, filter, query]);

  return (
    <div className="space-y-5 animate-fade-up">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-[var(--foreground)]">Recent checks</h1>
          <p className="text-sm text-[var(--muted-foreground)]">
            Every message or screenshot checked from the dashboard or desktop Sidekick appears here.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--muted-foreground)]" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search checks…"
              className="w-52 rounded-xl border border-[var(--border)] bg-[var(--card)] py-1.5 pl-8 pr-3 text-xs text-[var(--foreground)] placeholder:text-[var(--muted-foreground)] outline-none focus:border-teal-500/60"
            />
          </div>

          <div className="inline-flex rounded-xl border border-[var(--border)] bg-[var(--card)] p-0.5 text-xs">
            {(
              [
                { id: "all", label: "All" },
                { id: "risky", label: "Flagged" },
                { id: "caution", label: "Verify" },
                { id: "safe", label: "Safe" },
              ] as const
            ).map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => setFilter(opt.id)}
                className={cn(
                  "rounded-lg px-2.5 py-1 font-medium transition",
                  filter === opt.id
                    ? "bg-[var(--muted)] text-[var(--foreground)]"
                    : "text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
                )}
              >
                {opt.label}
              </button>
            ))}
          </div>

          {history.length > 0 && onClearAll && (
            <button
              type="button"
              onClick={onClearAll}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[var(--border)] bg-[var(--card)] px-3 py-1.5 text-xs font-medium text-[var(--muted-foreground)] transition hover:border-rose-500/40 hover:text-rose-400"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Clear all
            </button>
          )}
        </div>
      </div>

      {filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-2xl border border-[var(--border)] bg-[var(--card)] px-6 py-16 text-center">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-[var(--muted)] text-[var(--muted-foreground)]">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <p className="mt-3 text-sm font-semibold text-[var(--foreground)]">
            {history.length === 0 ? "No messages checked yet" : "No checks match your filter"}
          </p>
          <p className="mt-1 max-w-sm text-xs text-[var(--muted-foreground)]">
            Take a screenshot in WhatsApp with Win+Shift+S, paste text from your clipboard, or check a message directly.
          </p>
          <button
            type="button"
            onClick={onGoInspector}
            className="mt-4 inline-flex items-center gap-1.5 rounded-lg bg-[var(--primary)] px-4 py-2 text-xs font-semibold text-[var(--primary-foreground)] hover:opacity-90"
          >
            Check a message
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
      ) : (
        <div className="overflow-hidden rounded-2xl border border-[var(--border)] bg-[var(--card)] divide-y divide-[var(--border)]">
          {filtered.map((item) => {
            const tm = TIER_META[item.fusion.risk_tier];
            return (
              <button
                key={item.request_id}
                type="button"
                onClick={() => onSelect(item)}
                className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left transition hover:bg-[var(--muted)]/50"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className={cn("h-2 w-2 rounded-full", tm.dotClass)} />
                    <span className="truncate text-sm font-semibold text-[var(--foreground)]">
                      {item.gemini_forensics?.verdict_headline || tm.label}
                    </span>
                    <span className="rounded-md bg-[var(--muted)] px-1.5 py-0.5 text-[10.5px] font-medium text-[var(--muted-foreground)]">
                      {getFormatBadge(item.input_summary.format_type)}
                    </span>
                  </div>
                  <p className="mt-1 line-clamp-1 pl-4 text-xs text-[var(--muted-foreground)]">
                    {item.input_summary.raw_text || "(Media analysis)"}
                  </p>
                </div>

                <div className="flex flex-shrink-0 items-center gap-4">
                  <div className="hidden items-center gap-1 text-[11px] text-[var(--muted-foreground)] sm:flex">
                    <Clock className="h-3 w-3" />
                    {new Date(item.timestamp).toLocaleTimeString([], {
                      hour: "2-digit",
                      minute: "2-digit",
                    })}
                  </div>
                  <span
                    className={cn(
                      "rounded-full border px-2.5 py-0.5 text-[11px] font-semibold",
                      tm.badgeClass
                    )}
                  >
                    {tm.shortLabel} · {Math.round(item.fusion.final_score_0_100)}
                  </span>
                </div>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
