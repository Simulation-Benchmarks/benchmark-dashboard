import { resourceLabel } from './formatters';
import type { Benchmark, Run } from './models';
import { softwareName } from './softwareStyle';

export interface BenchmarkGroup {
  key: string;
  rows: Benchmark[];
}

const versionCollator = new Intl.Collator(undefined, { numeric: true, sensitivity: 'base' });

function benchmarkName(benchmark: Benchmark): string {
  const title = benchmark.benchmark_title.trim();
  const versionSuffix = benchmark.version ? ` (version ${benchmark.version})` : '';
  return (
    (versionSuffix && title.endsWith(versionSuffix)
      ? title.slice(0, -versionSuffix.length)
      : title) ||
    benchmark.benchmark_url ||
    resourceLabel(benchmark.repo)
  );
}

export function groupBenchmarks(benchmarks: Benchmark[]): BenchmarkGroup[] {
  const groups = new Map<string, Benchmark[]>();
  for (const benchmark of benchmarks) {
    const key = benchmarkName(benchmark);
    const rows = groups.get(key) || [];
    rows.push(benchmark);
    groups.set(key, rows);
  }
  return [...groups.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([key, rows]) => ({
      key,
      rows: rows.sort((a, b) => {
        if (!a.version) return b.version ? 1 : 0;
        if (!b.version) return -1;
        return versionCollator.compare(b.version, a.version);
      }),
    }));
}

export function filterBenchmarks(benchmarks: Benchmark[], search: string): Benchmark[] {
  const term = search.trim().toLocaleLowerCase();
  if (!term) return benchmarks;
  return benchmarks.filter((benchmark) =>
    [benchmark.benchmark_title, benchmark.version, benchmark.description, benchmark.repo].some(
      (value) => value?.toLocaleLowerCase().includes(term),
    ),
  );
}

export function jupyterUrl(repository: string | null): string | null {
  const name = repository
    ?.replace(/\/$/, '')
    .split('/')
    .at(-1)
    ?.replace(/\.git$/, '');
  return name
    ? `https://hub.nfdi-jupyter.de/v2/gh/Simulation-Benchmarks/${encodeURIComponent(name)}/HEAD`
    : null;
}

export interface SoftwareSummary {
  name: string;
  versions: string[];
}

/** Software with published runs for one benchmark URL, newest versions first. */
export function benchmarkSoftware(runs: Run[], benchmarkUrl: string): SoftwareSummary[] {
  const bySoftware = new Map<string, Set<string>>();
  for (const run of runs) {
    if (run.benchmark_url !== benchmarkUrl) continue;
    const name = softwareName(run);
    const versions = bySoftware.get(name) || new Set<string>();
    if (run.software_version) versions.add(run.software_version);
    bySoftware.set(name, versions);
  }
  return [...bySoftware.entries()]
    .sort(([a], [b]) => a.localeCompare(b, undefined, { sensitivity: 'base' }))
    .map(([name, versions]) => ({
      name,
      versions: [...versions].sort((a, b) => versionCollator.compare(b, a)),
    }));
}

/**
 * Benchmark groups matching a search term in their title, description, version or repository,
 * or in the name or version of software that has published runs for them. Title matches first.
 */
export function searchBenchmarkGroups(
  groups: BenchmarkGroup[],
  runs: Run[],
  search: string,
): BenchmarkGroup[] {
  const term = search.trim().toLocaleLowerCase();
  if (!term) return groups;
  const has = (value?: string | null) => Boolean(value?.toLocaleLowerCase().includes(term));
  const scored = groups
    .map((group) => {
      const urls = new Set(group.rows.map((row) => row.benchmark_url));
      const groupRuns = runs.filter((run) => urls.has(run.benchmark_url));
      const score = has(group.key)
        ? 3
        : group.rows.some((row) => [row.description, row.version, row.repo].some(has))
          ? 2
          : groupRuns.some((run) => has(run.software_name) || has(run.software_version))
            ? 1
            : 0;
      return { group, score };
    })
    .filter((item) => item.score > 0);
  return scored.sort((a, b) => b.score - a.score).map((item) => item.group);
}
