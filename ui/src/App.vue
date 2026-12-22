<script setup lang="ts">
import { computed, onMounted } from 'vue';
import ToggleSwitch from 'primevue/toggleswitch';
import LandingPage from './components/LandingPage.vue';
import BenchmarkCatalog from './components/BenchmarkCatalog.vue';
import BenchmarkPage from './components/BenchmarkPage.vue';
import CompareWorkspace from './components/CompareWorkspace.vue';
import AboutPage from './components/AboutPage.vue';
import DashboardHelp from './components/DashboardHelp.vue';
import SparqlLog from './components/SparqlLog.vue';
import { useDashboardData } from './composables/useDashboardData';
import { dark, setDark } from './lib/theme';
import { href, navigate, route } from './lib/router';
import type { Run } from './lib/models';
import { guideOpen } from './lib/guide';

// Legal pages belong to whoever hosts the platform; set their addresses at build time.
const legalNotice = import.meta.env.VITE_LEGAL_NOTICE_URL as string | undefined;
const privacyPolicy = import.meta.env.VITE_PRIVACY_POLICY_URL as string | undefined;

const {
  benchmarks,
  runs,
  benchmarkLoading,
  runsLoading,
  benchmarkError,
  runsError,
  updated,
  load,
} = useDashboardData();

const currentBenchmark = computed(() => {
  const current = route.value;
  return current.name === 'benchmark'
    ? benchmarks.value.find((item) => item.benchmark_url === current.benchmarkUrl) || null
    : null;
});
const compareRuns = computed<Run[]>(() => {
  if (route.value.name !== 'compare') return [];
  const ids = route.value.runIds;
  return ids.map((id) => runs.value.find((run) => run.run_id === id)).filter(Boolean) as Run[];
});

function compare(selected: Run[]): void {
  navigate({ name: 'compare', runIds: selected.map((run) => run.run_id) });
}

onMounted(() => void load());
</script>

<template>
  <header class="hero">
    <a
      class="brand-link"
      :href="href({ name: 'home' })"
      aria-label="Model validation platform home"
    >
      <img class="brand-wordmark" src="/assets/nfdi4ing.svg" alt="NFDI4ING" />
      <span class="brand-sub">Model validation platform</span>
    </a>
    <nav class="ribbon-actions" aria-label="Main">
      <a
        class="ribbon-link"
        :class="{ active: route.name === 'home' }"
        :href="href({ name: 'home' })"
        >Home</a
      >
      <a
        class="ribbon-link"
        :class="{ active: route.name === 'benchmarks' || route.name === 'benchmark' }"
        :href="href({ name: 'benchmarks', query: '' })"
        >Benchmarks</a
      >
      <a
        class="ribbon-link"
        :class="{ active: route.name === 'about' }"
        :href="href({ name: 'about' })"
        >About</a
      >
      <DashboardHelp :benchmarks="benchmarks" />
      <label class="theme-switch">
        <i class="pi" :class="dark ? 'pi-moon' : 'pi-sun'" aria-hidden="true"></i>
        <ToggleSwitch
          :model-value="dark"
          aria-label="Toggle dark theme"
          @update:model-value="setDark(Boolean($event))"
        />
      </label>
    </nav>
  </header>

  <LandingPage
    v-if="route.name === 'home'"
    :benchmarks="benchmarks"
    :runs="runs"
    :loading="benchmarkLoading || runsLoading"
  />
  <main v-else class="page">
    <AboutPage v-if="route.name === 'about'" />
    <BenchmarkCatalog
      v-else-if="route.name === 'benchmarks'"
      :benchmarks="benchmarks"
      :runs="runs"
      :query="route.query"
      :loading="benchmarkLoading"
      :refreshing="benchmarkLoading || runsLoading"
      :error="benchmarkError"
      @refresh="load(true)"
    />
    <BenchmarkPage
      v-else-if="route.name === 'benchmark'"
      :benchmark-url="route.benchmarkUrl"
      :benchmark="currentBenchmark"
      :benchmarks="benchmarks"
      :runs="runs"
      :loading="runsLoading || benchmarkLoading"
      :error="runsError"
      :updated="updated"
      @compare="compare"
      @refresh="load(true)"
    />
    <CompareWorkspace
      v-else-if="route.name === 'compare'"
      :runs="compareRuns"
      :all-runs="runs"
      :requested="route.runIds.length"
      :tab="route.tab || 'setup'"
      :focus="route.focus"
      @update:tab="navigate({ name: 'compare', runIds: route.runIds, tab: $event }, true)"
      :loading="runsLoading"
      :error="runsError"
    />
  </main>

  <footer class="site-foot">
    <div class="site-foot-in">
      <div>
        <b>The platform</b>
        <a :href="href({ name: 'about' })">About</a>
        <button type="button" class="foot-link" @click="guideOpen = true">User guide</button>
        <a :href="href({ name: 'benchmarks', query: '' })">Benchmarks</a>
        <a href="https://github.com/Simulation-Benchmarks" target="_blank" rel="noopener noreferrer"
          >Benchmark repositories</a
        >
      </div>
      <div>
        <b>NFDI4Ing</b>
        <a href="https://nfdi4ing.de/" target="_blank" rel="noopener noreferrer"
          >NFDI4Ing website</a
        >
        <a href="https://rohub.org/" target="_blank" rel="noopener noreferrer">RoHub</a>
        <a
          href="https://github.com/Simulation-Benchmarks/benchmark-dashboard/issues"
          target="_blank"
          rel="noopener noreferrer"
          >Feedback and issues</a
        >
      </div>
      <div v-if="legalNotice || privacyPolicy">
        <b>Legal</b>
        <a v-if="legalNotice" :href="legalNotice" target="_blank" rel="noopener noreferrer"
          >Legal notice</a
        >
        <a v-if="privacyPolicy" :href="privacyPolicy" target="_blank" rel="noopener noreferrer"
          >Privacy policy</a
        >
      </div>
    </div>
  </footer>

  <SparqlLog />
</template>
