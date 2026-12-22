<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, ref, watch } from 'vue';
import Button from 'primevue/button';
import Menu from 'primevue/menu';
import ProgressSpinner from 'primevue/progressspinner';
import type { Run } from '../lib/models';
import type { AnalysisRow, RunAnalysisData, SheetSnapshot } from '../lib/analysis';
import { loadAnalysis } from '../lib/analysis';
import { api } from '../lib/api';
import { exportAnalysisCsv, exportAnalysisJson } from '../lib/exportCsv';
import { COMPARE_GROUPS, href, type CompareTab, type DetailsSection } from '../lib/router';
import { softwareName, softwareStyles } from '../lib/softwareStyle';
import type { BenchmarkRef } from '../lib/provenance';
import ComparisonPlot from './ComparisonPlot.vue';
import RunQueriesDialog from './RunQueriesDialog.vue';
import PlatformDetails from './PlatformDetails.vue';
import { benchmarkPart, referenceTitle, type PlatformMetadata } from '../lib/platform';
const ValuesSpreadsheet = defineAsyncComponent(() => import('./ValuesSpreadsheet.vue'));

const props = defineProps<{
  runs: Run[];
  allRuns: Run[];
  requested: number;
  loading: boolean;
  error: string;
  tab: CompareTab;
  // In All values: what to highlight (parameters, metrics, configurations or column:<key>).
  focus?: string;
}>();
const emit = defineEmits<{ 'update:tab': [tab: CompareTab] }>();

// Each tab has its own address, so links and the back button return to it.
const tab = computed({
  get: () => props.tab,
  set: (value: CompareTab) => emit('update:tab', value),
});
const group = computed(
  () =>
    COMPARE_GROUPS.find((item) => item.pages.some((page) => page.tab === tab.value)) ||
    COMPARE_GROUPS[0],
);
const detailsSection = computed(() =>
  tab.value === 'plot' || tab.value === 'values' ? null : (tab.value as DetailsSection),
);
const queryVisible = ref(false);
const queriesDialog = ref<InstanceType<typeof RunQueriesDialog> | null>(null);
const analysisLoading = ref(false);
const analysisError = ref('');
const analysis = ref<RunAnalysisData | null>(null);
const sheetSnapshot = ref<SheetSnapshot | null>(null);
const retrieved = ref(new Date());
const units = ref(new Map<string, string | null>());

const first = computed(() => props.runs[0]);
// Colours follow every software with results for this benchmark, as on the benchmark page.
const styles = computed(() =>
  softwareStyles(props.allRuns.filter((run) => run.benchmark_url === first.value?.benchmark_url)),
);
const benchmark = computed<BenchmarkRef>(() => {
  const raw = first.value?.benchmark_title?.trim() || 'Benchmark';
  const version = first.value?.version?.trim() || null;
  const suffix = version ? ` (version ${version})` : '';
  return {
    title: suffix && raw.endsWith(suffix) ? raw.slice(0, -suffix.length) : raw,
    version,
    url: first.value?.benchmark_url || '',
  };
});
const software = computed(() =>
  props.runs.map((run) => ({
    key: run.run_id,
    name: softwareName(run),
    version: run.software_version,
    color: styles.value.get(softwareName(run))?.color,
  })),
);
const displayColumns = computed(
  () => sheetSnapshot.value?.columns || analysis.value?.columns || [],
);
const filteredRows = computed<AnalysisRow[]>(
  () => sheetSnapshot.value?.visibleRows || analysis.value?.rows || [],
);
const plotData = computed<RunAnalysisData | null>(() =>
  analysis.value ? { ...analysis.value, columns: displayColumns.value } : null,
);
const summary = computed(() => {
  const count = props.runs.length;
  const base = count === 1 ? '1 result' : `${count} results compared`;
  if (!analysis.value) return base;
  const total = sheetSnapshot.value?.rows.length ?? analysis.value.rows.length;
  return `${base} · ${filteredRows.value.length} of ${total} observations`;
});
const missing = computed(() =>
  !props.loading && props.runs.length < props.requested
    ? `${props.requested - props.runs.length} of the requested results are no longer published.`
    : '',
);

let requestId = 0;
watch(
  () => props.runs.map((run) => run.run_id).join('\n'),
  async (key) => {
    if (!key) return;
    const current = ++requestId;
    analysisLoading.value = true;
    analysisError.value = '';
    analysis.value = null;
    sheetSnapshot.value = null;
    queryVisible.value = false;
    queriesDialog.value?.reset();
    try {
      const result = await loadAnalysis(props.runs);
      if (current !== requestId) return;
      analysis.value = result;
      retrieved.value = new Date();
    } catch (cause) {
      if (current !== requestId) return;
      analysisError.value =
        cause instanceof Error ? cause.message : 'Run values could not be loaded.';
    } finally {
      if (current === requestId) analysisLoading.value = false;
    }
  },
  { immediate: true },
);

// Units for the axis titles come from the benchmark's parameter and metric definitions.
watch(
  () => benchmark.value.url,
  async (url) => {
    units.value = new Map();
    if (!url) return;
    try {
      const metadata = await api.benchmarkMetadata(url);
      if (url !== benchmark.value.url) return;
      units.value = new Map(
        [...metadata.parameters, ...metadata.metrics].map((item) => [item.name, item.unit]),
      );
    } catch {
      // Axis titles fall back to the column names.
    }
  },
  { immediate: true },
);

// Metadata of the compared results (the metadata files in their RO-Crates on RoHub).
const platformByRun = ref(new Map<string, PlatformMetadata>());
const platformPart = computed(() => benchmarkPart(props.runs, platformByRun.value));
let platformRequest = 0;
watch(
  () => props.runs.map((run) => run.run_id).join('\n'),
  async () => {
    const current = ++platformRequest;
    const results = await Promise.allSettled(
      props.runs.map((run) => api.platformMetadata(run.run_id)),
    );
    if (current !== platformRequest) return;
    const found = new Map<string, PlatformMetadata>();
    results.forEach((result, index) => {
      if (result.status === 'fulfilled') found.set(props.runs[index].run_id, result.value);
    });
    platformByRun.value = found;
  },
  { immediate: true },
);

function exportCsv(): void {
  if (analysis.value) exportAnalysisCsv(analysis.value, displayColumns.value, filteredRows.value);
}

// Download menu in the header: values as CSV or JSON, the figure as PNG or SVG.
const downloadMenu = ref<InstanceType<typeof Menu> | null>(null);
const plotView = ref<InstanceType<typeof ComparisonPlot> | null>(null);
let plotDrawn: (() => void) | null = null;
function onPlotDrawn(): void {
  plotDrawn?.();
  plotDrawn = null;
}
async function downloadFigure(format: 'png' | 'svg'): Promise<void> {
  if (tab.value !== 'plot' || !plotView.value) {
    const drawn = new Promise<void>((resolve) => (plotDrawn = resolve));
    tab.value = 'plot';
    await nextTick();
    await Promise.race([drawn, new Promise((resolve) => setTimeout(resolve, 4000))]);
  }
  await plotView.value?.exportFigure(format);
}
const downloadItems = computed(() => [
  {
    label: 'Values',
    items: [
      { label: 'CSV table', icon: 'pi pi-file', command: exportCsv },
      {
        label: 'JSON with provenance',
        icon: 'pi pi-code',
        command: () => {
          if (analysis.value)
            exportAnalysisJson(
              analysis.value,
              displayColumns.value,
              filteredRows.value,
              retrieved.value,
            );
        },
      },
    ],
  },
  {
    label: 'Figure with provenance',
    items: [
      { label: 'PNG image', icon: 'pi pi-image', command: () => void downloadFigure('png') },
      { label: 'SVG image', icon: 'pi pi-image', command: () => void downloadFigure('svg') },
    ],
  },
]);
</script>

<template>
  <header class="page-head">
    <nav class="crumbs" aria-label="Breadcrumb">
      <a :href="href({ name: 'home' })">Home</a>
      <span aria-hidden="true">/</span>
      <a :href="href({ name: 'benchmarks', query: '' })">Benchmarks</a>
      <span aria-hidden="true">/</span>
      <a v-if="benchmark.url" :href="href({ name: 'benchmark', benchmarkUrl: benchmark.url })">{{
        benchmark.title
      }}</a>
      <span aria-hidden="true">/</span>
      <span aria-current="page">{{ runs.length === 1 ? 'Result' : 'Comparison' }}</span>
    </nav>
    <div class="page-title-row">
      <h1>
        {{ benchmark.title }}
        <span v-if="benchmark.version" class="ver">v{{ benchmark.version }}</span>
      </h1>
      <div v-if="analysis" class="page-actions">
        <Button
          class="download-button"
          aria-haspopup="true"
          aria-controls="download-menu"
          @click="downloadMenu?.toggle($event)"
          ><i class="pi pi-download" aria-hidden="true"></i><span>Download</span
          ><i class="pi pi-chevron-down" aria-hidden="true"></i
        ></Button>
        <Menu
          id="download-menu"
          ref="downloadMenu"
          class="download-menu"
          :model="downloadItems"
          popup
        />
      </div>
    </div>
    <p class="runs-meta">{{ summary }}</p>
    <ul class="ws-software" aria-label="Compared results">
      <li v-for="item in software" :key="item.key">
        <span class="dot" :style="{ background: item.color }"></span>{{ item.name }}
        <span v-if="item.version" class="muted">{{ item.version }}</span>
      </li>
    </ul>
    <p v-if="missing" class="grid-error" role="alert">{{ missing }}</p>
  </header>

  <div v-if="loading && !runs.length" class="analysis-state">
    <ProgressSpinner aria-label="Loading published results" />
  </div>
  <p v-else-if="!runs.length" class="analysis-state error">
    {{ error || 'These results are not published any more.' }}
    <a :href="href({ name: 'benchmarks', query: '' })">Back to the benchmarks</a>
  </p>
  <div v-else-if="analysisLoading" class="analysis-state">
    <ProgressSpinner aria-label="Loading run values" />
    <p>Running SPARQL queries…</p>
  </div>
  <p v-else-if="analysisError" class="analysis-state error">{{ analysisError }}</p>
  <div v-else-if="analysis" class="cmp">
    <nav id="rail" aria-label="Comparison pages">
      <div class="cmp-tabs" role="tablist">
        <button
          v-for="item in COMPARE_GROUPS"
          :key="item.key"
          type="button"
          role="tab"
          class="ri"
          :aria-selected="item.key === group.key"
          :aria-current="item.key === group.key"
          @click="tab = item.pages[0].tab"
        >
          {{ item.label }}
        </button>
      </div>
      <div class="cmp-sub" :aria-label="`Pages in ${group.label}`">
        <button
          v-for="page in group.pages"
          :key="page.tab"
          type="button"
          class="si"
          :aria-current="page.tab === tab"
          @click="tab = page.tab"
        >
          {{ page.tab === 'reference' ? referenceTitle(platformPart) : page.label }}
        </button>
      </div>
    </nav>
    <div class="cmp-page">
      <div v-if="tab === 'plot'">
        <ComparisonPlot
          v-if="plotData"
          ref="plotView"
          @drawn="onPlotDrawn"
          :data="plotData"
          :rows="filteredRows"
          :maximized="false"
          :runs="runs"
          :styles="styles"
          :benchmark="benchmark"
          :retrieved="retrieved"
          :units="units"
        />
      </div>
      <div v-else-if="tab === 'values'" class="values-tab">
        <div class="values-bar">
          <div class="spreadsheet-legend" aria-label="Column colours">
            <span class="spreadsheet-legend-item parameter"
              ><span class="spreadsheet-legend-swatch"></span>Parameters</span
            >
            <span class="spreadsheet-legend-item metric"
              ><span class="spreadsheet-legend-swatch"></span>Metrics</span
            >
          </div>
          <div class="value-actions">
            <Button label="SPARQL query" icon="pi pi-code" outlined @click="queryVisible = true" />
            <Button label="Export CSV" icon="pi pi-download" outlined @click="exportCsv" />
          </div>
        </div>
        <div class="values-grid page-grid">
          <ValuesSpreadsheet
            :data="analysis"
            :styles="styles"
            :focus="focus"
            @change="sheetSnapshot = $event"
          />
        </div>
        <p class="values-foot">
          Spreadsheet with sorting, filtering and formulas. Edits and filters carry over to the plot
          and to the CSV export.
        </p>
      </div>
      <PlatformDetails
        v-else-if="detailsSection"
        :section="detailsSection"
        :runs="runs"
        :styles="styles"
        :part="platformPart"
        :by-run="platformByRun"
        :fallback-title="benchmark.title"
        :fallback-version="benchmark.version"
      />
    </div>
  </div>

  <RunQueriesDialog ref="queriesDialog" v-model:visible="queryVisible" :analysis="analysis" />
</template>
