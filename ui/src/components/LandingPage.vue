<script setup lang="ts">
import { computed, ref } from 'vue';
import { groupBenchmarks } from '../lib/catalog';
import type { Benchmark, Run } from '../lib/models';
import { href, navigate } from '../lib/router';

const props = defineProps<{ benchmarks: Benchmark[]; runs: Run[]; loading: boolean }>();
const query = ref('');
const stats = computed(() => {
  if (props.loading && !props.benchmarks.length) return 'Loading benchmarks…';
  const count = groupBenchmarks(props.benchmarks).length;
  const results = props.runs.length;
  return `${count} ${count === 1 ? 'benchmark' : 'benchmarks'} · ${results} published ${results === 1 ? 'result' : 'results'}`;
});

function search(): void {
  navigate({ name: 'benchmarks', query: query.value.trim() });
}

const features = [
  {
    icon: 'pi-box',
    title: 'Benchmark problems',
    text: 'Each benchmark defines one simulation problem, its parameters and its metrics, in a versioned repository.',
  },
  {
    icon: 'pi-database',
    title: 'Results with provenance',
    text: 'Every published result names the software and its version, when it was published and its research object on RoHub.',
  },
  {
    icon: 'pi-chart-line',
    title: 'Side-by-side comparison',
    text: 'Plot the metrics of several codes against the same parameters and read the values behind every point. Results are not ranked.',
  },
  {
    icon: 'pi-users',
    title: 'For whom',
    text: 'Researchers choosing simulation software, developers checking their code, and benchmark maintainers.',
  },
];
</script>

<template>
  <section class="landing" aria-labelledby="landing-title">
    <div class="lp-hero">
      <h1 id="landing-title">Verify and validate simulation software against benchmark problems</h1>
      <p class="lp-lead">
        Published results of different codes for the same benchmark problem, side by side, with the
        data and provenance behind each one.
      </p>
      <form class="lp-search" role="search" @submit.prevent="search">
        <label for="lp-query" class="visually-hidden">Search benchmarks and software</label>
        <i class="pi pi-search" aria-hidden="true"></i>
        <input
          id="lp-query"
          v-model="query"
          type="search"
          placeholder="Search by benchmark or software, e.g. FEniCS, plate with hole"
          autocomplete="off"
        />
        <button class="btn" type="submit">Search</button>
      </form>
      <p class="lp-quick">
        <a :href="href({ name: 'benchmarks', query: '' })">Browse all benchmarks</a>
        <span>{{ stats }}</span>
      </p>
    </div>
    <div class="lp-nutshell">
      <h2>The platform in a nutshell</h2>
      <div class="lp-features">
        <div v-for="feature in features" :key="feature.title">
          <i class="pi" :class="feature.icon" aria-hidden="true"></i>
          <b>{{ feature.title }}</b>
          <p>{{ feature.text }}</p>
        </div>
      </div>
    </div>
  </section>
</template>
