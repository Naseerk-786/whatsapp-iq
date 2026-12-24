import type {
  AnalysisResponse,
  BatchChatResponse,
  EvaluationReport,
  HealthResponse,
  PresetItem,
} from "../types/api";

const STORAGE_KEY = "whatsapp_iq_api_base_url";

export function getDefaultApiBaseUrl(): string {
  return (import.meta.env.VITE_API_BASE_URL || "").trim().replace(/\/+$/, "");
}

export function getSavedApiBaseUrl(): string {
  try {
    return (localStorage.getItem(STORAGE_KEY) || "").trim().replace(/\/+$/, "");
  } catch {
    return "";
  }
}

export function getApiBaseUrl(): string {
  return getSavedApiBaseUrl() || getDefaultApiBaseUrl();
}

export function setApiBaseUrl(url: string): void {
  try {
    const clean = url.trim().replace(/\/+$/, "");
    if (clean) {
      localStorage.setItem(STORAGE_KEY, clean);
    } else {
      localStorage.removeItem(STORAGE_KEY);
    }
  } catch {
    // ignore storage quota errors
  }
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const data = (await res.json()) as { detail?: string };
      if (data?.detail) detail = data.detail;
    } catch {
      const txt = await res.text().catch(() => "");
      if (txt) detail = txt.slice(0, 200);
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

async function fetchWithTimeout(
  url: string,
  init: RequestInit = {},
  timeoutMs = 30000
): Promise<Response> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, { ...init, signal: controller.signal });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new Error("The check timed out. Please try again.");
    }
    throw err;
  } finally {
    window.clearTimeout(timer);
  }
}

export async function getHealth(base = getApiBaseUrl()): Promise<HealthResponse> {
  const res = await fetchWithTimeout(`${base}/api/v1/health`, {}, 8000);
  return handleResponse<HealthResponse>(res);
}

export async function getPresets(base = getApiBaseUrl()): Promise<PresetItem[]> {
  const res = await fetchWithTimeout(`${base}/api/v1/presets`, {}, 8000);
  return handleResponse<PresetItem[]>(res);
}

export async function getModelMetrics(base = getApiBaseUrl()): Promise<EvaluationReport> {
  const res = await fetchWithTimeout(`${base}/api/v1/model-metrics`, {}, 8000);
  return handleResponse<EvaluationReport>(res);
}

export async function getHistory(limit = 15, base = getApiBaseUrl()): Promise<AnalysisResponse[]> {
  const res = await fetchWithTimeout(`${base}/api/v1/history?limit=${limit}`, {}, 8000);
  return handleResponse<AnalysisResponse[]>(res);
}

export async function clearHistory(base = getApiBaseUrl()): Promise<{ cleared: number }> {
  const res = await fetchWithTimeout(`${base}/api/v1/history`, { method: "DELETE" }, 8000);
  return handleResponse<{ cleared: number }>(res);
}

export async function getHistoryItem(
  requestId: string,
  base = getApiBaseUrl()
): Promise<AnalysisResponse> {
  const res = await fetchWithTimeout(`${base}/api/v1/history/${encodeURIComponent(requestId)}`, {}, 8000);
  return handleResponse<AnalysisResponse>(res);
}

export async function analyzeText(
  payload: {
    text: string;
    run_factcheck?: boolean;
    forwarded_many_times?: boolean;
  },
  base = getApiBaseUrl()
): Promise<AnalysisResponse> {
  const res = await fetchWithTimeout(
    `${base}/api/v1/analyze/text`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text: payload.text,
        run_factcheck: payload.run_factcheck ?? true,
        forwarded_many_times: payload.forwarded_many_times ?? false,
      }),
    },
    30000
  );
  return handleResponse<AnalysisResponse>(res);
}

export async function analyzeUpload(
  file: File,
  options: { run_factcheck?: boolean; anonymize_senders?: boolean } = {},
  base = getApiBaseUrl()
): Promise<AnalysisResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("run_factcheck", String(options.run_factcheck ?? true));
  form.append("anonymize_senders", String(options.anonymize_senders ?? true));
  const res = await fetchWithTimeout(
    `${base}/api/v1/analyze/upload`,
    {
      method: "POST",
      body: form,
    },
    35000
  );
  return handleResponse<AnalysisResponse>(res);
}

export async function analyzeBatchChat(
  file: File,
  options: { anonymize_senders?: boolean; max_messages?: number } = {},
  base = getApiBaseUrl()
): Promise<BatchChatResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("anonymize_senders", String(options.anonymize_senders ?? true));
  form.append("max_messages", String(options.max_messages ?? 200));
  const res = await fetchWithTimeout(
    `${base}/api/v1/analyze/batch-chat`,
    {
      method: "POST",
      body: form,
    },
    45000
  );
  return handleResponse<BatchChatResponse>(res);
}
