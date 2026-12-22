import type {
  Benchmark,
  BenchmarkMetadata,
  Run,
  RunValues,
  SparqlEntry,
  ToolParameter,
} from './models';
import type { BenchmarkPlatform, PlatformMetadata } from './platform';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(path, options);
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    throw new Error(payload?.detail || `Request failed (${response.status})`);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

const metadataCache = new Map<string, Promise<BenchmarkMetadata>>();

function cachedMetadata(key: string, path: string): Promise<BenchmarkMetadata> {
  let pending = metadataCache.get(key);
  if (!pending) {
    pending = request<BenchmarkMetadata>(path).catch((error) => {
      metadataCache.delete(key);
      throw error;
    });
    metadataCache.set(key, pending);
  }
  return pending;
}

const platformCache = new Map<string, Promise<BenchmarkPlatform>>();

function cachedPlatform(url: string): Promise<BenchmarkPlatform> {
  let pending = platformCache.get(url);
  if (!pending) {
    pending = request<BenchmarkPlatform>(
      `/api/benchmark-platform-metadata?benchmark_url=${encodeURIComponent(url)}`,
    ).catch((error) => {
      platformCache.delete(url);
      throw error;
    });
    platformCache.set(url, pending);
  }
  return pending;
}

// The benchmark's geometry picture, as a local object URL (null when there is none).
const geometryCache = new Map<string, Promise<string | null>>();

function cachedGeometry(url: string): Promise<string | null> {
  let pending = geometryCache.get(url);
  if (!pending) {
    pending = fetch(`/api/benchmark-geometry?benchmark_url=${encodeURIComponent(url)}`)
      .then(async (response) => {
        if (!response.ok) return null;
        const blob = await response.blob();
        return blob.type.startsWith('image/') ? URL.createObjectURL(blob) : null;
      })
      .catch(() => {
        geometryCache.delete(url);
        return null;
      });
    geometryCache.set(url, pending);
  }
  return pending;
}

export const api = {
  geometry: (benchmarkUrl: string) => cachedGeometry(benchmarkUrl),
  benchmarkPlatform: (url: string) => cachedPlatform(url),
  benchmarks: (refresh = false) =>
    request<{ items: Benchmark[]; count: number }>(
      `/api/benchmarks${refresh ? '?refresh=true' : ''}`,
    ),
  runs: (refresh = false) =>
    request<{ items: Run[]; count: number }>(`/api/runs${refresh ? '?refresh=true' : ''}`),
  runValues: (runId: string) =>
    request<RunValues>(`/api/run-values?run_id=${encodeURIComponent(runId)}`),
  benchmarkMetadata: (url: string) =>
    cachedMetadata(url, `/api/benchmark-metadata?benchmark_url=${encodeURIComponent(url)}`),
  toolParameters: (runId: string) =>
    request<{ items: ToolParameter[] }>(`/api/tool-parameters?run_id=${encodeURIComponent(runId)}`),
  platformMetadata: (runId: string) =>
    request<PlatformMetadata>(`/api/platform-metadata?run_id=${encodeURIComponent(runId)}`),
  sparqlLog: () => request<{ items: SparqlEntry[]; count: number }>('/api/sparql-log'),
  clearSparqlLog: () => request<void>('/api/sparql-log', { method: 'DELETE' }),
};
