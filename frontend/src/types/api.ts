export type RiskTier = "LOW_RISK" | "CAUTION" | "HIGH_RISK" | "DEBUNKED_ONLINE";

export type InputFormat =
  | "TEXT"
  | "URL"
  | "CHAT_EXPORT"
  | "IMAGE"
  | "AUDIO"
  | "VIDEO"
  | "PDF";

export interface HighlightSpan {
  start: number;
  end: number;
  text: string;
  category: string;
  label: string;
  reason: string;
  severity: "low" | "medium" | "high" | string;
}

export interface FeatureContribution {
  feature: string;
  display_name: string;
  value: number;
  shap_value: number;
  direction: "increases_risk" | "decreases_risk" | "neutral" | string;
}

export interface FEPillarScore {
  pillar: string;
  score_0_100: number;
  triggered_signals: string[];
}

export interface FEResult {
  score_0_100: number;
  probability: number;
  tfidf_lexical_prob: number;
  raw_features: Record<string, number>;
  pillars: FEPillarScore[];
  top_contributors: FeatureContribution[];
  spans: HighlightSpan[];
  model_type: string;
}

export interface NLPResult {
  score_0_100: number;
  probability: number;
  model_name: string;
  device: string;
  confidence: number;
  available: boolean;
}

export interface FusionResult {
  final_score_0_100: number;
  risk_tier: RiskTier;
  flag_reasons: string[];
  explanation: string;
  fe_weight: number;
  nlp_weight: number;
  benign_guard_applied: boolean;
  online_override_applied: boolean;
}

export interface GeminiManipulationTactic {
  name: string;
  severity: "low" | "medium" | "high" | string;
  evidence_quote: string;
  why_it_works: string;
}

export interface GeminiForensicsResult {
  available: boolean;
  model_used: string;
  risk_score_0_100: number;
  verdict_headline: string;
  forensic_summary: string;
  manipulation_tactics: GeminiManipulationTactic[];
  hinglish_translation: string;
  sub_claims: string[];
  is_sarcasm_or_satire: boolean;
  fe_nlp_agreement_note: string;
  polite_reply_english: string;
  polite_reply_hinglish: string;
}

export interface FactCheckEvidence {
  source: string;
  publisher: string;
  title: string;
  verdict: string;
  url: string;
  similarity_score?: number | null;
  published_date: string;
  snippet: string;
}

export interface FactCheckResult {
  ran: boolean;
  status: string;
  distilled_claim: string;
  claim_category: string;
  is_benign_chatter: boolean;
  online_verdict: string;
  summary: string;
  evidence: FactCheckEvidence[];
  search_queries: string[];
  sources_used: string[];
  warnings: string[];
}

export interface NormalizedInput {
  format_type: InputFormat;
  raw_text: string;
  clean_text: string;
  extracted_urls: string[];
  metadata_cues: Record<string, unknown>;
  media_info: Record<string, unknown>;
  warnings: string[];
}

export interface AnalysisResponse {
  request_id: string;
  timestamp: string;
  latency_ms: number;
  input_summary: NormalizedInput;
  fe: FEResult;
  nlp: NLPResult;
  gemini_forensics?: GeminiForensicsResult;
  fusion: FusionResult;
  factcheck: FactCheckResult;
}

export interface ChatMessageFlag {
  index: number;
  timestamp: string;
  sender: string;
  text: string;
  risk_score_0_100: number;
  risk_tier: RiskTier;
  flag_reasons: string[];
  fe_score_0_100: number;
  nlp_score_0_100: number;
  spans: HighlightSpan[];
}

export interface BatchChatResponse {
  request_id: string;
  filename: string;
  total_messages_parsed: number;
  flagged_count: number;
  caution_count: number;
  high_risk_count: number;
  low_risk_count: number;
  anonymized: boolean;
  top_triggers: Array<{ reason: string; count: number }>;
  flagged_messages: ChatMessageFlag[];
  all_messages: ChatMessageFlag[];
  gemini_chat_summary?: string;
  gemini_model_used?: string;
  latency_ms: number;
  warnings: string[];
}

export interface PresetItem {
  id: string;
  title: string;
  bucket: string;
  expected_tier: string;
  forwarded_many_times: boolean;
  text: string;
  note: string;
}

export interface HealthResponse {
  status: string;
  app_name: string;
  version: string;
  device: string;
  cuda_available: boolean;
  gpu_name: string | null;
  vram_allocated_mb: number | null;
  vram_total_mb: number | null;
  models: Record<string, unknown>;
  gemini_configured: boolean;
  google_factcheck_configured: boolean;
  faiss_index_count: number;
  ffmpeg_available: boolean;
}

export interface MetricSet {
  accuracy: number;
  precision: number;
  recall: number;
  f1: number;
  roc_auc: number;
}

export interface BucketBreakdown {
  count: number;
  expected_label: number;
  accuracy: number;
  avg_risk_score: number;
}

export interface EvaluationReport {
  generated_at: string;
  training_seconds: number;
  device_used: string;
  base_transformer: string;
  dataset_sources: string[];
  split_sizes: {
    train: number;
    val: number;
    test: number;
    gold_stress_test: number;
  };
  ablation_test_split: Record<string, MetricSet>;
  ablation_gold_whatsapp_60: Record<string, MetricSet>;
  gold_bucket_breakdown_fusion: Record<string, BucketBreakdown>;
  benign_good_morning_false_positive_rate: number;
  top_fe_importances: Array<{ feature: string; importance: number }>;
  faiss_debunk_count: number;
}
