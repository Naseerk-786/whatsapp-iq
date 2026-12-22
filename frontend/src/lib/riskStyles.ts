import type { HighlightSpan, RiskTier } from "../types/api";

export interface TierMeta {
  label: string;
  shortLabel: string;
  actionAdvice: string;
  color: string;
  ringBg: string;
  accentBarClass: string;
  badgeClass: string;
  bannerClass: string;
  borderClass: string;
  textClass: string;
  dotClass: string;
}

export const TIER_META: Record<RiskTier, TierMeta> = {
  LOW_RISK: {
    label: "Safe to read",
    shortLabel: "Safe",
    actionAdvice:
      "This looks like an everyday message, greeting, or verified notice. No misleading signs were found.",
    color: "#059669",
    ringBg: "rgba(5, 150, 105, 0.12)",
    accentBarClass: "bg-emerald-500",
    badgeClass:
      "bg-emerald-50 text-emerald-700 border-emerald-200/80 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800/60",
    bannerClass: "bg-[var(--card)] border-[var(--border)]",
    borderClass: "border-emerald-200/80 dark:border-emerald-800/50",
    textClass: "text-emerald-700 dark:text-emerald-400",
    dotClass: "bg-emerald-500",
  },
  CAUTION: {
    label: "Pause and verify",
    shortLabel: "Verify",
    actionAdvice:
      "This message uses some viral forwarding cues. Double-check with an official site or trusted news source before sharing.",
    color: "#d97706",
    ringBg: "rgba(217, 119, 6, 0.12)",
    accentBarClass: "bg-amber-500",
    badgeClass:
      "bg-amber-50 text-amber-800 border-amber-200/80 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800/60",
    bannerClass: "bg-[var(--card)] border-[var(--border)]",
    borderClass: "border-amber-200/80 dark:border-amber-800/50",
    textClass: "text-amber-700 dark:text-amber-400",
    dotClass: "bg-amber-500",
  },
  HIGH_RISK: {
    label: "Do not forward",
    shortLabel: "High Risk",
    actionAdvice:
      "Strong hoax or scam patterns detected. Avoid forwarding this message or clicking unfamiliar links.",
    color: "#e11d48",
    ringBg: "rgba(225, 29, 72, 0.12)",
    accentBarClass: "bg-rose-500",
    badgeClass:
      "bg-rose-50 text-rose-700 border-rose-200/80 dark:bg-rose-950/50 dark:text-rose-300 dark:border-rose-800/60",
    bannerClass: "bg-[var(--card)] border-[var(--border)]",
    borderClass: "border-rose-200/80 dark:border-rose-800/50",
    textClass: "text-rose-700 dark:text-rose-400",
    dotClass: "bg-rose-500",
  },
  DEBUNKED_ONLINE: {
    label: "Confirmed false",
    shortLabel: "Debunked",
    actionAdvice:
      "Fact-checkers or global consensus confirm this claim is false. You can share the polite reply below to clarify gently.",
    color: "#dc2626",
    ringBg: "rgba(220, 38, 38, 0.14)",
    accentBarClass: "bg-red-600",
    badgeClass:
      "bg-red-50 text-red-700 border-red-200/90 dark:bg-red-950/60 dark:text-red-300 dark:border-red-800/60",
    bannerClass: "bg-[var(--card)] border-[var(--border)]",
    borderClass: "border-red-200/90 dark:border-red-800/60",
    textClass: "text-red-700 dark:text-red-400",
    dotClass: "bg-red-600",
  },
};

export const SPAN_CATEGORY_META: Record<
  string,
  { label: string; highlightClass: string; chipClass: string; dotColor: string }
> = {
  urgency: {
    label: "Urgency",
    highlightClass:
      "bg-amber-100/90 text-amber-950 border-b border-amber-400 dark:bg-amber-500/20 dark:text-amber-100 dark:border-amber-400/70",
    chipClass:
      "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800/50",
    dotColor: "#d97706",
  },
  authority: {
    label: "Authority",
    highlightClass:
      "bg-violet-100/85 text-violet-950 border-b border-violet-400 dark:bg-violet-500/20 dark:text-violet-100 dark:border-violet-400/70",
    chipClass:
      "bg-violet-50 text-violet-800 border-violet-200 dark:bg-violet-950/40 dark:text-violet-300 dark:border-violet-800/50",
    dotColor: "#7c3aed",
  },
  emotion: {
    label: "Fear / Emotion",
    highlightClass:
      "bg-rose-100/90 text-rose-950 border-b border-rose-400 dark:bg-rose-500/20 dark:text-rose-100 dark:border-rose-400/70",
    chipClass:
      "bg-rose-50 text-rose-800 border-rose-200 dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-800/50",
    dotColor: "#e11d48",
  },
  health: {
    label: "Health Claim",
    highlightClass:
      "bg-pink-100/85 text-pink-950 border-b border-pink-400 dark:bg-pink-500/20 dark:text-pink-100 dark:border-pink-400/70",
    chipClass:
      "bg-pink-50 text-pink-800 border-pink-200 dark:bg-pink-950/40 dark:text-pink-300 dark:border-pink-800/50",
    dotColor: "#db2777",
  },
  scam: {
    label: "Scam / KYC",
    highlightClass:
      "bg-red-100/90 text-red-950 border-b border-red-500 dark:bg-red-500/25 dark:text-red-100 dark:border-red-400/70",
    chipClass:
      "bg-red-50 text-red-800 border-red-200 dark:bg-red-950/40 dark:text-red-300 dark:border-red-800/50",
    dotColor: "#dc2626",
  },
  source: {
    label: "Forward Cue",
    highlightClass:
      "bg-sky-100/85 text-sky-950 border-b border-sky-400 dark:bg-sky-500/20 dark:text-sky-100 dark:border-sky-400/70",
    chipClass:
      "bg-sky-50 text-sky-800 border-sky-200 dark:bg-sky-950/40 dark:text-sky-300 dark:border-sky-800/50",
    dotColor: "#0284c7",
  },
  typography: {
    label: "Formatting",
    highlightClass:
      "bg-slate-200/80 text-slate-900 border-b border-slate-400 dark:bg-slate-700/50 dark:text-slate-100 dark:border-slate-400/70",
    chipClass:
      "bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800/60 dark:text-slate-300 dark:border-slate-700",
    dotColor: "#64748b",
  },
};

export function getSpanMeta(category: string) {
  return (
    SPAN_CATEGORY_META[category] || {
      label: category,
      highlightClass:
        "bg-amber-100/80 text-amber-950 border-b border-amber-400 dark:bg-amber-500/20 dark:text-amber-100",
      chipClass:
        "bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800/60 dark:text-slate-300",
      dotColor: "#d97706",
    }
  );
}

export interface TextSegment {
  text: string;
  span?: HighlightSpan;
}

export function buildHighlightedSegments(rawText: string, spans: HighlightSpan[]): TextSegment[] {
  const nfkcText = rawText.normalize("NFKC");
  if (!spans || spans.length === 0) {
    return [{ text: nfkcText }];
  }

  const ordered = [...spans]
    .filter((s) => s.start >= 0 && s.end > s.start && s.end <= nfkcText.length)
    .sort((a, b) => a.start - b.start);

  const segments: TextSegment[] = [];
  let cursor = 0;
  for (const sp of ordered) {
    if (sp.start < cursor) continue;
    if (sp.start > cursor) {
      segments.push({ text: nfkcText.slice(cursor, sp.start) });
    }
    segments.push({ text: nfkcText.slice(sp.start, sp.end), span: sp });
    cursor = sp.end;
  }
  if (cursor < nfkcText.length) {
    segments.push({ text: nfkcText.slice(cursor) });
  }
  return segments;
}

export function getSourceLabel(source: string): string {
  switch (source) {
    case "ifcn_crawler":
      return "Indian Fact-Checkers";
    case "google_news_rss":
      return "Google News India";
    case "global_factcheck_rss":
      return "Global Fact-Check News";
    case "wikipedia_global":
      return "Wikipedia";
    case "gemini_global_authenticity":
      return "Gemini Global Check";
    case "google_factcheck_api":
      return "Google Fact Check API";
    case "offline_faiss":
      return "Debunk Archive";
    case "gemini_evidence_verifier":
      return "Gemini Verifier";
    case "gemini_claim_triage":
      return "Claim Triage";
    case "gemini_search":
      return "Gemini Search";
    default:
      return source;
  }
}

export function getFormatBadge(format: string): string {
  switch (format) {
    case "IMAGE":
      return "Screenshot";
    case "AUDIO":
      return "Voice Note";
    case "VIDEO":
      return "Video";
    case "PDF":
      return "PDF Document";
    case "URL":
      return "Web Link";
    case "CHAT_EXPORT":
      return "Chat Export";
    default:
      return "Text";
  }
}

export function formatScore(val: number): string {
  return Number.isFinite(val) ? val.toFixed(0) : "0";
}

export function formatVerdictBadge(verdict: string): string {
  const v = verdict.toUpperCase();
  if (v.includes("DEBUNK") || v === "FALSE" || v === "FAKE") {
    return "bg-red-50 text-red-700 border-red-200 dark:bg-red-950/50 dark:text-red-300 dark:border-red-800/60";
  }
  if (v.includes("MISLEAD")) {
    return "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800/60";
  }
  if (v.includes("TRUE") || v.includes("VERIFIED")) {
    return "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800/60";
  }
  return "bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-800/70 dark:text-slate-300 dark:border-slate-700";
}
