import type { RiskTier } from "../types/api";
import { TIER_META } from "../lib/riskStyles";

interface RiskGaugeProps {
  score: number;
  tier: RiskTier;
  size?: number;
}

export function RiskGauge({ score, tier, size = 126 }: RiskGaugeProps) {
  const clamped = Math.max(0, Math.min(100, score));
  const meta = TIER_META[tier];
  const strokeWidth = 9;
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const arcFraction = 0.75;
  const arcLength = circumference * arcFraction;
  const dashOffset = arcLength * (1 - clamped / 100);

  return (
    <div
      className="relative flex flex-shrink-0 items-center justify-center"
      style={{ width: size, height: size }}
    >
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="rotate-[135deg]">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="currentColor"
          className="text-slate-200/80 dark:text-slate-800"
          strokeWidth={strokeWidth}
          strokeDasharray={`${arcLength} ${circumference}`}
          strokeLinecap="round"
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={meta.color}
          strokeWidth={strokeWidth}
          strokeDasharray={`${arcLength} ${circumference}`}
          strokeDashoffset={dashOffset}
          strokeLinecap="round"
          style={{
            transition: "stroke-dashoffset 0.65s cubic-bezier(0.23, 1, 0.32, 1), stroke 0.25s ease",
          }}
        />
      </svg>

      <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center pt-1">
        <span
          className="font-mono text-[26px] font-bold tracking-tight"
          style={{ color: meta.color }}
        >
          {Math.round(clamped)}
        </span>
        <span className="text-[10px] font-medium uppercase tracking-wider text-[var(--muted-foreground)]">
          Risk score
        </span>
      </div>
    </div>
  );
}
