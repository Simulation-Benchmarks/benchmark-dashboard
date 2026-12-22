<script setup lang="ts">
import BenchmarkTags from './BenchmarkTags.vue';
import { computed, ref, watch } from 'vue';
import Button from 'primevue/button';
import ProgressSpinner from 'primevue/progressspinner';
import { siJupyter } from 'simple-icons';
import {
  benchmarkSoftware,
  groupBenchmarks,
  jupyterUrl,
  searchBenchmarkGroups,
  type BenchmarkGroup,
} from '../lib/catalog';
import { repositoryUrl } from '../lib/formatters';
import type { Benchmark, BenchmarkMetadata, Run } from '../lib/models';
import { api } from '../lib/api';
import { texText } from '../lib/math';
import { isEmpty, rows, show, text, type PlatformValue } from '../lib/platform';
import GeometryFigure from './GeometryFigure.vue';
import { href, navigate, type CompareTab } from '../lib/router';
import { softwareStyles } from '../lib/softwareStyle';

const props = defineProps<{
  benchmarks: Benchmark[];
  runs: Run[];
  query: string;
  loading: boolean;
  refreshing: boolean;
  error: string;
}>();
const emit = defineEmits<{ refresh: [] }>();
const search = ref(props.query);
const expanded = ref<string[]>([]);
const metadata = ref(new Map<string, BenchmarkMetadata | 'loading' | 'error'>());
const platform = ref(new Map<string, Record<string, PlatformValue>>());

const allGroups = computed(() => groupBenchmarks(props.benchmarks));
const groups = computed(() => searchBenchmarkGroups(allGroups.value, props.runs, search.value));
const resultLine = computed(() =>
  search.value.trim()
    ? `${groups.value.length} of ${allGroups.value.length} benchmarks match, most relevant first`
    : '',
);

watch(
  () => props.query,
  (value) => (search.value = value),
);
let searchTimer: number | undefined;
watch(search, (value) => {
  window.clearTimeout(searchTimer);
  searchTimer = window.setTimeout(
    () => navigate({ name: 'benchmarks', query: value.trim() }, true),
    300,
  );
});
// A search that leaves one benchmark opens its preview.
watch(
  groups,
  (value) => {
    if (search.value.trim() && value.length === 1) expanded.value = [value[0].key];
  },
  { immediate: true },
);

const latest = (group: BenchmarkGroup) => group.rows[0];
const submissions = (benchmark: Benchmark) =>
  props.runs.filter((run) => run.benchmark_url === benchmark.benchmark_url).length;

function toggle(group: BenchmarkGroup): void {
  const open = !expanded.value.includes(group.key);
  expanded.value = open
    ? [...expanded.value, group.key]
    : expanded.value.filter((key) => key !== group.key);
  if (open) {
    void loadMetadata(latest(group));
    void loadPlatform(latest(group));
  }
}

async function loadMetadata(benchmark: Benchmark): Promise<void> {
  const key = benchmark.benchmark_url;
  if (!key || metadata.value.has(key)) return;
  metadata.value = new Map(metadata.value).set(key, 'loading');
  try {
    const result = await api.benchmarkMetadata(key);
    metadata.value = new Map(metadata.value).set(key, result);
  } catch {
    metadata.value = new Map(metadata.value).set(key, 'error');
  }
}
watch(
  () => [expanded.value, groups.value] as const,
  () =>
    groups.value
      .filter((group) => expanded.value.includes(group.key))
      .forEach((group) => {
        void loadMetadata(latest(group));
        void loadPlatform(latest(group));
      }),
  { immediate: true },
);

const meta = (benchmark: Benchmark) => metadata.value.get(benchmark.benchmark_url);
const software = (benchmark: Benchmark) => benchmarkSoftware(props.runs, benchmark.benchmark_url);
const styles = (benchmark: Benchmark) =>
  softwareStyles(props.runs.filter((run) => run.benchmark_url === benchmark.benchmark_url));
// The newest result of each software, compared, at one page of the comparison.
function compareHref(benchmark: Benchmark, tab: CompareTab, focus?: string): string | undefined {
  const newest = new Map<string, Run>();
  for (const run of props.runs.filter((item) => item.benchmark_url === benchmark.benchmark_url)) {
    const key = run.software_name || run.software_url || '';
    const seen = newest.get(key);
    if (!seen || (run.datePublished || '') > (seen.datePublished || '')) newest.set(key, run);
  }
  const runIds = [...newest.values()].map((run) => run.run_id);
  return runIds.length ? href({ name: 'compare', runIds, tab, focus }) : undefined;
}
const openHref = (benchmark: Benchmark) =>
  href({ name: 'benchmark', benchmarkUrl: benchmark.benchmark_url });
// A click anywhere in a row opens or closes its preview; links in it still work.
function onRowClick(event: MouseEvent, group: BenchmarkGroup): void {
  if ((event.target as HTMLElement).closest('a, button, input')) return;
  if (window.getSelection()?.toString()) return;
  toggle(group);
}

// Benchmark fields from its platform metadata on RoHub (newest results that carry it).
async function loadPlatform(benchmark: Benchmark): Promise<void> {
  const key = benchmark.benchmark_url;
  if (!key || platform.value.has(key)) return;
  platform.value = new Map(platform.value).set(key, {});
  try {
    const result = await api.benchmarkPlatform(key);
    platform.value = new Map(platform.value).set(key, result.benchmark?.benchmark || {});
  } catch {
    // Fields stay empty.
  }
}
watch(groups, (value) => value.forEach((group) => void loadPlatform(latest(group))), {
  immediate: true,
});
const part = (benchmark: Benchmark) => platform.value.get(benchmark.benchmark_url) || {};
const platformField = (benchmark: Benchmark, key: string) => show(part(benchmark)[key]);
const aka = (benchmark: Benchmark): string[] => {
  const value = part(benchmark).alternative_names;
  if (isEmpty(value)) return [];
  return (Array.isArray(value) ? value : String(value).split(','))
    .map((item) => text(item).trim())
    .filter((item) => item && item !== '–');
};
const configurations = (benchmark: Benchmark) => {
  const list = rows(part(benchmark).configurations).map((row) => text(row.id));
  return list.length ? list.join(' · ') : '–';
};
const variables = (benchmark: Benchmark, kind: 'parameters' | 'metrics') => {
  const value = meta(benchmark);
  return value && typeof value === 'object' ? value[kind] : [];
};
const metaState = (benchmark: Benchmark) => (meta(benchmark) === 'loading' ? 'Loading…' : '–');

const repoLabel = (url: string | null) =>
  url?.replace(/^https?:\/\/(www\.)?github\.com\//, '').replace(/\/$/, '') || '';
</script>

<template>
  <section class="sec">
    <nav class="crumbs" aria-label="Breadcrumb">
      <a :href="href({ name: 'home' })">Home</a>
      <span aria-hidden="true">/</span>
      <span aria-current="page">Benchmarks</span>
    </nav>
    <div class="sec-h"><h1>Benchmarks</h1></div>
    <div class="bench-top">
      <p class="sec-desc">
        Select a benchmark to see its details, then open it to see its published results.
      </p>
      <span class="search bench-search">
        <i class="pi pi-search" aria-hidden="true"></i>
        <input
          v-model="search"
          type="search"
          placeholder="Search by benchmark or software…"
          aria-label="Search benchmarks by title, description or software"
        />
      </span>
      <Button
        label="Reload"
        icon="pi pi-refresh"
        class="reload-button"
        outlined
        :loading="refreshing"
        @click="emit('refresh')"
      />
    </div>
    <div v-if="resultLine" class="search-state" aria-live="polite">
      <span class="search-chip"
        ><i class="pi pi-search" aria-hidden="true"></i>“{{ search.trim() }}”<button
          type="button"
          class="icon-btn"
          aria-label="Clear the search and show all benchmarks"
          title="Clear search"
          @click="search = ''"
        >
          <i class="pi pi-times" aria-hidden="true"></i></button
      ></span>
      <span>{{ resultLine }}</span>
      <a class="back-start" :href="href({ name: 'home' })"
        ><i class="pi pi-arrow-left" aria-hidden="true"></i>Back to the start page</a
      >
    </div>
    <p v-if="error && groups.length" class="grid-error" role="alert">{{ error }}</p>

    <div class="table-card grid-loading-wrapper">
      <table class="grid benchmark-grid">
        <thead>
          <tr>
            <th class="col-x"><span class="visually-hidden">Details</span></th>
            <th>Benchmark</th>
            <th class="col-num">Version</th>
            <th class="col-domain">Research domain</th>
            <th class="col-num">Submissions</th>
            <th class="col-open">Open in</th>
          </tr>
        </thead>
        <tbody>
          <template v-for="group in groups" :key="group.key">
            <tr
              class="bench-row"
              :class="{ on: expanded.includes(group.key) }"
              @click="onRowClick($event, group)"
            >
              <td class="col-x">
                <button
                  type="button"
                  class="icon-btn"
                  :aria-expanded="expanded.includes(group.key)"
                  :aria-label="`${expanded.includes(group.key) ? 'Hide' : 'Show'} details of ${group.key}`"
                  @click.stop="toggle(group)"
                >
                  <i
                    class="pi"
                    :class="expanded.includes(group.key) ? 'pi-chevron-down' : 'pi-chevron-right'"
                    aria-hidden="true"
                  ></i>
                </button>
              </td>
              <td>
                <span class="bench-name">{{ group.key }}</span>
                <BenchmarkTags :benchmark-url="latest(group).benchmark_url" small />
                <p v-if="latest(group).description" class="bench-desc">
                  {{ latest(group).description }}
                </p>
              </td>
              <td class="col-num">{{ latest(group).version || '—' }}</td>
              <td class="col-domain">{{ platformField(latest(group), 'research_field') }}</td>
              <td class="col-num">{{ submissions(latest(group)) }}</td>
              <td class="col-open">
                <a
                  v-if="jupyterUrl(repositoryUrl(latest(group).repo))"
                  class="chip-btn notebook-action"
                  :href="jupyterUrl(repositoryUrl(latest(group).repo)) || undefined"
                  target="_blank"
                  rel="noopener noreferrer"
                  title="Open the benchmark repository in Jupyter"
                >
                  <svg viewBox="0 0 24 24" :fill="`#${siJupyter.hex}`" aria-hidden="true">
                    <path :d="siJupyter.path" />
                  </svg>
                  Jupyter
                </a>
              </td>
            </tr>
            <tr v-if="expanded.includes(group.key)" class="bench-preview xp-row">
              <td colspan="6">
                <div class="xp">
                  <figure class="xp-geo">
                    <GeometryFigure
                      :part="part(latest(group))"
                      :benchmark-url="latest(group).benchmark_url"
                      :caption="
                        isEmpty(part(latest(group)).geometry_caption)
                          ? ''
                          : text(part(latest(group)).geometry_caption)
                      "
                      box-class="xp-geo-box"
                    />
                  </figure>
                  <div class="xp-info">
                    <p class="xp-desc">{{ latest(group).description || '–' }}</p>
                    <dl class="xp-dl">
                      <div v-if="aka(latest(group)).length" class="wide">
                        <dt>Also known as</dt>
                        <dd class="xp-aka">
                          <span v-for="name in aka(latest(group))" :key="name">{{ name }}</span>
                        </dd>
                      </div>
                      <div class="wide">
                        <dt>Simulation codes</dt>
                        <dd class="chips">
                          <span
                            v-for="item in software(latest(group))"
                            :key="item.name"
                            class="code-chip"
                            ><span
                              class="dot"
                              :style="{ background: styles(latest(group)).get(item.name)?.color }"
                            ></span
                            ><b>{{ item.name }}</b
                            ><span v-if="item.versions.length">{{
                              item.versions.join(', ')
                            }}</span></span
                          >
                          <span v-if="!software(latest(group)).length" class="muted">–</span>
                        </dd>
                      </div>
                      <div class="xp-fld f-ref xp-go">
                        <dt>
                          <a
                            class="xp-stretch"
                            :href="compareHref(latest(group), 'reference')"
                            title="The reference solution, in a comparison of the newest results"
                            ><i class="pi pi-bullseye" aria-hidden="true"></i>Reference</a
                          >
                        </dt>
                        <dd
                          v-html="texText(platformField(latest(group), 'reference_solution'))"
                        ></dd>
                      </div>
                      <div class="xp-fld f-cfg xp-go">
                        <dt>
                          <a
                            class="xp-stretch"
                            :href="compareHref(latest(group), 'values', 'configurations')"
                            title="The parameter columns that make up each configuration, in All values"
                            ><i class="pi pi-th-large" aria-hidden="true"></i>Configurations</a
                          >
                        </dt>
                        <dd class="mono">{{ configurations(latest(group)) }}</dd>
                      </div>
                      <div class="xp-fld f-par">
                        <dt>
                          <a
                            class="xp-dt-link"
                            :href="compareHref(latest(group), 'values', 'parameters')"
                            title="All parameter columns, in All values"
                            ><i class="pi pi-sliders-h" aria-hidden="true"></i>Parameters</a
                          >
                          <span v-if="variables(latest(group), 'parameters').length" class="n">{{
                            variables(latest(group), 'parameters').length
                          }}</span>
                        </dt>
                        <dd class="xp-codes">
                          <a
                            v-for="item in variables(latest(group), 'parameters')"
                            :key="item.name"
                            :href="compareHref(latest(group), 'values', `column:${item.name}`)"
                            :title="`${item.name}${item.unit ? ` (${item.unit})` : ''}: its column in All values`"
                            ><code>{{ item.name }}</code></a
                          >
                          <span v-if="!variables(latest(group), 'parameters').length">{{
                            metaState(latest(group))
                          }}</span>
                        </dd>
                      </div>
                      <div class="xp-fld f-met">
                        <dt>
                          <a
                            class="xp-dt-link"
                            :href="compareHref(latest(group), 'values', 'metrics')"
                            title="All metric columns, in All values"
                            ><i class="pi pi-chart-bar" aria-hidden="true"></i>Metrics</a
                          >
                          <span v-if="variables(latest(group), 'metrics').length" class="n">{{
                            variables(latest(group), 'metrics').length
                          }}</span>
                        </dt>
                        <dd class="xp-codes">
                          <a
                            v-for="item in variables(latest(group), 'metrics')"
                            :key="item.name"
                            :href="compareHref(latest(group), 'values', `column:${item.name}`)"
                            :title="`${item.name}${item.unit ? ` (${item.unit})` : ''}: its column in All values`"
                            ><code>{{ item.name }}</code></a
                          >
                          <span v-if="!variables(latest(group), 'metrics').length">{{
                            metaState(latest(group))
                          }}</span>
                        </dd>
                      </div>
                      <div v-if="group.rows.length > 1" class="wide">
                        <dt>Other versions</dt>
                        <dd class="chips">
                          <a
                            v-for="row in group.rows.slice(1)"
                            :key="row.benchmark_url"
                            class="code-chip"
                            :href="openHref(row)"
                            >v{{ row.version || '—' }} · {{ submissions(row) }}
                            {{ submissions(row) === 1 ? 'result' : 'results' }}</a
                          >
                        </dd>
                      </div>
                    </dl>
                  </div>
                  <div class="xp-links">
                    <a
                      class="xp-link"
                      :href="latest(group).benchmark_url"
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      <img class="xp-ic" src="/assets/rohub.svg" alt="" />
                      <span
                        ><b>Benchmark on RoHub</b><small>Research object and metadata</small></span
                      >
                    </a>
                    <a
                      v-if="repositoryUrl(latest(group).repo)"
                      class="xp-link"
                      :href="repositoryUrl(latest(group).repo) || undefined"
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      <i class="fa-brands fa-github xp-ic" aria-hidden="true"></i>
                      <span
                        ><b>Source code</b
                        ><small>{{ repoLabel(repositoryUrl(latest(group).repo)) }}</small></span
                      >
                    </a>
                    <a class="xp-link go" :href="openHref(latest(group))">
                      <i class="pi pi-arrow-right xp-ic" aria-hidden="true"></i>
                      <span
                        ><b>Open benchmark</b
                        ><small
                          >{{ submissions(latest(group)) }} published
                          {{ submissions(latest(group)) === 1 ? 'result' : 'results' }} to explore
                          and compare</small
                        ></span
                      >
                    </a>
                  </div>
                </div>
              </td>
            </tr>
          </template>
          <tr v-if="!groups.length && !loading">
            <td colspan="6" class="empty">
              <span v-if="error" class="error" role="alert">{{ error }}</span>
              <span v-else-if="benchmarks.length"
                >No benchmark matches “{{ search.trim() }}”.
                <a :href="href({ name: 'benchmarks', query: '' })">Show all benchmarks</a></span
              >
              <span v-else>No benchmarks are available.</span>
            </td>
          </tr>
        </tbody>
      </table>
      <div v-if="loading" class="grid-loading-overlay">
        <ProgressSpinner aria-label="Loading benchmarks" />
      </div>
    </div>
    <p v-if="resultLine && groups.length < allGroups.length" class="show-all">
      <a :href="href({ name: 'benchmarks', query: '' })"
        >Show all {{ allGroups.length }} benchmarks →</a
      >
    </p>
  </section>
</template>
