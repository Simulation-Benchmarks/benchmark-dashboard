<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import Select from 'primevue/select';
import MultiSelect from 'primevue/multiselect';
import { colors } from '../lib/theme';
import type { AnalysisRow, RunAnalysisData } from '../lib/analysis';
import Button from 'primevue/button';
import {
  axisTitle,
  buildPlotTraces,
  dataTicks,
  defaultView,
  isSizeKey,
  referenceSlopes,
  type PlotScale,
  type PlotSeries,
} from '../lib/plot';
import type { Run } from '../lib/models';
import type { SoftwareStyle } from '../lib/softwareStyle';
import {
  annotationLines,
  download,
  figureMetadata,
  pngWithText,
  provenanceRows,
  svgWithMetadata,
  type BenchmarkRef,
} from '../lib/provenance';
import ProvenanceLegend from './ProvenanceLegend.vue';

const props = defineProps<{
  data: RunAnalysisData;
  rows: AnalysisRow[];
  maximized: boolean;
  runs: Run[];
  styles: Map<string, SoftwareStyle>;
  benchmark: BenchmarkRef;
  retrieved: Date;
  units?: Map<string, string | null>;
}>();
const emit = defineEmits<{ drawn: [] }>();
const showReferences = ref(true);
const referenceOrders = ref<number[]>([]);
const plot = ref<HTMLDivElement | null>(null);
const plottedRuns = ref(new Set<string>());
const series = ref<PlotSeries[]>([]);
const axisLabels = ref({ x: '', y: '' });
const exporting = ref(false);
const bySoftware = computed(() => groupKeys.value.includes('__software') && props.styles.size > 0);
const legendRows = computed(() =>
  provenanceRows(props.runs, props.styles, plottedRuns.value, series.value),
);
const bothLog = computed(() => xScale.value === 'log' && yScale.value === 'log');
const legendNote = computed(() => {
  const parts: string[] = [];
  if (referenceOrders.value.length) {
    const size = isSizeKey(xKey.value);
    const names = referenceOrders.value.map((order) =>
      size
        ? `O(h${order === 1 ? '' : (['²', '³', '⁴', '⁵', '⁶'][order - 2] ?? `^${order}`)})`
        : `order ${order}`,
    );
    parts.push(`Grey dashed lines: ${names.join(', ')} convergence for reference.`);
  }
  if (!bySoftware.value) {
    parts.push('Series are not split by software, so the plot uses its own colours and legend.');
    return parts.join(' ');
  }
  parts.push('Colour and marker: software.');
  const styles = new Map<string, string>();
  series.value.forEach((item) => item.variant && styles.set(item.variant, item.dash));
  if (styles.size)
    parts.push(
      `Line style: ${[...styles.entries()]
        .sort(([a], [b]) => a.localeCompare(b, undefined, { numeric: true }))
        .map(
          ([variant, dash]) =>
            `${variant} ${dash === 'solid' ? 'solid' : dash === 'dash' ? 'dashed' : dash}`,
        )
        .join(', ')}.`,
    );
  return parts.join(' ');
});
const xKey = ref('');
const yKey = ref('');
const groupKeys = ref<string[]>([]);
const xScale = ref<PlotScale>('linear');
const yScale = ref<PlotScale>('linear');
const plotMessage = ref('');
const parameterOptions = computed(() =>
  props.data.columns
    .filter((column) => column.kind === 'parameter')
    .map((column) => ({ label: column.label, value: column.key })),
);
const metricOptions = computed(() =>
  props.data.columns
    .filter((column) => column.kind === 'metric' || column.kind === 'calculated')
    .map((column) => ({ label: column.label, value: column.key })),
);
const xOptions = computed(() => [
  { label: 'Parameters', items: parameterOptions.value },
  { label: 'Metrics', items: metricOptions.value },
]);
const yOptions = computed(() => [{ label: 'Metrics', items: metricOptions.value }]);
const groupOptions = computed(() => [
  {
    label: 'Run details',
    items: [
      { label: 'Software', value: '__software' },
      { label: 'Software version', value: '__software_version' },
      { label: 'Tool', value: '__tool_name' },
      { label: 'Run', value: '__run_id' },
    ],
  },
  { label: 'Parameters', items: parameterOptions.value },
  { label: 'Metrics', items: metricOptions.value },
]);
const scaleOptions = [
  { label: 'Linear', value: 'linear' },
  { label: 'Log', value: 'log' },
];
let resizeObserver: ResizeObserver | undefined;

watch(
  () => props.data.runDetails,
  () => {
    const view = defaultView(props.data.columns, props.data.rows, props.data.runCount > 1);
    xKey.value = view.xKey;
    yKey.value = view.yKey;
    xScale.value = view.xScale;
    yScale.value = view.yScale;
    groupKeys.value = view.groupKeys;
  },
  { immediate: true },
);
watch(
  () => props.data.columns,
  (columns) => {
    if (!columns.some((column) => column.key === xKey.value)) {
      xKey.value = parameterOptions.value[0]?.value || metricOptions.value[0]?.value || '';
    }
    if (!columns.some((column) => column.key === yKey.value)) {
      yKey.value = metricOptions.value[0]?.value || '';
    }
    const valid = new Set(
      groupOptions.value.flatMap((group) => group.items.map((item) => item.value)),
    );
    groupKeys.value = groupKeys.value.filter((key) => valid.has(key));
  },
);
watch(
  [
    () => props.data.columns,
    () => props.rows,
    () => props.maximized,
    colors,
    xKey,
    yKey,
    groupKeys,
    xScale,
    yScale,
    showReferences,
    () => props.units,
  ],
  () => void draw(),
  { deep: true },
);

async function draw(): Promise<void> {
  await nextTick();
  if (!plot.value || !xKey.value || !yKey.value) return;
  const groupLabels = new Map(
    groupOptions.value.flatMap((group) =>
      group.items.map((item) => [item.value, item.label] as const),
    ),
  );
  const {
    traces,
    count,
    xLabel,
    yLabel,
    series: plotted,
    plottedRuns: runsPlotted,
  } = buildPlotTraces({
    rows: props.rows,
    columns: props.data.columns,
    xKey: xKey.value,
    yKey: yKey.value,
    groupKeys: groupKeys.value,
    groupLabels,
    xScale: xScale.value,
    yScale: yScale.value,
    styles: props.styles,
  });
  series.value = plotted;
  plottedRuns.value = runsPlotted;
  const unit = (key: string, label?: string) =>
    props.units?.get(label || '') ?? props.units?.get(key) ?? null;
  const xTitle = axisTitle(xLabel || xKey.value, unit(xKey.value, xLabel));
  const yTitle = axisTitle(yLabel || yKey.value, unit(yKey.value, yLabel));
  axisLabels.value = { x: xTitle, y: yTitle };
  const references =
    showReferences.value && bothLog.value
      ? referenceSlopes(plotted, isSizeKey(xKey.value), colors.value.muted)
      : { traces: [], annotations: [], orders: [] };
  referenceOrders.value = references.orders || [];
  const ticks = xScale.value === 'log' ? dataTicks(plotted) : null;
  const yValues = plotted.flatMap((item) => item.points.map(([, y]) => y));
  const yDecades =
    yScale.value === 'log' && yValues.length
      ? Math.log10(Math.max(...yValues) / Math.min(...yValues))
      : 0;
  plotMessage.value = `${count} plotted from ${props.rows.length} filtered observations`;
  const Plotly = (await import('plotly.js-dist-min')).default;
  // The tab may have closed while Plotly loaded.
  if (!plot.value) return;
  await Plotly.react(
    plot.value,
    [...references.traces, ...traces],
    {
      margin: { l: 80, r: 30, t: 20, b: 64 },
      // Split by software, the provenance legend below the plot is the legend.
      showlegend: !bySoftware.value && (groupKeys.value.length > 0 || traces.length > 1),
      hovermode: 'closest',
      hoverlabel: { font: { family: 'IBM Plex, Arial, sans-serif', size: 13 } },
      paper_bgcolor: colors.value.surface,
      plot_bgcolor: colors.value.plot,
      font: { color: colors.value.text, family: 'IBM Plex, Arial, sans-serif', size: 13 },
      colorway: ['#1f6fb3', '#6d4bc4', '#b07d00', '#8a4f2a', '#00763c', '#e6005f'],
      annotations: references.annotations,
      xaxis: {
        title: { text: xTitle, standoff: 12, font: { size: 15 } },
        type: xScale.value,
        automargin: true,
        gridcolor: colors.value.line,
        zeroline: false,
        ...(ticks || {}),
        ...(xScale.value === 'log' && !ticks ? { dtick: 1, exponentformat: 'e' as const } : {}),
      },
      yaxis: {
        title: { text: yTitle, standoff: 14, font: { size: 15 } },
        type: yScale.value,
        automargin: true,
        gridcolor: colors.value.line,
        zeroline: false,
        ...(yScale.value === 'log'
          ? { exponentformat: 'e' as const, ...(yDecades >= 2 ? { dtick: 1 } : {}) }
          : { exponentformat: 'e' as const }),
      },
    },
    {
      responsive: true,
      displaylogo: false,
      // Scroll zoom is off, so scrolling over the plot scrolls the page (Plotly's default).
      // scrollZoom: true,
      modeBarButtonsToRemove: ['lasso2d', 'select2d', 'toImage'],
    },
  );
  emit('drawn');
}

// Highlight one software's curves while its legend row is hovered.
async function highlight(software: string | null): Promise<void> {
  if (!plot.value || !bySoftware.value) return;
  const Plotly = (await import('plotly.js-dist-min')).default;
  const references = referenceOrders.value.length;
  const opacity = [
    ...Array(references).fill(1),
    ...series.value.map((item) => (!software || item.software === software ? 1 : 0.15)),
  ];
  if (plot.value) await Plotly.restyle(plot.value, { opacity });
}

// The exported figure carries the provenance legend under the axes and in its metadata.
async function exportFigure(format: 'png' | 'svg'): Promise<void> {
  if (!plot.value) return;
  exporting.value = true;
  try {
    const Plotly = (await import('plotly.js-dist-min')).default;
    const figure = plot.value as unknown as { data: object[]; layout: Record<string, unknown> };
    const lines = annotationLines(
      props.benchmark,
      legendRows.value,
      props.retrieved,
      bySoftware.value,
      legendNote.value,
    );
    const width = 1200,
      baseHeight = 620,
      top = 25,
      bottom = 70,
      lineHeight = 22;
    const extra = lines.length * lineHeight + 24;
    const areaHeight = baseHeight - top - bottom;
    const annotations = lines.map((text, index) => ({
      text,
      xref: 'paper',
      yref: 'paper',
      x: 0,
      y: -(bottom + 16 + index * lineHeight) / areaHeight,
      xanchor: 'left',
      yanchor: 'top',
      align: 'left',
      showarrow: false,
      font: { size: index === 0 ? 14 : 13, color: '#000e52' },
    }));
    const layout = {
      ...figure.layout,
      width,
      height: baseHeight + extra,
      margin: { l: 75, r: 24, t: top, b: bottom + extra },
      paper_bgcolor: '#ffffff',
      plot_bgcolor: '#f7f8fb',
      font: { color: '#000e52', family: 'IBM Plex, Arial, sans-serif' },
      annotations: [
        ...((figure.layout.annotations as object[] | undefined) || []).map((item) => ({
          ...item,
          font: { size: 12, color: '#5a6476' },
        })),
        ...annotations,
      ],
    };
    const name = `${props.benchmark.title}_${axisLabels.value.y}_vs_${axisLabels.value.x}`
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-|-$/g, '');
    const meta = figureMetadata(
      `${axisLabels.value.y} against ${axisLabels.value.x}`,
      props.benchmark,
      legendRows.value,
      props.retrieved,
    );
    const url = await Plotly.toImage(
      { data: figure.data, layout } as Parameters<typeof Plotly.toImage>[0],
      {
        format,
        width,
        height: baseHeight + extra,
        scale: format === 'png' ? 2 : 1,
      },
    );
    if (format === 'svg') {
      const svg = decodeURIComponent(url.slice(url.indexOf(',') + 1));
      download(
        new Blob([svgWithMetadata(svg, meta.json)], { type: 'image/svg+xml' }),
        `${name}.svg`,
      );
    } else {
      const bytes = Uint8Array.from(atob(url.slice(url.indexOf(',') + 1)), (ch) =>
        ch.charCodeAt(0),
      );
      download(
        pngWithText(bytes, {
          Title: meta.json.name,
          Description: meta.text,
          Source: 'NFDI4Ing model validation platform',
          'Creation Time': new Date().toUTCString(),
        }),
        `${name}.png`,
      );
    }
  } finally {
    exporting.value = false;
  }
}

defineExpose({ exportFigure });

onMounted(() => {
  if (plot.value) {
    resizeObserver = new ResizeObserver(() => {
      const element = plot.value;
      if (element)
        void import('plotly.js-dist-min').then((module) => {
          if (element.isConnected) module.default.Plots.resize(element);
        });
    });
    resizeObserver.observe(plot.value);
  }
  void draw();
});
onBeforeUnmount(() => {
  resizeObserver?.disconnect();
  const element = plot.value;
  if (element) void import('plotly.js-dist-min').then((module) => module.default.purge(element));
});
</script>

<template>
  <section class="plot-panel" :class="{ maximized }">
    <div class="axis-groups">
      <fieldset>
        <legend>X axis</legend>
        <label
          >Parameter or metric<Select
            v-model="xKey"
            :options="xOptions"
            option-label="label"
            option-value="value"
            option-group-label="label"
            option-group-children="items" /></label
        ><label
          >Scale<Select
            v-model="xScale"
            :options="scaleOptions"
            option-label="label"
            option-value="value"
        /></label>
      </fieldset>
      <fieldset>
        <legend>Y axis</legend>
        <label
          >Metric or calculated<Select
            v-model="yKey"
            :options="yOptions"
            option-label="label"
            option-value="value"
            option-group-label="label"
            option-group-children="items" /></label
        ><label
          >Scale<Select
            v-model="yScale"
            :options="scaleOptions"
            option-label="label"
            option-value="value"
        /></label>
      </fieldset>
      <fieldset class="plot-group-control">
        <legend>Lines by</legend>
        <label
          >Software, parameters or metrics<MultiSelect
            v-model="groupKeys"
            :options="groupOptions"
            option-label="label"
            option-value="value"
            option-group-label="label"
            option-group-children="items"
            placeholder="All observations"
            display="chip"
        /></label>
      </fieldset>
    </div>
    <div class="plot-bar">
      <p class="plot-message">{{ plotMessage }}</p>
      <label v-if="bothLog" class="ref-toggle"
        ><input v-model="showReferences" type="checkbox" /> Reference slopes</label
      >
      <span class="plot-export">
        <span>Export figure with provenance</span>
        <Button
          label="PNG"
          size="small"
          outlined
          :disabled="exporting"
          @click="exportFigure('png')"
        />
        <Button
          label="SVG"
          size="small"
          outlined
          :disabled="exporting"
          @click="exportFigure('svg')"
        />
      </span>
    </div>
    <div ref="plot" class="plot"></div>
    <ProvenanceLegend
      :benchmark="benchmark"
      :rows="legendRows"
      :retrieved="retrieved"
      :by-software="bySoftware"
      :note="legendNote"
      @mouseover="
        highlight(
          ($event.target as HTMLElement).closest<HTMLElement>('.pl-row')?.dataset.software || null,
        )
      "
      @mouseleave="highlight(null)"
    />
  </section>
</template>
