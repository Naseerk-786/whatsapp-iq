import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ChevronDown, ChevronUp } from "lucide-react";
import type { AnalysisResponse } from "../types/api";
import { formatScore, TIER_META } from "../lib/riskStyles";
import { cn } from "@/lib/utils";

interface FENLPBreakdownProps {
  result: AnalysisResponse;
}

function shortPillar(name: string): string {
  return name
    .replace("Typography & Shouting", "Formatting")
    .replace("Emoji & Visual Spam", "Emoji Spam")
    .replace("Urgency & Chain Coercion", "Urgency")
    .replace("Authority Spoofing", "Authority")
    .replace("Emotional & Scam Intensity", "Fear / Scam")
    .replace("Source & Script Forensics", "Source / Link");
}

export function FENLPBreakdown({ result }: FENLPBreakdownProps) {
  const { fe, nlp, fusion, gemini_forensics } = result;
  const [tableOpen, setTableOpen] = useState(false);

  const radarData = (fe.pillars || []).map((p) => ({
    pillar: shortPillar(p.pillar),
    fullPillar: p.pillar,
    score: p.score_0_100,
  }));

  const shapData = (fe.top_contributors || []).slice(0, 8).map((c) => ({
    name: c.display_name.length > 26 ? `${c.display_name.slice(0, 24)}…` : c.display_name,
    fullName: c.display_name,
    shap: Number(c.shap_value.toFixed(3)),
    value: c.value,
  }));

  const rawEntries = Object.entries(fe.raw_features || {});
  const nlpShort = nlp.model_name.toLowerCase().includes("hing")
    ? "HingMBERT"
    : nlp.model_name.toLowerCase().includes("muril")
      ? "MuRIL"
      : "Transformer";

  return (
    <div className="flex flex-col gap-5 rounded-2xl border border-[var(--border)] bg-[var(--card)] p-5">
      <div>
        <h3 className="text-sm font-semibold text-[var(--foreground)]">
          AI &amp; signal breakdown
        </h3>
        <p className="text-xs text-[var(--muted-foreground)]">
          How 28 engineered writing signals, {nlpShort} language AI, and Gemini combined
        </p>
      </div>

      {/* 4 Calm Score Cards */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-[var(--border)] bg-[var(--canvas)]/70 p-3.5">
          <div className="flex items-center justify-between text-xs text-[var(--muted-foreground)]">
            <span>Writing signals</span>
            <span className="font-mono text-[10.5px]">{Math.round(fusion.fe_weight * 100)}% wt</span>
          </div>
          <div className="mt-1.5 flex items-baseline gap-1">
            <span className="font-mono text-2xl font-bold text-[var(--foreground)]">
              {formatScore(fe.score_0_100)}
            </span>
            <span className="text-xs text-[var(--muted-foreground)]">/100</span>
          </div>
          <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[var(--muted)]">
            <div
              className="h-full rounded-full bg-blue-600 transition-all duration-500"
              style={{ width: `${Math.min(100, Math.max(0, fe.score_0_100))}%` }}
            />
          </div>
          <p className="mt-1.5 text-[11px] text-[var(--muted-foreground)]">
            LightGBM + TF-IDF ({(fe.tfidf_lexical_prob * 100).toFixed(0)}%)
          </p>
        </div>

        <div className="rounded-xl border border-[var(--border)] bg-[var(--canvas)]/70 p-3.5">
          <div className="flex items-center justify-between text-xs text-[var(--muted-foreground)]">
            <span>Language AI</span>
            <span className="font-mono text-[10.5px]">{Math.round(fusion.nlp_weight * 100)}% wt</span>
          </div>
          <div className="mt-1.5 flex items-baseline gap-1">
            <span className="font-mono text-2xl font-bold text-[var(--foreground)]">
              {nlp.available ? formatScore(nlp.score_0_100) : "—"}
            </span>
            <span className="text-xs text-[var(--muted-foreground)]">/100</span>
          </div>
          <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[var(--muted)]">
            <div
              className="h-full rounded-full bg-slate-600 transition-all duration-500 dark:bg-slate-400"
              style={{ width: `${nlp.available ? Math.min(100, Math.max(0, nlp.score_0_100)) : 0}%` }}
            />
          </div>
          <p className="mt-1.5 text-[11px] text-[var(--muted-foreground)]">
            {nlpShort} · {nlp.device.toUpperCase()}
          </p>
        </div>

        <div className="rounded-xl border border-[var(--border)] bg-[var(--canvas)]/70 p-3.5">
          <div className="flex items-center justify-between text-xs text-[var(--muted-foreground)]">
            <span>Gemini AI</span>
            <span className="font-mono text-[10.5px]">Deep</span>
          </div>
          <div className="mt-1.5 flex items-baseline gap-1">
            <span className="font-mono text-2xl font-bold text-[var(--foreground)]">
              {gemini_forensics?.available ? formatScore(gemini_forensics.risk_score_0_100) : "—"}
            </span>
            <span className="text-xs text-[var(--muted-foreground)]">/100</span>
          </div>
          <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[var(--muted)]">
            <div
              className="h-full rounded-full bg-blue-500 transition-all duration-500"
              style={{
                width: `${
                  gemini_forensics?.available
                    ? Math.min(100, Math.max(0, gemini_forensics.risk_score_0_100))
                    : 0
                }%`,
              }}
            />
          </div>
          <p className="mt-1.5 truncate font-mono text-[10.5px] text-[var(--muted-foreground)]">
            {gemini_forensics?.available ? gemini_forensics.model_used : "Offline"}
          </p>
        </div>

        <div className="rounded-xl border border-[var(--border)] bg-[var(--canvas)]/70 p-3.5">
          <div className="flex items-center justify-between text-xs text-[var(--muted-foreground)]">
            <span>Combined score</span>
            <span className={cn("text-[11px] font-semibold", TIER_META[fusion.risk_tier].textClass)}>
              {TIER_META[fusion.risk_tier].shortLabel}
            </span>
          </div>
          <div className="mt-1.5 flex items-baseline gap-1">
            <span
              className="font-mono text-2xl font-bold"
              style={{ color: TIER_META[fusion.risk_tier].color }}
            >
              {formatScore(fusion.final_score_0_100)}
            </span>
            <span className="text-xs text-[var(--muted-foreground)]">/100</span>
          </div>
          <p className="mt-3 text-[11px] text-[var(--muted-foreground)]">
            {fusion.online_override_applied
              ? "Fact-check override applied"
              : fusion.benign_guard_applied
                ? "Benign greeting guard active"
                : "Calibrated meta-fusion"}
          </p>
        </div>
      </div>

      {/* Charts */}
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-xl border border-[var(--border)] bg-[var(--canvas)]/50 p-4">
          <div className="mb-1 text-xs font-semibold text-[var(--foreground)]">
            6 warning categories
          </div>
          <p className="mb-2 text-[11px] text-[var(--muted-foreground)]">
            0 = calm/neutral · 100 = strong viral red flag
          </p>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <RadarChart cx="50%" cy="50%" outerRadius="72%" data={radarData}>
                <PolarGrid stroke="rgba(148,163,184,0.28)" />
                <PolarAngleAxis
                  dataKey="pillar"
                  tick={{ fill: "#64748b", fontSize: 11, fontWeight: 500 }}
                />
                <PolarRadiusAxis
                  angle={30}
                  domain={[0, 100]}
                  tick={{ fill: "#94a3b8", fontSize: 9 }}
                />
                <Radar
                  name="Signal"
                  dataKey="score"
                  stroke="#2563eb"
                  fill="#2563eb"
                  fillOpacity={0.25}
                  strokeWidth={1.75}
                />
                <Tooltip
                  formatter={(v: number) => [`${v.toFixed(0)} / 100`, "Score"]}
                  contentStyle={{ borderRadius: 10, border: "1px solid #e2e8f0", fontSize: 12 }}
                />
              </RadarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-[var(--border)] bg-[var(--canvas)]/50 p-4">
          <div className="mb-1 flex items-center justify-between gap-2">
            <span className="text-xs font-semibold text-[var(--foreground)]">
              Top signals driving score
            </span>
            <span className="text-[11px] text-[var(--muted-foreground)]">
              <span className="font-medium text-rose-600">+risk</span> /{" "}
              <span className="font-medium text-emerald-600">-safe</span>
            </span>
          </div>
          <p className="mb-2 text-[11px] text-[var(--muted-foreground)]">
            TreeSHAP contribution for this specific message
          </p>
          {shapData.length > 0 ? (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={shapData}
                  layout="vertical"
                  margin={{ top: 4, right: 16, left: 4, bottom: 4 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.18)" horizontal={false} />
                  <XAxis type="number" tick={{ fill: "#64748b", fontSize: 10 }} />
                  <YAxis
                    type="category"
                    dataKey="name"
                    width={132}
                    tick={{ fill: "#64748b", fontSize: 10.5 }}
                  />
                  <ReferenceLine x={0} stroke="#94a3b8" strokeWidth={1} />
                  <Tooltip
                    formatter={(v: number) => [v.toFixed(3), "Impact"]}
                    labelFormatter={(_, payload) => {
                      const p = payload?.[0]?.payload as { fullName?: string; value?: number } | undefined;
                      return p ? `${p.fullName} (value=${p.value})` : "";
                    }}
                    contentStyle={{ borderRadius: 10, border: "1px solid #e2e8f0", fontSize: 12 }}
                  />
                  <Bar dataKey="shap" radius={[4, 4, 4, 4]}>
                    {shapData.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={entry.shap >= 0 ? "#e11d48" : "#059669"} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-56 items-center justify-center text-xs text-[var(--muted-foreground)]">
              No strong individual drivers reported.
            </div>
          )}
        </div>
      </div>

      {/* Collapsible 28 Raw Features Table */}
      <div className="rounded-xl border border-[var(--border)]">
        <button
          type="button"
          onClick={() => setTableOpen((v) => !v)}
          className="flex w-full items-center justify-between px-4 py-2.5 text-left text-xs font-medium text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
        >
          <span>View all {rawEntries.length} engineered feature values</span>
          {tableOpen ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
        </button>
        {tableOpen && (
          <div className="max-h-64 overflow-auto border-t border-[var(--border)]">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 bg-[var(--canvas)] text-[10.5px] uppercase tracking-wider text-[var(--muted-foreground)]">
                <tr>
                  <th className="px-4 py-2">Feature</th>
                  <th className="px-4 py-2 text-right">Value</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {rawEntries.map(([k, v]) => (
                  <tr key={k} className={cn(v > 0 && "bg-blue-500/8")}>
                    <td className="px-4 py-1.5 font-mono text-[11px] text-[var(--muted-foreground)]">
                      {k}
                    </td>
                    <td className="px-4 py-1.5 text-right font-mono text-[11px] font-semibold text-[var(--foreground)]">
                      {Number.isInteger(v) ? v : v.toFixed(4)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
