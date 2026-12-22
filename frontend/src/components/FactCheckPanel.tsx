import {
  CheckCircle2,
  ExternalLink,
  Globe2,
  HelpCircle,
  ShieldAlert,
  ShieldX,
} from "lucide-react";
import type { FactCheckResult } from "../types/api";
import { formatVerdictBadge, getSourceLabel } from "../lib/riskStyles";
import { cn } from "@/lib/utils";

interface FactCheckPanelProps {
  factcheck: FactCheckResult;
}

export function FactCheckPanel({ factcheck }: FactCheckPanelProps) {
  const verdict = (factcheck.online_verdict || "UNVERIFIED").toUpperCase();

  const VerdictIcon =
    verdict === "DEBUNKED" || verdict === "FALSE"
      ? ShieldX
      : verdict === "MISLEADING"
        ? ShieldAlert
        : verdict === "VERIFIED_TRUE"
          ? CheckCircle2
          : HelpCircle;

  return (
    <div className="rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Globe2 className="h-4 w-4 text-[var(--muted-foreground)]" />
          <div>
            <h3 className="text-sm font-semibold text-[var(--foreground)]">
              Fact-check verification
            </h3>
            <p className="text-xs text-[var(--muted-foreground)]">
              Global consensus, Indian IFCN fact-checkers &amp; verified archive
            </p>
          </div>
        </div>

        <span
          className={cn(
            "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold capitalize",
            formatVerdictBadge(verdict)
          )}
        >
          <VerdictIcon className="h-3.5 w-3.5" />
          {verdict === "NOT_APPLICABLE" ? "Everyday chat" : verdict.replace(/_/g, " ").toLowerCase()}
        </span>
      </div>

      {factcheck.distilled_claim && (
        <div className="mt-3.5 rounded-xl bg-[var(--canvas)] px-3.5 py-2.5">
          <div className="text-[11px] font-medium text-[var(--muted-foreground)]">
            Main claim checked
          </div>
          <p className="mt-0.5 text-xs font-medium text-[var(--foreground)]">
            {factcheck.distilled_claim}
          </p>
        </div>
      )}

      <p className="mt-3 text-sm leading-relaxed text-[var(--muted-foreground)]">
        {factcheck.ran
          ? factcheck.summary || "Verification complete."
          : "Live fact-checking was turned off for this check."}
      </p>

      {/* Clean Evidence List */}
      {factcheck.evidence.length > 0 && (
        <div className="mt-4 divide-y divide-[var(--border)] rounded-xl border border-[var(--border)]">
          {factcheck.evidence.map((ev, i) => {
            const hasUrl = Boolean(ev.url && /^https?:\/\//i.test(ev.url));
            return (
              <div
                key={`${ev.publisher}-${i}`}
                className="flex flex-col justify-between gap-2 p-3.5 sm:flex-row sm:items-center"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-semibold text-[var(--foreground)]">
                      {ev.publisher}
                    </span>
                    <span
                      className={cn(
                        "rounded-full border px-1.5 py-0.5 text-[10px] font-semibold uppercase",
                        formatVerdictBadge(ev.verdict)
                      )}
                    >
                      {ev.verdict}
                    </span>
                    <span className="text-[11px] text-[var(--muted-foreground)]">
                      {getSourceLabel(ev.source)}
                    </span>
                  </div>
                  <p className="mt-1 text-xs font-medium text-[var(--foreground)]">{ev.title}</p>
                  {ev.snippet && (
                    <p className="mt-0.5 line-clamp-2 text-xs text-[var(--muted-foreground)]">
                      {ev.snippet}
                    </p>
                  )}
                </div>

                {hasUrl && (
                  <a
                    href={ev.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex flex-shrink-0 items-center gap-1 rounded-lg border border-[var(--border)] bg-[var(--background)] px-2.5 py-1.5 text-xs font-medium text-[var(--foreground)] hover:bg-[var(--muted)]"
                  >
                    Read source
                    <ExternalLink className="h-3 w-3 text-[var(--muted-foreground)]" />
                  </a>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
