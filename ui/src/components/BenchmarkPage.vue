<script setup lang="ts">
import BenchmarkTags from './BenchmarkTags.vue';
import { computed } from 'vue';
import { siJupyter } from 'simple-icons';
import PublishedRuns from './PublishedRuns.vue';
import { groupBenchmarks, jupyterUrl } from '../lib/catalog';
import { repositoryUrl } from '../lib/formatters';
import type { Benchmark, Run } from '../lib/models';
import { href } from '../lib/router';
import { softwareStyles } from '../lib/softwareStyle';

const props = defineProps<{
  benchmarkUrl: string;
  benchmark: Benchmark | null;
  benchmarks: Benchmark[];
  runs: Run[];
  loading: boolean;
  error: string;
  updated: string;
}>();
const emit = defineEmits<{ compare: [runs: Run[]]; refresh: [] }>();

const benchmarkRuns = computed(() =>
  props.runs.filter((run) => run.benchmark_url === props.benchmarkUrl),
);
const styles = computed(() => softwareStyles(benchmarkRuns.value));
const title = computed(() => {
  const raw = props.benchmark?.benchmark_title || benchmarkRuns.value[0]?.benchmark_title || '';
  const suffix = props.benchmark?.version ? ` (version ${props.benchmark.version})` : '';
  return (suffix && raw.endsWith(suffix) ? raw.slice(0, -suffix.length) : raw) || 'Benchmark';
});
const otherVersions = computed(() => {
  const group = groupBenchmarks(props.benchmarks).find((item) =>
    item.rows.some((row) => row.benchmark_url === props.benchmarkUrl),
  );
  return group ? group.rows.filter((row) => row.benchmark_url !== props.benchmarkUrl) : [];
});
const repo = computed(() => repositoryUrl(props.benchmark?.repo));
const notebook = computed(() => jupyterUrl(repo.value));
</script>

<template>
  <header class="page-head">
    <nav class="crumbs" aria-label="Breadcrumb">
      <a :href="href({ name: 'home' })">Home</a>
      <span aria-hidden="true">/</span>
      <a :href="href({ name: 'benchmarks', query: '' })">Benchmarks</a>
      <span aria-hidden="true">/</span>
      <span aria-current="page">{{ title }}</span>
    </nav>
    <div class="page-title-row">
      <div>
        <h1>
          {{ title }} <span v-if="benchmark?.version" class="ver">v{{ benchmark.version }}</span>
        </h1>
        <BenchmarkTags :benchmark-url="benchmarkUrl" />
        <p class="runs-meta">
          <span
            >{{ benchmarkRuns.length }}
            {{ benchmarkRuns.length === 1 ? 'published result' : 'published results' }}</span
          >
          <span v-if="otherVersions.length"
            >Other versions:
            <a
              v-for="row in otherVersions"
              :key="row.benchmark_url"
              class="ver-link"
              :href="href({ name: 'benchmark', benchmarkUrl: row.benchmark_url })"
              >v{{ row.version || '—' }}</a
            ></span
          >
        </p>
        <p v-if="benchmark?.description" class="page-desc">{{ benchmark.description }}</p>
      </div>
      <div class="page-actions">
        <a
          v-if="notebook"
          class="chip-btn notebook-action"
          :href="notebook"
          target="_blank"
          rel="noopener noreferrer"
        >
          <svg viewBox="0 0 24 24" :fill="`#${siJupyter.hex}`" aria-hidden="true">
            <path :d="siJupyter.path" />
          </svg>
          Open in Jupyter
        </a>
        <a v-if="repo" class="chip-btn" :href="repo" target="_blank" rel="noopener noreferrer"
          ><i class="fa-brands fa-github" aria-hidden="true"></i>Source code</a
        >
        <a
          v-if="benchmark?.benchmark_url"
          class="chip-btn"
          :href="benchmark.benchmark_url"
          target="_blank"
          rel="noopener noreferrer"
          ><img src="/assets/rohub.svg" alt="" />RoHub</a
        >
      </div>
    </div>
  </header>

  <PublishedRuns
    :runs="benchmarkRuns"
    :styles="styles"
    :loading="loading"
    :error="error"
    :benchmark-selected="true"
    :updated="updated"
    @analyze="emit('compare', $event)"
    @refresh="emit('refresh')"
  />
</template>
