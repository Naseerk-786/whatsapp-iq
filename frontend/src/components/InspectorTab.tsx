import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  Check,
  CheckCircle2,
  ClipboardPaste,
  Clock,
  Copy,
  CornerUpRight,
  Globe2,
  Loader2,
  Paperclip,
  Send,
  ShieldAlert,
  ShieldCheck,
  ShieldX,
  UploadCloud,
  X,
} from "lucide-react";
import type { AnalysisResponse, PresetItem } from "../types/api";
import { analyzeText, analyzeUpload } from "../lib/api";
import { readSystemClipboard } from "../lib/clipboard";
import { getFormatBadge, TIER_META } from "../lib/riskStyles";
import { RiskGauge } from "./RiskGauge";
import { WhatsAppXRayBubble } from "./WhatsAppXRayBubble";
import { FENLPBreakdown } from "./FENLPBreakdown";
import { GeminiForensicsPanel } from "./GeminiForensicsPanel";
import { FactCheckPanel } from "./FactCheckPanel";
import { cn } from "@/lib/utils";

interface InspectorTabProps {
  presets: PresetItem[];
  externalResult?: AnalysisResponse | null;
  externalInspectText?: string | null;
  externalInspectFile?: File | null;
  onExternalInspectConsumed?: () => void;
  liveSynced?: boolean;
  onClearResult?: () => void;
  onAnalysisComplete?: (res: AnalysisResponse) => void;
}

type ResultTab = "summary" | "message" | "signals" | "details";

const SUPPORTED_ACCEPT =
  ".txt,.zip,.json,.csv,.png,.jpg,.jpeg,.webp,.bmp,.ogg,.opus,.mp3,.wav,.m4a,.aac,.flac,.mp4,.webm,.mov,.mkv,.avi,.3gp,.pdf";

const PIPELINE_STEPS = [
  "Reading content",
  "Checking viral signals",
  "Analyzing language",
  "Verifying facts",
];

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function InspectorTab({
  presets,
  externalResult,
  externalInspectText,
  externalInspectFile,
  onExternalInspectConsumed,
  onClearResult,
  onAnalysisComplete,
}: InspectorTabProps) {
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [forwardedMany, setForwardedMany] = useState(false);
  const [runFactcheck, setRunFactcheck] = useState(true);
  const [loading, setLoading] = useState(false);
  const [rescoring, setRescoring] = useState(false);
  const [activeStep, setActiveStep] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AnalysisResponse | null>(externalResult ?? null);
  const [resultTab, setResultTab] = useState<ResultTab>("summary");
  const [heroCopied, setHeroCopied] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const resultRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (externalResult === null) {
      setResult(null);
      return;
    }
    if (externalResult && externalResult.request_id !== result?.request_id) {
      setResult(externalResult);
      setResultTab("summary");
    }
  }, [externalResult]);

  useEffect(() => {
    if (externalInspectFile) {
      const f = externalInspectFile;
      onExternalInspectConsumed?.();
      setFile(f);
      setText("");
      void runAnalysis({ overrideFile: f, overrideFc: true });
    } else if (externalInspectText && externalInspectText.trim()) {
      const incoming = externalInspectText;
      onExternalInspectConsumed?.();
      setFile(null);
      setText(incoming);
      setForwardedMany(false);
      void runAnalysis({
        overrideText: incoming,
        overrideFile: null,
        overrideFwd: false,
        overrideFc: true,
      });
    }
  }, [externalInspectText, externalInspectFile]);

  const runAnalysis = async (opts?: {
    overrideText?: string;
    overrideFile?: File | null;
    overrideFwd?: boolean;
    overrideFc?: boolean;
  }) => {
    const targetFile = opts?.overrideFile !== undefined ? opts.overrideFile : file;
    const targetText = opts?.overrideText !== undefined ? opts.overrideText : text;
    const targetFwd = opts?.overrideFwd !== undefined ? opts.overrideFwd : forwardedMany;
    const targetFc = opts?.overrideFc !== undefined ? opts.overrideFc : runFactcheck;

    if (!targetFile && !targetText.trim()) {
      setError("Paste a message or link, or drop a screenshot, voice note, video, or PDF.");
      return;
    }

    setError(null);
    setLoading(true);
    setActiveStep(0);

    const timers = [
      window.setTimeout(() => setActiveStep(1), 350),
      window.setTimeout(() => setActiveStep(2), 900),
      window.setTimeout(() => setActiveStep(targetFc ? 3 : 2), 1600),
    ];

    try {
      let data: AnalysisResponse;
      if (targetFile) {
        data = await analyzeUpload(targetFile, {
          run_factcheck: targetFc,
          anonymize_senders: true,
        });
      } else {
        data = await analyzeText({
          text: targetText,
          run_factcheck: targetFc,
          forwarded_many_times: targetFwd,
        });
      }
      setResult(data);
      setResultTab("summary");
      onAnalysisComplete?.(data);
      window.setTimeout(() => {
        resultRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      }, 60);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not analyze this input.");
    } finally {
      timers.forEach((t) => window.clearTimeout(t));
      setLoading(false);
    }
  };

  const handlePasteClipboard = async () => {
    setError(null);
    try {
      const payload = await readSystemClipboard();
      if (!payload) {
        setError("Your clipboard is empty. Take a screenshot (Win+Shift+S) or copy a message first.");
        return;
      }
      if (payload.kind === "image") {
        setFile(payload.file);
        void runAnalysis({ overrideFile: payload.file, overrideFc: runFactcheck });
      } else {
        setFile(null);
        setText(payload.text);
        void runAnalysis({
          overrideText: payload.text,
          overrideFile: null,
          overrideFc: runFactcheck,
        });
      }
    } catch {
      setError("Click the box below and press Ctrl+V, or use the desktop Sidekick's Paste button.");
    }
  };

  const handleWhatIfRescore = async (newText: string, fwdFlag: boolean) => {
    setRescoring(true);
    setError(null);
    try {
      const data = await analyzeText({
        text: newText,
        run_factcheck: false,
        forwarded_many_times: fwdFlag,
      });
      setResult(data);
      onAnalysisComplete?.(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Re-score failed.");
    } finally {
      setRescoring(false);
    }
  };

  const applyPreset = (p: PresetItem) => {
    setFile(null);
    setText(p.text);
    setForwardedMany(p.forwarded_many_times);
    void runAnalysis({
      overrideText: p.text,
      overrideFile: null,
      overrideFwd: p.forwarded_many_times,
      overrideFc: runFactcheck,
    });
  };

  const onDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    const dropped = e.dataTransfer.files?.[0];
    if (dropped) {
      setFile(dropped);
      setError(null);
    }
  };

  const TierIcon =
    result?.fusion.risk_tier === "DEBUNKED_ONLINE"
      ? ShieldX
      : result?.fusion.risk_tier === "HIGH_RISK"
        ? ShieldAlert
        : result?.fusion.risk_tier === "CAUTION"
          ? AlertCircle
          : ShieldCheck;

  const heroReplyText =
    result?.gemini_forensics?.polite_reply_hinglish ||
    result?.gemini_forensics?.polite_reply_english ||
    "";

  const copyHeroReply = async () => {
    if (!heroReplyText) return;
    try {
      await navigator.clipboard.writeText(heroReplyText);
      setHeroCopied(true);
      window.setTimeout(() => setHeroCopied(false), 2000);
    } catch {
      // ignore
    }
  };

  const factcheckLabel = result
    ? result.factcheck.ran
      ? result.factcheck.is_benign_chatter
        ? "Everyday chat"
        : result.factcheck.online_verdict.replace(/_/g, " ").toLowerCase()
      : "Skipped"
    : "—";

  return (
    <div className="space-y-6">
      {/* Clean Composer Card */}
      <section className="rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5 shadow-[var(--primitive-shadow-raised)]">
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
          onDrop={onDrop}
          className={cn(
            "rounded-xl border transition-colors",
            dragActive
              ? "border-blue-500 bg-blue-500/10"
              : "border-[var(--border)] bg-[var(--background)]"
          )}
        >
          {file ? (
            <div className="flex flex-wrap items-center justify-between gap-3 p-4">
              <div className="flex items-center gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--muted)] text-[var(--accent-blue)]">
                  <UploadCloud className="h-5 w-5" />
                </div>
                <div>
                  <div className="text-sm font-semibold text-[var(--foreground)]">{file.name}</div>
                  <div className="font-mono text-xs text-[var(--muted-foreground)]">
                    {formatFileSize(file.size)} · Ready to check
                  </div>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setFile(null)}
                className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] bg-[var(--background)] px-2.5 py-1.5 text-xs font-medium text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
              >
                <X className="h-3.5 w-3.5" />
                Remove
              </button>
            </div>
          ) : (
            <textarea
              rows={3}
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Paste a WhatsApp message or link here — or drop a screenshot, voice note, video, PDF, or chat export…"
              className="w-full resize-y bg-transparent px-4 py-3.5 text-sm leading-relaxed text-[var(--foreground)] placeholder:text-[var(--muted-foreground)] focus:outline-none"
            />
          )}

          {/* Quiet Action Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border)] px-3.5 py-2.5">
            <div className="flex flex-wrap items-center gap-2">
              <input
                ref={fileInputRef}
                type="file"
                accept={SUPPORTED_ACCEPT}
                className="hidden"
                onChange={(e) => {
                  const picked = e.target.files?.[0];
                  if (picked) {
                    setFile(picked);
                    setError(null);
                  }
                  e.target.value = "";
                }}
              />
              <button
                type="button"
                onClick={() => void handlePasteClipboard()}
                disabled={loading}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--background)] px-3 py-1.5 text-xs font-medium text-[var(--foreground)] transition hover:bg-[var(--muted)] disabled:opacity-50"
              >
                <ClipboardPaste className="h-3.5 w-3.5 text-[var(--muted-foreground)]" />
                Paste
              </button>
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--background)] px-3 py-1.5 text-xs font-medium text-[var(--foreground)] transition hover:bg-[var(--muted)]"
              >
                <Paperclip className="h-3.5 w-3.5 text-[var(--muted-foreground)]" />
                Attach file
              </button>

              {!file && (
                <label className="ml-1 inline-flex cursor-pointer items-center gap-1.5 text-xs text-[var(--muted-foreground)] hover:text-[var(--foreground)]">
                  <input
                    type="checkbox"
                    checked={forwardedMany}
                    onChange={(e) => setForwardedMany(e.target.checked)}
                    className="h-3.5 w-3.5 rounded accent-blue-600"
                  />
                  <CornerUpRight className="h-3 w-3" />
                  Forwarded many times
                </label>
              )}

              <label className="ml-1 inline-flex cursor-pointer items-center gap-1.5 text-xs text-[var(--muted-foreground)] hover:text-[var(--foreground)]">
                <input
                  type="checkbox"
                  checked={runFactcheck}
                  onChange={(e) => setRunFactcheck(e.target.checked)}
                  className="h-3.5 w-3.5 rounded accent-blue-600"
                />
                <Globe2 className="h-3 w-3" />
                Live fact-check
              </label>
            </div>

            <button
              type="button"
              disabled={loading}
              onClick={() => void runAnalysis()}
              className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-4 py-2 text-xs font-semibold text-[var(--primary-foreground)] transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {loading ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  Checking…
                </>
              ) : (
                <>
                  <Send className="h-3.5 w-3.5" />
                  Check message
                </>
              )}
            </button>
          </div>
        </div>

        {/* Subtle Progress Row */}
        {loading && (
          <div className="mt-3.5 grid gap-2 sm:grid-cols-4">
            {PIPELINE_STEPS.map((label, idx) => {
              const skipped = idx === 3 && !runFactcheck;
              const done = idx < activeStep && !skipped;
              const current = idx === activeStep && !skipped;
              return (
                <div
                  key={label}
                  className={cn(
                    "flex items-center gap-2 rounded-lg border px-3 py-2 text-xs font-medium transition-colors",
                    done &&
                      "border-emerald-200/80 bg-emerald-50/60 text-emerald-700 dark:border-emerald-800/50 dark:bg-emerald-950/30 dark:text-emerald-300",
                    current &&
                      "border-blue-500/50 bg-blue-500/10 text-blue-500 dark:text-blue-300",
                    !done && !current && "border-[var(--border)] bg-[var(--canvas)] text-[var(--muted-foreground)]"
                  )}
                >
                  {done ? (
                    <CheckCircle2 className="h-3.5 w-3.5 flex-shrink-0 text-emerald-600" />
                  ) : current ? (
                    <Loader2 className="h-3.5 w-3.5 flex-shrink-0 animate-spin text-blue-500" />
                  ) : (
                    <span className="h-1.5 w-1.5 flex-shrink-0 rounded-full bg-current opacity-40" />
                  )}
                  <span className="truncate">{skipped ? "Fact-check off" : label}</span>
                </div>
              );
            })}
          </div>
        )}

        {error && (
          <div className="mt-3 flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50/70 px-3.5 py-2.5 text-xs text-rose-700 dark:border-rose-800/60 dark:bg-rose-950/40 dark:text-rose-200">
            <AlertCircle className="h-4 w-4 flex-shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* Compact Single-Row Sample Pills */}
        {presets.length > 0 && (
          <div className="mt-3.5 flex flex-wrap items-center gap-1.5">
            <span className="mr-1 text-[11px] font-medium text-[var(--muted-foreground)]">
              Try sample:
            </span>
            {presets.map((p) => (
              <button
                key={p.id}
                type="button"
                disabled={loading}
                onClick={() => applyPreset(p)}
                className="rounded-full border border-[var(--border)] bg-[var(--background)] px-2.5 py-1 text-[11.5px] font-medium text-[var(--muted-foreground)] transition hover:border-blue-500/40 hover:text-[var(--foreground)] disabled:opacity-50"
              >
                {p.title}
              </button>
            ))}
          </div>
        )}
      </section>

      {/* Calm Structured Findings Canvas */}
      {result && (
        <div ref={resultRef} className="space-y-5 animate-fade-up">
          {/* 1. Calm Hero Verdict Card */}
          <section className="relative overflow-hidden rounded-2xl border border-[var(--border)] bg-[var(--card)] shadow-[var(--primitive-shadow-raised)]">
            <div
              className={cn(
                "absolute inset-y-0 left-0 w-1",
                TIER_META[result.fusion.risk_tier].accentBarClass
              )}
            />
            <div className="p-6 pl-7">
              <div className="flex flex-col items-center gap-6 sm:flex-row sm:items-center">
                <RiskGauge score={result.fusion.final_score_0_100} tier={result.fusion.risk_tier} />

                <div className="min-w-0 flex-1 text-center sm:text-left">
                  <div className="flex flex-wrap items-center justify-center gap-2 sm:justify-start">
                    <span
                      className={cn(
                        "inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold",
                        TIER_META[result.fusion.risk_tier].badgeClass
                      )}
                    >
                      <TierIcon className="h-3.5 w-3.5" />
                      {TIER_META[result.fusion.risk_tier].label}
                    </span>
                    <span className="inline-flex items-center gap-1 text-xs text-[var(--muted-foreground)]">
                      <span>{getFormatBadge(result.input_summary.format_type)}</span>
                      <span>·</span>
                      <Clock className="h-3 w-3" />
                      <span className="font-mono">{(result.latency_ms / 1000).toFixed(1)}s</span>
                    </span>
                    <button
                      type="button"
                      onClick={() => {
                        setResult(null);
                        setFile(null);
                        setText("");
                        onClearResult?.();
                      }}
                      className="ml-auto inline-flex items-center gap-1 rounded-lg border border-[var(--border)] bg-[var(--background)] px-2.5 py-1 text-[11px] font-medium text-[var(--muted-foreground)] transition hover:bg-[var(--muted)] hover:text-[var(--foreground)]"
                    >
                      <X className="h-3 w-3" />
                      Clear
                    </button>
                  </div>

                  <h2 className="mt-2.5 text-lg font-bold tracking-tight text-[var(--foreground)] sm:text-xl">
                    {result.gemini_forensics?.verdict_headline || result.fusion.explanation}
                  </h2>

                  <p className="mt-1.5 text-sm leading-relaxed text-[var(--muted-foreground)]">
                    {TIER_META[result.fusion.risk_tier].actionAdvice}
                  </p>

                  {heroReplyText && (
                    <div className="mt-3.5 flex flex-wrap items-center justify-center gap-2 sm:justify-start">
                      <button
                        type="button"
                        onClick={() => void copyHeroReply()}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--primary)] px-3 py-1.5 text-xs font-semibold text-[var(--primary-foreground)] transition hover:opacity-90"
                      >
                        {heroCopied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                        {heroCopied ? "Polite reply copied" : "Copy polite family reply"}
                      </button>
                    </div>
                  )}
                </div>
              </div>

              {/* Quiet 3-Metric Summary Strip */}
              <div className="mt-5 grid gap-3 border-t border-[var(--border)] pt-4 sm:grid-cols-3">
                <div className="flex items-center justify-between rounded-xl bg-[var(--canvas)] px-3.5 py-2.5">
                  <span className="text-xs text-[var(--muted-foreground)]">Writing signals</span>
                  <span className="font-mono text-sm font-semibold text-[var(--foreground)]">
                    {Math.round(result.fe.score_0_100)}
                    <span className="text-xs font-normal text-[var(--muted-foreground)]">/100</span>
                  </span>
                </div>
                <div className="flex items-center justify-between rounded-xl bg-[var(--canvas)] px-3.5 py-2.5">
                  <span className="text-xs text-[var(--muted-foreground)]">Language AI</span>
                  <span className="font-mono text-sm font-semibold text-[var(--foreground)]">
                    {result.nlp.available ? Math.round(result.nlp.score_0_100) : "—"}
                    <span className="text-xs font-normal text-[var(--muted-foreground)]">/100</span>
                  </span>
                </div>
                <div className="flex items-center justify-between rounded-xl bg-[var(--canvas)] px-3.5 py-2.5">
                  <span className="text-xs text-[var(--muted-foreground)]">Fact-check</span>
                  <span className="truncate text-xs font-semibold capitalize text-[var(--foreground)]">
                    {factcheckLabel}
                  </span>
                </div>
              </div>
            </div>
          </section>

          {/* 2. Calm Segmented Tabs (Progressive Disclosure — Zero Overwhelm) */}
          <div className="flex flex-wrap items-center gap-1 rounded-xl border border-[var(--border)] bg-[var(--card)] p-1">
            {(
              [
                { id: "summary", label: "Summary & Proof" },
                { id: "message", label: "Message & Red Flags" },
                { id: "signals", label: "AI Signal Charts" },
                { id: "details", label: "Details" },
              ] as Array<{ id: ResultTab; label: string }>
            ).map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setResultTab(t.id)}
                className={cn(
                  "flex-1 rounded-lg px-3 py-2 text-xs font-semibold transition sm:flex-initial sm:px-4",
                  resultTab === t.id
                    ? "bg-[var(--muted)] text-[var(--foreground)] shadow-xs"
                    : "text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
                )}
              >
                {t.label}
              </button>
            ))}
          </div>

          {/* Tab 1: Summary & Fact-Check Proof (Default Calm View) */}
          {resultTab === "summary" && (
            <div className="space-y-5 animate-fade-up">
              <GeminiForensicsPanel forensics={result.gemini_forensics} mode="summary" />
              <FactCheckPanel factcheck={result.factcheck} />
            </div>
          )}

          {/* Tab 2: Highlighted Message, Media Notes, Manipulation Tactics & What-If */}
          {resultTab === "message" && (
            <div className="grid gap-5 lg:grid-cols-12 animate-fade-up">
              <div className="lg:col-span-6">
                <WhatsAppXRayBubble
                  result={result}
                  onRescoreWhatIf={handleWhatIfRescore}
                  rescoring={rescoring}
                />
              </div>
              <div className="space-y-5 lg:col-span-6">
                <GeminiForensicsPanel forensics={result.gemini_forensics} mode="tactics" />
                {result.fusion.flag_reasons.length > 0 && (
                  <div className="rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5">
                    <h3 className="text-sm font-semibold text-[var(--foreground)]">
                      Key signals noticed
                    </h3>
                    <ul className="mt-3 space-y-2 text-xs text-[var(--muted-foreground)]">
                      {result.fusion.flag_reasons.map((r, i) => (
                        <li
                          key={i}
                          className="flex items-start gap-2.5 rounded-lg bg-[var(--canvas)] px-3 py-2 text-[var(--foreground)]"
                        >
                          <span
                            className={cn(
                              "mt-1.5 h-1.5 w-1.5 flex-shrink-0 rounded-full",
                              TIER_META[result.fusion.risk_tier].dotClass
                            )}
                          />
                          <span>{r}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Tab 3: Interactive FE + NLP + SHAP Charts */}
          {resultTab === "signals" && (
            <div className="animate-fade-up">
              <FENLPBreakdown result={result} />
            </div>
          )}

          {/* Tab 4: Technical Details */}
          {resultTab === "details" && (
            <div className="space-y-4 rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5 animate-fade-up">
              <h3 className="text-sm font-semibold text-[var(--foreground)]">
                Technical &amp; format details
              </h3>
              <dl className="grid gap-3 text-xs sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded-xl bg-[var(--canvas)] p-3">
                  <dt className="text-[var(--muted-foreground)]">Request ID</dt>
                  <dd className="mt-1 font-mono font-semibold text-[var(--foreground)]">
                    {result.request_id}
                  </dd>
                </div>
                <div className="rounded-xl bg-[var(--canvas)] p-3">
                  <dt className="text-[var(--muted-foreground)]">Format</dt>
                  <dd className="mt-1 font-semibold text-[var(--foreground)]">
                    {result.input_summary.format_type}
                  </dd>
                </div>
                <div className="rounded-xl bg-[var(--canvas)] p-3">
                  <dt className="text-[var(--muted-foreground)]">NLP Model</dt>
                  <dd className="mt-1 truncate font-mono text-[11px] font-semibold text-[var(--foreground)]">
                    {result.nlp.model_name}
                  </dd>
                </div>
                <div className="rounded-xl bg-[var(--canvas)] p-3">
                  <dt className="text-[var(--muted-foreground)]">Gemini Model</dt>
                  <dd className="mt-1 font-mono text-[11px] font-semibold text-[var(--foreground)]">
                    {result.gemini_forensics?.model_used || "Offline"}
                  </dd>
                </div>
              </dl>

              {result.input_summary.extracted_urls.length > 0 && (
                <div>
                  <div className="mb-1.5 text-xs font-semibold text-[var(--foreground)]">
                    Extracted links ({result.input_summary.extracted_urls.length})
                  </div>
                  <div className="space-y-1">
                    {result.input_summary.extracted_urls.map((u) => (
                      <div
                        key={u}
                        className="break-all rounded-lg bg-[var(--canvas)] px-3 py-1.5 font-mono text-[11px] text-[var(--muted-foreground)]"
                      >
                        {u}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <details className="rounded-xl border border-[var(--border)]">
                <summary className="cursor-pointer px-3.5 py-2.5 text-xs font-semibold text-[var(--muted-foreground)] hover:text-[var(--foreground)]">
                  Raw adapter metadata (JSON)
                </summary>
                <pre className="max-h-64 overflow-auto border-t border-[var(--border)] bg-[var(--canvas)] p-3 font-mono text-[11px] text-[var(--muted-foreground)]">
                  {JSON.stringify(
                    {
                      metadata_cues: result.input_summary.metadata_cues,
                      media_info: result.input_summary.media_info,
                    },
                    null,
                    2
                  )}
                </pre>
              </details>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
