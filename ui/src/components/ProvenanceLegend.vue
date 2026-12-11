<script setup lang="ts">
import { computed } from 'vue';
import { markerSvg } from '../lib/softwareStyle';
import {
  formatRetrieved,
  rowTitle,
  type BenchmarkRef,
  type ProvenanceRow,
} from '../lib/provenance';

const props = defineProps<{
  benchmark: BenchmarkRef;
  rows: ProvenanceRow[];
  retrieved: Date;
  bySoftware: boolean;
  note: string;
}>();

const missing = computed(() => props.rows.filter((row) => !row.plotted));

const dashArray: Record<string, string> = {
  solid: '',
  dash: ' stroke-dasharray="7 4"',
  dot: ' stroke-dasharray="2 3"',
  dashdot: ' stroke-dasharray="7 3 2 3"',
  longdash: ' stroke-dasharray="12 4"',
};

// One short line per line style of the software, with its marker and a label such as "p2".
function swatch(row: ProvenanceRow): string {
  if (!props.bySoftware || !row.style) return '';
  const { color, symbol } = row.style;
  const lines = row.variants.length ? row.variants : [{ dash: 'solid', short: '' }];
  const height = lines.length > 1 ? 10 + lines.length * 16 : 22;
  const body = lines
    .map((line, index) => {
      const y = lines.length > 1 ? 12 + index * 16 : 11;
      const label =
        lines.length > 1 && line.short
          ? `<text x="36" y="${y + 4}" font-size="10.5" fill="currentColor" opacity=".7">${line.short.replace(/[<&>"]/g, '')}</text>`
          : '';
      return `<line x1="1" x2="29" y1="${y}" y2="${y}" stroke="${color}" stroke-width="2.2"${dashArray[line.dash] || ''}/>${markerSvg(symbol, 15, y, 4.5, color)}${label}`;
    })
    .join('');
  return `<svg width="58" height="${height}" viewBox="0 0 58 ${height}" aria-hidden="true">${body}</svg>`;
}
</script>

<template>
  <section class="plot-leg" aria-label="Legend and provenance">
    <div class="pl-head">
      <h3>Legend and provenance</h3>
      <a :href="benchmark.url" target="_blank" rel="noopener noreferrer"
        >Benchmark {{ benchmark.title
        }}<template v-if="benchmark.version"> v{{ benchmark.version }}</template> ↗</a
      >
    </div>
    <div class="pl-cols" aria-hidden="true">
      <span>Curve</span><span>Software and version</span><span>Published</span
      ><span>Provenance record (RO-Crate)</span>
    </div>
    <ul class="pl-list">
      <li
        v-for="row in rows"
        :key="row.runId"
        class="pl-row"
        :class="{ 'not-plotted': !row.plotted }"
        :data-software="row.software"
      >
        <!-- eslint-disable-next-line vue/no-v-html -- markup built from fixed shapes and theme colours -->
        <span class="pl-sw" v-html="swatch(row)"></span>
        <div class="pl-c">
          <b
            ><a
              v-if="row.softwareUrl"
              :href="row.softwareUrl"
              target="_blank"
              rel="noopener noreferrer"
              >{{ rowTitle(row) }}</a
            ><template v-else>{{ rowTitle(row) }}</template></b
          >
        </div>
        <div class="pl-c">
          <span class="pl-k">Published</span>
          <span>{{ row.published }}</span>
          <span v-if="row.branch" class="pl-sub">branch {{ row.branch }}</span>
        </div>
        <div class="pl-c">
          <span class="pl-k">Provenance record (RO-Crate)</span>
          <a :href="row.record" target="_blank" rel="noopener noreferrer"
            >{{ row.recordLabel }} on RoHub&nbsp;↗</a
          >
        </div>
      </li>
    </ul>
    <div class="pl-foot">
      <p v-if="note">{{ note }}</p>
      <p v-if="missing.length">
        Not plotted (no values for these axes): {{ missing.map(rowTitle).join('; ') }}.
      </p>
      <p>Retrieved {{ formatRetrieved(retrieved) }} from the RoHub SPARQL endpoint.</p>
    </div>
  </section>
</template>
