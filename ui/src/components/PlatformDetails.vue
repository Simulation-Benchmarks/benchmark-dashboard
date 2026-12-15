<script setup lang="ts">
// "What lies behind the numbers": the benchmark's setup, reference solution and
// metrics, and how each compared result was produced, from the platform
// metadata in the runs' RO-Crates (written by benchmantic). Only what has
// data is shown: empty fields, tables and sections are left out.
import { computed, ref, watch } from 'vue';
import ProgressSpinner from 'primevue/progressspinner';
import type { Run } from '../lib/models';
import type { BenchmarkRef } from '../lib/provenance';
import { api } from '../lib/api';
import { softwareName, type SoftwareStyle } from '../lib/softwareStyle';
import {
  SOFTWARE_FIELDS,
  implementationOf,
  isEmpty,
  rows,
  text,
  unit,
  type PlatformMetadata,
  type PlatformValue,
} from '../lib/platform';

const props = defineProps<{
  runs: Run[];
  styles: Map<string, SoftwareStyle>;
  benchmark: BenchmarkRef;
}>();

const loading = ref(false);
const failed = ref<string[]>([]);
const byRun = ref(new Map<string, PlatformMetadata>());

let requestId = 0;
watch(
  () => props.runs.map((run) => run.run_id).join('\n'),
  async () => {
    const current = ++requestId;
    loading.value = true;
    failed.value = [];
    const results = await Promise.allSettled(
      props.runs.map((run) => api.platformMetadata(run.run_id)),
    );
    if (current !== requestId) return;
    const found = new Map<string, PlatformMetadata>();
    const errors: string[] = [];
    results.forEach((result, index) => {
      const run = props.runs[index];
      if (result.status === 'fulfilled') found.set(run.run_id, result.value);
      else
        errors.push(`${softwareName(run)}: ${(result.reason as Error)?.message || 'not loaded'}`);
    });
    byRun.value = found;
    failed.value = errors;
    loading.value = false;
  },
  { immediate: true },
);

// The benchmark part is the same in every run of one benchmark version: take the first.
const bench = computed<Record<string, PlatformValue>>(() => {
  for (const run of props.runs) {
    const part = byRun.value.get(run.run_id)?.benchmark?.benchmark;
    if (part && Object.keys(part).length) return part;
  }
  return {};
});
const hasBenchmark = computed(() => Object.keys(bench.value).length > 0);

const columns = computed(() =>
  props.runs.map((run) => ({
    run,
    name: softwareName(run),
    color: props.styles.get(softwareName(run))?.color,
    impl: implementationOf(byRun.value.get(run.run_id), run),
  })),
);
const anyImplementation = computed(() => columns.value.some((column) => column.impl));

function field(key: string): PlatformValue {
  return bench.value[key];
}
function isUrl(value: PlatformValue): value is string {
  return typeof value === 'string' && /^https?:\/\//.test(value);
}
function formatDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
}
function branchName(url: string): string {
  return url.split('/tree/')[1] || url;
}

function has(value: PlatformValue): boolean {
  return !isEmpty(value);
}
const tableOf = (key: string) => rows(field(key));

// Software rows with a value for at least one result.
const softwareRows = computed(() =>
  SOFTWARE_FIELDS.filter(([key]) =>
    columns.value.some((column) =>
      column.impl
        ? has(column.impl[key])
        : key === 'software_version' && !!column.run.software_version,
    ),
  ),
);
function softwareValue(column: (typeof columns.value)[number], key: string): PlatformValue {
  if (column.impl && has(column.impl[key])) return column.impl[key];
  return key === 'software_version' ? column.run.software_version : null;
}

const show = computed(() => ({
  setup: [
    'summary',
    'domain',
    'boundary_conditions',
    'model_parameters',
    'derived_quantities',
    'numerical_parameters',
    'configurations',
  ].some((key) => has(field(key))),
  exact: has(field('reference_solution')) || has(field('reference_equations')),
  metrics: tableOf('metrics').length > 0 || has(field('error_notes')),
  software: anyImplementation.value && softwareRows.value.length > 0,
  provenance: true,
}));
const sections = computed(() =>
  (
    [
      ['setup', 'Setup'],
      ['exact', 'Reference solution'],
      ['metrics', 'Comparison metrics'],
      ['software', 'Software and methods'],
      ['provenance', 'Provenance'],
    ] as const
  ).filter(([id]) => show.value[id]),
);
const number = (id: string) => sections.value.findIndex(([key]) => key === id) + 1;
const metricHas = (column: 'formula' | 'ideal_value') =>
  tableOf('metrics').some((row) => has(row[column]));
</script>

<template>
  <section class="pd">
    <header class="pd-head">
      <p class="pd-eyebrow">
        Details · {{ benchmark.title
        }}<span v-if="benchmark.version"> v{{ benchmark.version }}</span>
      </p>
      <h2>What lies behind the numbers</h2>
      <nav v-if="!loading" class="pd-toc" aria-label="Details">
        <a v-for="[id, label] in sections" :key="id" :href="`#pd-${id}`"
          ><span class="pd-num">{{ number(id) }}</span
          >{{ label }}</a
        >
      </nav>
    </header>

    <div v-if="loading" class="analysis-state">
      <ProgressSpinner aria-label="Loading the results' metadata" />
      <p>Reading the metadata from the results' RO-Crates…</p>
    </div>
    <template v-else>
      <p v-for="message in failed" :key="message" class="grid-error" role="alert">
        {{ message }}
      </p>

      <section v-if="show.setup" id="pd-setup" class="pd-sec">
        <h3>
          <span class="pd-num">{{ number('setup') }}</span
          >Setup
        </h3>
        <p v-if="has(field('summary'))">{{ text(field('summary')) }}</p>

        <template v-if="has(field('domain'))">
          <h4>Domain</h4>
          <p>{{ text(field('domain')) }}</p>
        </template>

        <template v-if="tableOf('boundary_conditions').length">
          <h4>Boundary conditions</h4>
          <table class="pd-table">
            <thead>
              <tr>
                <th>Boundary</th>
                <th>Condition</th>
                <th>Value</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, index) in tableOf('boundary_conditions')" :key="index">
                <th>{{ text(row.boundary) }}</th>
                <td>{{ text(row.condition) }}</td>
                <td>{{ text(row.value) }}</td>
              </tr>
            </tbody>
          </table>
        </template>

        <template v-if="tableOf('model_parameters').length">
          <h4>Model parameters</h4>
          <p class="pd-sub">Physical inputs of the benchmark.</p>
          <table class="pd-table">
            <thead>
              <tr>
                <th>Parameter</th>
                <th>Value</th>
                <th>Unit</th>
                <th>Description</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in tableOf('model_parameters')" :key="text(row.name)">
                <th>
                  <code>{{ text(row.name) }}</code>
                </th>
                <td>{{ text(row.value ?? row.values) }}</td>
                <td>{{ unit(row.unit) }}</td>
                <td class="pd-desc">{{ has(row.description) ? text(row.description) : '' }}</td>
              </tr>
            </tbody>
          </table>
        </template>

        <template v-if="tableOf('derived_quantities').length">
          <h4>Derived quantities</h4>
          <p class="pd-sub">Follow from the parameters above.</p>
          <table class="pd-table">
            <tbody>
              <tr v-for="(row, index) in tableOf('derived_quantities')" :key="index">
                <th>{{ text(row.name) }}</th>
                <td>{{ text(row.value) }}</td>
              </tr>
            </tbody>
          </table>
        </template>

        <template v-if="tableOf('numerical_parameters').length || tableOf('configurations').length">
          <h4>Numerical parameters</h4>
          <table v-if="tableOf('numerical_parameters').length" class="pd-table">
            <thead>
              <tr>
                <th>Parameter</th>
                <th>Values</th>
                <th>Unit</th>
                <th>Description</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in tableOf('numerical_parameters')" :key="text(row.name)">
                <th>
                  <code>{{ text(row.name) }}</code>
                </th>
                <td>{{ text(row.values ?? row.value) }}</td>
                <td>{{ unit(row.unit) }}</td>
                <td class="pd-desc">{{ has(row.description) ? text(row.description) : '' }}</td>
              </tr>
            </tbody>
          </table>
          <table v-if="tableOf('configurations').length" class="pd-table">
            <thead>
              <tr>
                <th>Configuration</th>
                <th>Description</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in tableOf('configurations')" :key="text(row.id)">
                <th>
                  <code>{{ text(row.id) }}</code>
                </th>
                <td>{{ has(row.label) ? text(row.label) : '' }}</td>
              </tr>
            </tbody>
          </table>
        </template>
      </section>

      <section v-if="show.exact" id="pd-exact" class="pd-sec">
        <h3>
          <span class="pd-num">{{ number('exact') }}</span
          >Reference solution
        </h3>
        <p v-if="has(field('reference_solution'))">{{ text(field('reference_solution')) }}</p>
        <pre v-if="has(field('reference_equations'))" class="pd-latex">{{
          text(field('reference_equations'))
        }}</pre>
      </section>

      <section v-if="show.metrics" id="pd-metrics" class="pd-sec">
        <h3>
          <span class="pd-num">{{ number('metrics') }}</span
          >Comparison metrics
        </h3>
        <table v-if="tableOf('metrics').length" class="pd-table">
          <thead>
            <tr>
              <th>Metric</th>
              <th v-if="metricHas('formula')">Formula</th>
              <th v-if="metricHas('ideal_value')">Ideal value</th>
              <th>Unit</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in tableOf('metrics')" :key="text(row.name)">
              <th>
                <code>{{ text(row.name) }}</code>
                <span v-if="has(row.description)" class="pd-desc">{{ text(row.description) }}</span>
              </th>
              <td v-if="metricHas('formula')">
                <code v-if="has(row.formula)">{{ text(row.formula) }}</code>
              </td>
              <td v-if="metricHas('ideal_value')">
                {{ has(row.ideal_value) ? text(row.ideal_value) : '' }}
              </td>
              <td>{{ unit(row.unit) }}</td>
            </tr>
          </tbody>
        </table>
        <template v-if="has(field('error_notes'))">
          <h4>How the errors are measured</h4>
          <p>{{ text(field('error_notes')) }}</p>
        </template>
      </section>

      <section v-if="show.software" id="pd-software" class="pd-sec">
        <h3>
          <span class="pd-num">{{ number('software') }}</span
          >Software and methods
        </h3>
        <table class="pd-table pd-cols">
          <thead>
            <tr>
              <th></th>
              <th v-for="column in columns" :key="column.run.run_id">
                <span class="dot" :style="{ background: column.color }"></span>{{ column.name }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="[key, label] in softwareRows" :key="key">
              <th>{{ label }}</th>
              <td v-for="column in columns" :key="column.run.run_id">
                <a
                  v-if="isUrl(softwareValue(column, key))"
                  :href="softwareValue(column, key) as string"
                  target="_blank"
                  rel="noopener"
                  >{{ softwareValue(column, key) }}</a
                >
                <template v-else-if="has(softwareValue(column, key))">{{
                  text(softwareValue(column, key))
                }}</template>
              </td>
            </tr>
          </tbody>
        </table>
      </section>

      <section id="pd-provenance" class="pd-sec">
        <h3>
          <span class="pd-num">{{ number('provenance') }}</span
          >Provenance
        </h3>
        <table class="pd-table pd-cols">
          <thead>
            <tr>
              <th></th>
              <th v-for="column in columns" :key="column.run.run_id">
                <span class="dot" :style="{ background: column.color }"></span>{{ column.name }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th>Published</th>
              <td v-for="column in columns" :key="column.run.run_id">
                {{ column.run.datePublished ? formatDate(column.run.datePublished) : '' }}
              </td>
            </tr>
            <tr v-if="columns.some((column) => column.run.branch_url)">
              <th>Branch</th>
              <td v-for="column in columns" :key="column.run.run_id">
                <a
                  v-if="column.run.branch_url"
                  :href="column.run.branch_url"
                  target="_blank"
                  rel="noopener"
                  >{{ branchName(column.run.branch_url) }}</a
                >
              </td>
            </tr>
            <tr v-if="columns.some((column) => column.run.software_version)">
              <th>Software version</th>
              <td v-for="column in columns" :key="column.run.run_id">
                {{ column.run.software_version || '' }}
              </td>
            </tr>
            <tr>
              <th>Provenance record</th>
              <td v-for="column in columns" :key="column.run.run_id">
                <a :href="column.run.run_id" target="_blank" rel="noopener">RO-Crate on RoHub</a>
              </td>
            </tr>
          </tbody>
        </table>
      </section>

      <footer v-if="hasBenchmark" class="pd-foot">
        <template v-if="isUrl(field('repository'))">
          Benchmark:
          <a :href="field('repository') as string" target="_blank" rel="noopener">{{
            text(field('repository')).replace('https://github.com/', '')
          }}</a>
        </template>
        <span v-if="has(field('version'))"> v{{ text(field('version')) }}</span>
        <span v-if="has(field('doi'))">
          ·
          <a :href="`https://doi.org/${text(field('doi'))}`" target="_blank" rel="noopener"
            >doi:{{ text(field('doi')) }}</a
          ></span
        >
        <span v-if="has(field('license'))"> · {{ text(field('license')) }}</span>
      </footer>
    </template>
  </section>
</template>

<style scoped>
.pd {
  display: grid;
  gap: 1.5rem;
  padding: 1rem 0 2rem;
}
.pd-eyebrow {
  margin: 0;
  font-size: 0.8rem;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--p-text-muted-color);
}
.pd-head h2 {
  margin: 0.25rem 0;
}
.pd-toc {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem 1.25rem;
  margin-top: 0.75rem;
}
.pd-toc a {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  text-decoration: none;
}
.pd-num {
  display: inline-grid;
  place-items: center;
  width: 1.5rem;
  height: 1.5rem;
  margin-right: 0.5rem;
  border-radius: 50%;
  background: var(--p-primary-color);
  color: var(--p-primary-contrast-color);
  font-size: 0.8rem;
  font-weight: 600;
}
.pd-toc .pd-num {
  margin-right: 0;
}
.pd-sec {
  scroll-margin-top: 5rem;
  padding: 1.25rem 1.5rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 0.75rem;
  background: var(--p-content-background);
}
.pd-sec h3 {
  display: flex;
  align-items: center;
  margin: 0 0 0.75rem;
}
.pd-sec h4 {
  margin: 1.25rem 0 0.4rem;
}
.pd-sub,
.pd-note {
  margin: 0 0 0.5rem;
  color: var(--p-text-muted-color);
}
.pd-table {
  width: 100%;
  margin: 0.5rem 0;
  border-collapse: collapse;
  font-size: 0.92rem;
}
.pd-table th,
.pd-table td {
  padding: 0.45rem 0.6rem;
  border-bottom: 1px solid var(--p-content-border-color);
  text-align: left;
  vertical-align: top;
}
.pd-table thead th {
  font-weight: 600;
  color: var(--p-text-muted-color);
}
.pd-table tbody th {
  font-weight: 600;
  white-space: nowrap;
}
.pd-cols {
  table-layout: fixed;
}
.pd-cols th:first-child {
  width: 12rem;
}
.pd-cols td {
  overflow-wrap: anywhere;
}
.pd-desc {
  display: block;
  font-weight: 400;
  color: var(--p-text-muted-color);
  white-space: normal;
}
.pd-latex {
  overflow-x: auto;
  padding: 0.75rem 1rem;
  border-radius: 0.5rem;
  background: var(--p-content-hover-background);
  white-space: pre-wrap;
}
.dot {
  display: inline-block;
  width: 0.6rem;
  height: 0.6rem;
  margin-right: 0.4rem;
  border-radius: 50%;
}
.pd-foot {
  font-size: 0.85rem;
  color: var(--p-text-muted-color);
}
</style>
