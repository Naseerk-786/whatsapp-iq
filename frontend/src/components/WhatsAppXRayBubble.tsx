import { useMemo, useState } from "react";
import {
  AlertTriangle,
  CheckCheck,
  CornerUpRight,
  RotateCcw,
  Sparkles,
  Wand2,
} from "lucide-react";
import type { AnalysisResponse, HighlightSpan } from "../types/api";
import {
  buildHighlightedSegments,
  getFormatBadge,
  getSpanMeta,
} from "../lib/riskStyles";
import { cn } from "@/lib/utils";

interface WhatsAppXRayBubbleProps {
  result: AnalysisResponse;
  onRescoreWhatIf?: (newText: string, fwdFlag: boolean) => void;
  rescoring?: boolean;
}

function stripEmojis(text: string): string {
  return text
    .replace(/[\p{Extended_Pictographic}\uFE0F\u200D]/gu, "")
    .replace(/\s{2,}/g, " ")
    .trim();
}

function normalizeCaps(text: string): string {
  return text
    .split(/(\s+)/)
    .map((tok) => {
      if (tok.length >= 3 && tok === tok.toUpperCase() && /[A-Z]/.test(tok)) {
        if (
          ["UNESCO", "NASA", "WHO", "AIIMS", "RBI", "UPI", "KYC", "PAN", "OTP", "PM", "ISRO", "PIB", "IMD"].includes(
            tok.replace(/[^A-Z]/g, "")
          )
        ) {
          return tok;
        }
        return tok.charAt(0) + tok.slice(1).toLowerCase();
      }
      return tok;
    })
    .join("")
    .replace(/!{2,}/g, "!");
}

function stripChainPhrases(text: string): string {
  return text
    .replace(
      /(?:share|forward)\s+(?:this\s+|it\s+)?(?:in|to|with)\s+(?:at\s+least\s+)?(?:\d+|all|everyone|everybody)[^.!?\n]*[.!?]?/gi,
      ""
    )
    .replace(
      /(?:forwarded?\s+as\s+received|forwarded\s+many\s+times|if\s+you\s+are\s+(?:a\s+)?true\s+indian[^.!?\n]*[.!?]?)/gi,
      ""
    )
    .replace(
      /(?:jaldi|turant|sab)\s+groups?\s+me(?:in)?\s+(?:forward|share|bhejo)[^.!?\n]*[.!?]?/gi,
      ""
    )
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

export function WhatsAppXRayBubble({
  result,
  onRescoreWhatIf,
  rescoring = false,
}: WhatsAppXRayBubbleProps) {
  const { input_summary, fe } = result;
  const [activeSpan, setActiveSpan] = useState<HighlightSpan | null>(null);
  const [sandboxOpen, setSandboxOpen] = useState(false);
  const [draftText, setDraftText] = useState(input_summary.raw_text);

  const forwardedMany = Boolean(input_summary.metadata_cues?.forwarded_many_times);

  const segments = useMemo(
    () => buildHighlightedSegments(input_summary.raw_text || "", fe.spans || []),
    [input_summary.raw_text, fe.spans]
  );

  const applyMutation = (mutated: string) => {
    setDraftText(mutated);
    if (onRescoreWhatIf && mutated.trim()) {
      onRescoreWhatIf(mutated, false);
    }
  };

  const hasMediaNotes =
    Boolean(input_summary.metadata_cues?.vocal_tone_cues) ||
    Boolean(input_summary.metadata_cues?.visual_context_summary) ||
    Boolean(input_summary.metadata_cues?.visual_scene_summary) ||
    Boolean(input_summary.metadata_cues?.pdf_visual_forensics);

  return (
    <div className="flex flex-col gap-4 rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-[var(--foreground)]">Message preview</h3>
          <p className="text-xs text-[var(--muted-foreground)]">
            {getFormatBadge(input_summary.format_type)} · {fe.spans.length} highlighted phrase
            {fe.spans.length === 1 ? "" : "s"}
          </p>
        </div>
      </div>

      {/* WhatsApp Bubble Preview */}
      <div className="wa-chat-bg rounded-xl border border-[var(--border)] p-4">
        <div className="wa-bubble-tail relative ml-2 max-w-full rounded-lg rounded-tl-none bg-white px-3.5 py-2.5 text-[13.5px] leading-relaxed text-slate-900 shadow-xs dark:bg-[#1e2a30] dark:text-slate-100">
          {forwardedMany && (
            <div className="mb-1.5 flex items-center gap-1 text-[11px] italic text-slate-500 dark:text-slate-400">
              <CornerUpRight className="h-3 w-3" />
              <span>Forwarded many times</span>
            </div>
          )}

          <div className="whitespace-pre-wrap break-words">
            {input_summary.raw_text ? (
              segments.map((seg, idx) =>
                seg.span ? (
                  <mark
                    key={idx}
                    onMouseEnter={() => setActiveSpan(seg.span!)}
                    onClick={() => setActiveSpan(seg.span!)}
                    className={cn(
                      "cursor-pointer rounded-xs px-0.5 font-medium transition",
                      getSpanMeta(seg.span.category).highlightClass,
                      activeSpan === seg.span && "ring-1 ring-slate-900/35 dark:ring-white/40"
                    )}
                  >
                    {seg.text}
                  </mark>
                ) : (
                  <span key={idx}>{seg.text}</span>
                )
              )
            ) : (
              <span className="italic text-slate-400">No readable text extracted.</span>
            )}
          </div>

          <div className="mt-2 flex items-center justify-end gap-1 text-[10px] text-slate-400">
            <span>
              {new Date(result.timestamp).toLocaleTimeString([], {
                hour: "2-digit",
                minute: "2-digit",
              })}
            </span>
            <CheckCheck className="h-3.5 w-3.5 text-sky-500" />
          </div>
        </div>

        {/* Highlight Explanation */}
        <div className="mt-3 rounded-lg border border-[var(--border)] bg-[var(--background)]/95 px-3 py-2 text-xs">
          {activeSpan ? (
            <div className="flex items-start justify-between gap-2">
              <p className="text-[var(--foreground)]">
                <span className="font-semibold">{activeSpan.label}:</span> “{activeSpan.text}” —{" "}
                <span className="text-[var(--muted-foreground)]">{activeSpan.reason}</span>
              </p>
              <button
                type="button"
                onClick={() => setActiveSpan(null)}
                className="text-[11px] text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
              >
                Clear
              </button>
            </div>
          ) : (
            <div className="flex items-center gap-2 text-[var(--muted-foreground)]">
              <Sparkles className="h-3.5 w-3.5 flex-shrink-0 text-[var(--accent-blue)]" />
              <span>
                {fe.spans.length > 0
                  ? "Hover or tap any highlighted phrase to see why it was marked."
                  : "No suspicious formatting or urgency phrases highlighted."}
              </span>
            </div>
          )}
        </div>
      </div>

      {/* Media Insights (Voice Tone / Screenshot / Video / PDF) */}
      {hasMediaNotes && (
        <div className="space-y-1.5 rounded-xl bg-[var(--canvas)] px-3.5 py-3 text-xs">
          <div className="font-semibold text-[var(--foreground)]">Media analysis notes</div>
          {Boolean(input_summary.metadata_cues?.vocal_tone_cues) && (
            <p className="text-[var(--muted-foreground)]">
              <span className="font-medium text-[var(--foreground)]">Voice tone:</span>{" "}
              {String(input_summary.metadata_cues.vocal_tone_cues)}
            </p>
          )}
          {Boolean(input_summary.metadata_cues?.visual_context_summary) && (
            <p className="text-[var(--muted-foreground)]">
              <span className="font-medium text-[var(--foreground)]">Image context:</span>{" "}
              {String(input_summary.metadata_cues.visual_context_summary)}
            </p>
          )}
          {Boolean(input_summary.metadata_cues?.visual_scene_summary) && (
            <p className="text-[var(--muted-foreground)]">
              <span className="font-medium text-[var(--foreground)]">Video context:</span>{" "}
              {String(input_summary.metadata_cues.visual_scene_summary)}
            </p>
          )}
          {Boolean(input_summary.metadata_cues?.pdf_visual_forensics) && (
            <p className="text-[var(--muted-foreground)]">
              <span className="font-medium text-[var(--foreground)]">PDF visual check:</span>{" "}
              {String(input_summary.metadata_cues.pdf_visual_forensics)}
            </p>
          )}
        </div>
      )}

      {input_summary.warnings.length > 0 && (
        <div className="rounded-xl border border-amber-200/80 bg-amber-50/60 p-3 text-xs text-amber-800 dark:border-amber-800/50 dark:bg-amber-950/30 dark:text-amber-200">
          {input_summary.warnings.map((w, i) => (
            <div key={i} className="flex items-start gap-2">
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 flex-shrink-0" />
              <span>{w}</span>
            </div>
          ))}
        </div>
      )}

      {/* Calm What-If Sandbox */}
      {onRescoreWhatIf && input_summary.raw_text && (
        <details className="rounded-xl border border-[var(--border)] bg-[var(--canvas)]/60">
          <summary className="flex cursor-pointer items-center gap-2 px-3.5 py-2.5 text-xs font-semibold text-[var(--foreground)]">
            <Wand2 className="h-3.5 w-3.5 text-[var(--accent-blue)]" />
            Test without viral tricks (What-If)
          </summary>
          <div className="border-t border-[var(--border)] p-3.5">
            <p className="text-[11.5px] text-[var(--muted-foreground)]">
              Remove emojis, ALL-CAPS, or chain phrases to see how writing tricks vs. language meaning respond.
            </p>
            <div className="mt-2.5 flex flex-wrap gap-1.5">
              <button
                type="button"
                disabled={rescoring}
                onClick={() => applyMutation(stripEmojis(input_summary.raw_text))}
                className="rounded-lg border border-[var(--border)] bg-[var(--background)] px-2.5 py-1 text-[11px] font-medium text-[var(--foreground)] hover:bg-[var(--muted)] disabled:opacity-50"
              >
                Remove emojis
              </button>
              <button
                type="button"
                disabled={rescoring}
                onClick={() => applyMutation(normalizeCaps(input_summary.raw_text))}
                className="rounded-lg border border-[var(--border)] bg-[var(--background)] px-2.5 py-1 text-[11px] font-medium text-[var(--foreground)] hover:bg-[var(--muted)] disabled:opacity-50"
              >
                Normalize caps
              </button>
              <button
                type="button"
                disabled={rescoring}
                onClick={() => applyMutation(stripChainPhrases(input_summary.raw_text))}
                className="rounded-lg border border-[var(--border)] bg-[var(--background)] px-2.5 py-1 text-[11px] font-medium text-[var(--foreground)] hover:bg-[var(--muted)] disabled:opacity-50"
              >
                Remove chain lines
              </button>
              <button
                type="button"
                disabled={rescoring}
                onClick={() =>
                  applyMutation(stripChainPhrases(normalizeCaps(stripEmojis(input_summary.raw_text))))
                }
                className="inline-flex items-center gap-1 rounded-lg bg-[var(--primary)] px-2.5 py-1 text-[11px] font-semibold text-[var(--primary-foreground)] hover:opacity-90 disabled:opacity-50"
              >
                <RotateCcw className="h-3 w-3" />
                Clean all
              </button>
              <button
                type="button"
                onClick={() => {
                  setDraftText(input_summary.raw_text);
                  setSandboxOpen((v) => !v);
                }}
                className="ml-auto text-[11px] font-medium text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
              >
                {sandboxOpen ? "Hide editor" : "Edit text"}
              </button>
            </div>

            {sandboxOpen && (
              <div className="mt-3 space-y-2">
                <textarea
                  rows={3}
                  value={draftText}
                  onChange={(e) => setDraftText(e.target.value)}
                  className="w-full rounded-lg border border-[var(--border)] bg-[var(--background)] p-2.5 text-xs text-[var(--foreground)] outline-none focus:border-teal-500"
                />
                <button
                  type="button"
                  disabled={rescoring || !draftText.trim()}
                  onClick={() => onRescoreWhatIf(draftText, false)}
                  className="rounded-lg bg-[var(--primary)] px-3 py-1.5 text-xs font-semibold text-[var(--primary-foreground)] hover:opacity-90 disabled:opacity-50"
                >
                  {rescoring ? "Re-checking…" : "Re-check edited text"}
                </button>
              </div>
            )}
          </div>
        </details>
      )}
    </div>
  );
}
