export interface JsonRequestOptions {
  method?: "GET" | "POST";
  body?: unknown;
  signal?: AbortSignal;
  timeoutMs?: number;
  maxRetries?: number;
  retryDelayMs?: number;
  slowThresholdMs?: number;
}

export interface ColdStartStatus {
  waking: boolean;
  attempt: number;
  maxAttempts: number;
  message: string | null;
}

type ColdStartListener = (status: ColdStartStatus) => void;

const TRANSIENT_STATUSES = new Set([502, 503, 504]);
const coldStartListeners = new Set<ColdStartListener>();
const activeWakingMessages = new Map<number, { attempt: number; maxAttempts: number; message: string }>();
let nextRequestId = 1;

function isTestEnvironment(): boolean {
  return (
    typeof process !== "undefined" &&
    (process.env.NODE_ENV === "test" || Boolean(process.env.VITEST))
  );
}

function emitColdStartStatus(): void {
  if (activeWakingMessages.size === 0) {
    const idle: ColdStartStatus = {
      waking: false,
      attempt: 0,
      maxAttempts: 0,
      message: null,
    };
    coldStartListeners.forEach((listener) => listener(idle));
    return;
  }
  const latest = Array.from(activeWakingMessages.values()).at(-1)!;
  const active: ColdStartStatus = {
    waking: true,
    attempt: latest.attempt,
    maxAttempts: latest.maxAttempts,
    message: latest.message,
  };
  coldStartListeners.forEach((listener) => listener(active));
}

export function subscribeColdStartStatus(listener: ColdStartListener): () => void {
  coldStartListeners.add(listener);
  return () => {
    coldStartListeners.delete(listener);
  };
}

async function sleepWithAbort(ms: number, signal?: AbortSignal): Promise<void> {
  if (ms <= 0) return;
  await new Promise<void>((resolve, reject) => {
    if (signal?.aborted) {
      reject(signal.reason instanceof Error ? signal.reason : new Error("Request aborted."));
      return;
    }
    const timer = setTimeout(() => {
      signal?.removeEventListener("abort", onAbort);
      resolve();
    }, ms);
    const onAbort = () => {
      clearTimeout(timer);
      reject(signal?.reason instanceof Error ? signal.reason : new Error("Request aborted."));
    };
    signal?.addEventListener("abort", onAbort, { once: true });
  });
}

async function fetchOnce(
  path: string,
  options: JsonRequestOptions,
  timeoutMs: number,
): Promise<Response> {
  const controller = new AbortController();
  let timedOut = false;

  const onCallerAbort = () => controller.abort(options.signal?.reason);
  if (options.signal) {
    if (options.signal.aborted) {
      controller.abort(options.signal.reason);
    } else {
      options.signal.addEventListener("abort", onCallerAbort, { once: true });
    }
  }

  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  try {
    return await fetch(path, {
      method: options.method ?? "GET",
      credentials: "same-origin",
      cache: "no-store",
      signal: controller.signal,
      headers:
        options.body === undefined
          ? undefined
          : { "Content-Type": "application/json" },
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
  } catch (error) {
    if (timedOut) {
      throw new Error(
        `Request timed out after ${Math.round(timeoutMs / 1000)}s while waiting for backend services.`,
      );
    }
    throw error;
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener("abort", onCallerAbort);
  }
}

export async function requestJson<T>(
  path: string,
  options: JsonRequestOptions = {},
): Promise<T> {
  const method = options.method ?? "GET";
  const inTest = isTestEnvironment();
  const timeoutMs = options.timeoutMs ?? 25_000;
  // Never auto-retry mutating POST requests so form submissions cannot duplicate.
  const maxRetries = options.maxRetries ?? (method === "GET" && !inTest ? 2 : 0);
  const retryDelayMs = options.retryDelayMs ?? 2_000;
  const slowThresholdMs = options.slowThresholdMs ?? (inTest ? 60_000 : 3_000);
  const requestId = nextRequestId++;
  const totalAttempts = maxRetries + 1;

  let slowTimer: ReturnType<typeof setTimeout> | undefined;
  if (slowThresholdMs > 0 && Number.isFinite(slowThresholdMs)) {
    slowTimer = setTimeout(() => {
      if (!activeWakingMessages.has(requestId)) {
        activeWakingMessages.set(requestId, {
          attempt: 1,
          maxAttempts: totalAttempts,
          message:
            "Backend services or database may be waking from sleep (cold start) — waiting for response...",
        });
        emitColdStartStatus();
      }
    }, slowThresholdMs);
  }

  try {
    for (let attempt = 1; attempt <= totalAttempts; attempt += 1) {
      try {
        const response = await fetchOnce(path, options, timeoutMs);

        if (TRANSIENT_STATUSES.has(response.status) && attempt < totalAttempts) {
          const delay = retryDelayMs * 2 ** (attempt - 1);
          activeWakingMessages.set(requestId, {
            attempt: attempt + 1,
            maxAttempts: totalAttempts,
            message: `Backend services waking up (attempt ${attempt + 1}/${totalAttempts}) — retrying automatically...`,
          });
          emitColdStartStatus();
          await sleepWithAbort(delay, options.signal);
          continue;
        }

        let payload: unknown;
        try {
          payload = await response.json();
        } catch {
          throw new Error(
            `The API returned an invalid response (${response.status}).`,
          );
        }

        if (!response.ok) {
          const detail =
            payload && typeof payload === "object" && "detail" in payload
              ? (payload as { detail?: unknown }).detail
              : undefined;
          throw new Error(
            typeof detail === "string"
              ? detail
              : detail === undefined
                ? `Request failed (${response.status}).`
                : JSON.stringify(detail),
          );
        }

        return payload as T;
      } catch (error) {
        if (options.signal?.aborted) {
          throw error;
        }
        const canRetry = attempt < totalAttempts && method === "GET";
        if (!canRetry) {
          throw error;
        }
        const delay = retryDelayMs * 2 ** (attempt - 1);
        activeWakingMessages.set(requestId, {
          attempt: attempt + 1,
          maxAttempts: totalAttempts,
          message: `Backend services waking up (attempt ${attempt + 1}/${totalAttempts}) — retrying automatically...`,
        });
        emitColdStartStatus();
        await sleepWithAbort(delay, options.signal);
      }
    }
    throw new Error("Request failed after maximum retry attempts.");
  } finally {
    if (slowTimer !== undefined) clearTimeout(slowTimer);
    if (activeWakingMessages.delete(requestId)) {
      emitColdStartStatus();
    }
  }
}
