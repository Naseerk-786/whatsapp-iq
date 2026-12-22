import { useState } from "react";
import {
  Check,
  Copy,
  Languages,
  ListChecks,
  MessageCircleHeart,
  Sparkles,
} from "lucide-react";
import type { GeminiForensicsResult } from "../types/api";
import { cn } from "@/lib/utils";

interface GeminiForensicsPanelProps {
  forensics?: GeminiForensicsResult;
  mode?: "summary" | "tactics" | "all";
}

function prettyModelName(model: string): string {
  if (!model) return "Gemini";
  return model
    .split("-")
    .map((p) => (p.length <= 2 ? p.toUpperCase() : p.charAt(0).toUpperCase() + p.slice(1)))
    .join(" ");
}

const SEV_BADGE: Record<string, string> = {
  high: "bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/50 dark:text-rose-300 dark:border-rose-800/60",
  medium: "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800/60",
  low: "bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800/60 dark:text-slate-300 dark:border-slate-700",
};

export function GeminiForensicsPanel({ forensics, mode = "all" }: GeminiForensicsPanelProps) {
  const [replyLang, setReplyLang] = useState<"en" | "hinglish">("hinglish");
  const [copied, setCopied] = useState(false);

  if (!forensics || !forensics.available) {
    return null;
  }

  const activeReply =
    replyLang === "hinglish"
      ? forensics.polite_reply_hinglish || forensics.polite_reply_english
      : forensics.polite_reply_english || forensics.polite_reply_hinglish;
  const hasReply = Boolean(activeReply && activeReply.trim().length > 0);

  const copyReply = async () => {
    if (!activeReply) return;
    try {
      await navigator.clipboard.writeText(activeReply);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      // ignore
    }
  };

  if (mode === "tactics") {
    return (
      <div className="rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-[var(--foreground)]">
              Persuasion &amp; viral tactics
            </h3>
            <p className="text-xs text-[var(--muted-foreground)]">
              How this message tries to trigger quick forwarding
            </p>
          </div>
          <span className="rounded-md bg-[var(--muted)] px-2 py-0.5 font-mono text-[10.5px] font-medium text-[var(--muted-foreground)]">
            {forensics.manipulation_tactics.length} found
          </span>
        </div>

        {forensics.manipulation_tactics.length > 0 ? (
          <div className="mt-3.5 space-y-2.5">
            {forensics.manipulation_tactics.map((t, idx) => (
              <div
                key={`${t.name}-${idx}`}
                className="rounded-xl border border-[var(--border)] bg-[var(--canvas)]/70 p-3.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-[var(--foreground)]">{t.name}</span>
                  <span
                    className={cn(
                      "rounded-full border px-2 py-0.5 text-[10px] font-semibold capitalize",
                      SEV_BADGE[t.severity] || SEV_BADGE.medium
                    )}
                  >
                    {t.severity}
                  </span>
                </div>
                {t.evidence_quote && (
                  <p className="mt-1.5 rounded-md bg-[var(--background)] px-2.5 py-1 font-mono text-[11px] text-[var(--foreground)]">
                    “{t.evidence_quote}”
                  </p>
                )}
                <p className="mt-1.5 text-xs leading-relaxed text-[var(--muted-foreground)]">
                  {t.why_it_works}
                </p>
              </div>
            ))}
          </div>
        ) : (
          <p className="mt-3 rounded-xl bg-[var(--canvas)] px-3.5 py-3 text-xs text-[var(--muted-foreground)]">
            No psychological manipulation tactics were detected in this message.
          </p>
        )}

        {forensics.sub_claims.length > 0 && (
          <div className="mt-4 border-t border-[var(--border)] pt-3.5">
            <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-[var(--foreground)]">
              <ListChecks className="h-3.5 w-3.5 text-[var(--muted-foreground)]" />
              Claims identified
            </div>
            <ul className="space-y-1.5 text-xs text-[var(--muted-foreground)]">
              {forensics.sub_claims.map((claim, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="font-mono font-semibold text-[var(--foreground)]">{idx + 1}.</span>
                  <span>{claim}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5">
      {/* Calm Header */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-[var(--accent-blue)]" />
          <h3 className="text-sm font-semibold text-[var(--foreground)]">Plain-English summary</h3>
          {forensics.is_sarcasm_or_satire && (
            <span className="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10.5px] font-medium text-amber-800 dark:border-amber-800/60 dark:bg-amber-950/40 dark:text-amber-300">
              Satire / humor
            </span>
          )}
        </div>
        <span className="rounded-md bg-[var(--muted)] px-2 py-0.5 font-mono text-[10.5px] font-medium text-[var(--muted-foreground)]">
          {prettyModelName(forensics.model_used)}
        </span>
      </div>

      {/* Clear Explanation */}
      <p className="mt-3 text-sm leading-relaxed text-[var(--foreground)]">
        {forensics.forensic_summary}
      </p>

      {/* Hinglish Translation */}
      {forensics.hinglish_translation && (
        <div className="mt-4 rounded-xl border border-[var(--border)] bg-[var(--canvas)] px-3.5 py-3">
          <div className="mb-1 flex items-center gap-1.5 text-[11px] font-semibold text-[var(--muted-foreground)]">
            <Languages className="h-3.5 w-3.5 text-[var(--accent-blue)]" />
            English translation
          </div>
          <p className="text-xs leading-relaxed text-[var(--foreground)]">
            {forensics.hinglish_translation}
          </p>
        </div>
      )}

      {/* Polite Family-Group Reply */}
      {hasReply && (
        <div className="mt-4 rounded-xl border border-[var(--border)] bg-[var(--canvas)] p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-[var(--foreground)]">
              <MessageCircleHeart className="h-4 w-4 text-[var(--accent-blue)]" />
              <span>Polite reply for your WhatsApp group</span>
            </div>
            <div className="flex items-center gap-1.5">
              <div className="inline-flex rounded-lg border border-[var(--border)] bg-[var(--background)] p-0.5 text-[11px]">
                <button
                  type="button"
                  onClick={() => setReplyLang("hinglish")}
                  className={cn(
                    "rounded-md px-2 py-0.5 font-medium transition",
                    replyLang === "hinglish"
                      ? "bg-[var(--muted)] text-[var(--foreground)]"
                      : "text-[var(--muted-foreground)]"
                  )}
                >
                  Hinglish
                </button>
                <button
                  type="button"
                  onClick={() => setReplyLang("en")}
                  className={cn(
                    "rounded-md px-2 py-0.5 font-medium transition",
                    replyLang === "en"
                      ? "bg-[var(--muted)] text-[var(--foreground)]"
                      : "text-[var(--muted-foreground)]"
                  )}
                >
                  English
                </button>
              </div>
              <button
                type="button"
                onClick={() => void copyReply()}
                className="inline-flex items-center gap-1 rounded-lg bg-[var(--primary)] px-2.5 py-1 text-[11px] font-semibold text-[var(--primary-foreground)] transition hover:opacity-90"
              >
                {copied ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
                {copied ? "Copied" : "Copy"}
              </button>
            </div>
          </div>
          <p className="mt-2.5 rounded-lg bg-[var(--background)] px-3 py-2.5 text-xs leading-relaxed text-[var(--foreground)]">
            {activeReply}
          </p>
        </div>
      )}
    </div>
  );
}
