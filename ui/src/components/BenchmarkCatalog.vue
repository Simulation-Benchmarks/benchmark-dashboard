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
import { href, navigate } from '../lib/router';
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
  if (open) void loadMetadata(latest(group));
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
      .forEach((group) => void loadMetadata(latest(group))),
  { immediate: true },
);

const meta = (benchmark: Benchmark) => metadata.value.get(benchmark.benchmark_url);
const software = (benchmark: Benchmark) => benchmarkSoftware(props.runs, benchmark.benchmark_url);
const styles = (benchmark: Benchmark) =>
  softwareStyles(props.runs.filter((run) => run.benchmark_url === benchmark.benchmark_url));
const openHref = (benchmark: Benchmark) =>
  href({ name: 'benchmark', benchmarkUrl: benchmark.benchmark_url });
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
            <th class="col-num">Submissions</th>
            <th class="col-open">Open in</th>
          </tr>
        </thead>
        <tbody>
          <template v-for="group in groups" :key="group.key">
            <tr class="bench-row" :class="{ on: expanded.includes(group.key) }">
              <td class="col-x">
                <button
                  type="button"
                  class="icon-btn"
                  :aria-expanded="expanded.includes(group.key)"
                  :aria-label="`${expanded.includes(group.key) ? 'Hide' : 'Show'} details of ${group.key}`"
                  @click="toggle(group)"
                >
                  <i
                    class="pi"
                    :class="expanded.includes(group.key) ? 'pi-chevron-down' : 'pi-chevron-right'"
                    aria-hidden="true"
                  ></i>
                </button>
              </td>
              <td>
                <a class="bench-name" :href="openHref(latest(group))">{{ group.key }}</a>
                <BenchmarkTags :benchmark-url="latest(group).benchmark_url" small />
                <p v-if="latest(group).description" class="bench-desc">
                  {{ latest(group).description }}
                </p>
              </td>
              <td class="col-num">{{ latest(group).version || '—' }}</td>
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
            <tr v-if="expanded.includes(group.key)" class="bench-preview">
              <td></td>
              <td colspan="4">
                <p v-if="latest(group).description" class="pv-desc">
                  {{ latest(group).description }}
                </p>
                <div class="pv-block">
                  <span class="pv-label">Simulation codes</span>
                  <div class="chips">
                    <span v-for="item in software(latest(group))" :key="item.name" class="code-chip"
                      ><span
                        class="dot"
                        :style="{ background: styles(latest(group)).get(item.name)?.color }"
                      ></span
                      ><b>{{ item.name }}</b
                      ><span v-if="item.versions.length">{{ item.versions.join(', ') }}</span></span
                    >
                    <span v-if="!software(latest(group)).length" class="muted"
                      >No published results yet.</span
                    >
                  </div>
                </div>
                <div class="pv-cards">
                  <template v-if="meta(latest(group)) === 'loading'">
                    <div class="pv-card muted">Loading parameters and metrics…</div>
                  </template>
                  <template v-else-if="meta(latest(group)) === 'error'">
                    <div class="pv-card muted">Parameters and metrics could not be loaded.</div>
                  </template>
                  <template v-else-if="meta(latest(group))">
                    <div class="pv-card">
                      <span class="pv-card-h param"
                        >Parameters
                        <span class="count">{{
                          (meta(latest(group)) as BenchmarkMetadata).parameters.length
                        }}</span></span
                      >
                      <div class="chips">
                        <code
                          v-for="item in (meta(latest(group)) as BenchmarkMetadata).parameters"
                          :key="item.name"
                          class="var-chip param"
                          :title="item.unit ? `Unit: ${item.unit}` : undefined"
                          >{{ item.name }}</code
                        >
                      </div>
                    </div>
                    <div class="pv-card">
                      <span class="pv-card-h metric"
                        >Metrics
                        <span class="count">{{
                          (meta(latest(group)) as BenchmarkMetadata).metrics.length
                        }}</span></span
                      >
                      <div class="chips">
                        <code
                          v-for="item in (meta(latest(group)) as BenchmarkMetadata).metrics"
                          :key="item.name"
                          class="var-chip metric"
                          :title="item.unit ? `Unit: ${item.unit}` : undefined"
                          >{{ item.name }}</code
                        >
                      </div>
                    </div>
                  </template>
                </div>
                <div v-if="group.rows.length > 1" class="pv-block">
                  <span class="pv-label">Other versions</span>
                  <div class="chips">
                    <a
                      v-for="row in group.rows.slice(1)"
                      :key="row.benchmark_url"
                      class="code-chip"
                      :href="openHref(row)"
                      >v{{ row.version || '—' }} · {{ submissions(row) }}
                      {{ submissions(row) === 1 ? 'result' : 'results' }}</a
                    >
                  </div>
                </div>
                <div class="pv-links">
                  <a
                    class="link-card"
                    :href="latest(group).benchmark_url"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    <img class="link-card-ic" src="/assets/rohub.svg" alt="" />
                    <span
                      ><b>Benchmark on RoHub</b><small>Research object and metadata</small></span
                    >
                  </a>
                  <a
                    v-if="repositoryUrl(latest(group).repo)"
                    class="link-card"
                    :href="repositoryUrl(latest(group).repo) || undefined"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    <i class="fa-brands fa-github link-card-ic" aria-hidden="true"></i>
                    <span
                      ><b>Source code</b
                      ><small>{{ repoLabel(repositoryUrl(latest(group).repo)) }}</small></span
                    >
                  </a>
                  <a class="link-card primary" :href="openHref(latest(group))">
                    <i class="pi pi-chart-bar link-card-ic" aria-hidden="true"></i>
                    <span
                      ><b>Open benchmark</b
                      ><small
                        >{{ submissions(latest(group)) }} published
                        {{ submissions(latest(group)) === 1 ? 'result' : 'results' }} to explore and
                        compare</small
                      ></span
                    >
                  </a>
                </div>
              </td>
            </tr>
          </template>
          <tr v-if="!groups.length && !loading">
            <td colspan="5" class="empty">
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
