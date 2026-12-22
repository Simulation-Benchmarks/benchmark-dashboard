<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import Dialog from 'primevue/dialog';
import Button from 'primevue/button';
import { guideOpen as visible, guideTag, tagSlug } from '../lib/guide';
import { api } from '../lib/api';
import type { Benchmark } from '../lib/models';
import {
  TAG_KINDS,
  benchmarkTags,
  isEmpty,
  rows as tableRows,
  safeUrl,
  tagGroup,
  text,
} from '../lib/platform';

const props = defineProps<{ benchmarks?: Benchmark[] }>();

// Table of tags: every tag in the benchmarks' metadata, by kind, with the
// benchmarks that use it. Meanings come from the metadata too; none yet.
interface TagRow {
  label: string;
  full: string;
  meaning: string;
  term: string;
  vocabulary: string;
  link: string;
  usedIn: string[];
}
const tagRows = ref(new Map<string, TagRow[]>());
async function loadTags(): Promise<void> {
  const byKind = new Map<string, Map<string, TagRow>>();
  const list = props.benchmarks || [];
  const results = await Promise.allSettled(
    list.map((benchmark) => api.benchmarkPlatform(benchmark.benchmark_url)),
  );
  results.forEach((result, index) => {
    if (result.status !== 'fulfilled') return;
    const part = result.value.benchmark?.benchmark || {};
    const title = list[index].benchmark_title.replace(/\s*\(version [^)]*\)$/, '');
    const found = benchmarkTags(part).map((tag) => [tagGroup(tag.kind), tag.label, tag.full]);
    const meanings = new Map(
      tableRows(part.tag_meanings).map((row) => [
        text(row.tag).toLowerCase(),
        {
          meaning: isEmpty(row.meaning) ? '–' : text(row.meaning),
          term: isEmpty(row.term) ? '' : text(row.term),
          vocabulary: isEmpty(row.vocabulary) ? '' : text(row.vocabulary),
          link: safeUrl(row.link),
        },
      ]),
    );
    if (!isEmpty(part.research_field)) {
      found.push(['field', text(part.research_field), text(part.research_field)]);
    }
    for (const [kind, label, full] of found) {
      const rows = byKind.get(kind) || new Map<string, TagRow>();
      const known = meanings.get(full.toLowerCase()) || meanings.get(label.toLowerCase());
      const row = rows.get(label) || {
        label,
        full,
        meaning: known?.meaning || '–',
        term: known?.term || '',
        vocabulary: known?.vocabulary || '',
        link: known?.link || '',
        usedIn: [],
      };
      if (!row.usedIn.includes(title)) row.usedIn.push(title);
      rows.set(label, row);
      byKind.set(kind, rows);
    }
  });
  tagRows.value = new Map([...byKind].map(([kind, rows]) => [kind, [...rows.values()]]));
}
const tagClass = (kind: string, label: string) =>
  kind === 'vv'
    ? ['vv', /valid/i.test(label) ? 'vv-val' : 'vv-ver']
    : kind === 'field'
      ? ['tag', 'tag-field']
      : ['tag', `tag-${kind}`];
const tagFocus = ref('');

// Opened from a tag: show the table and its row (or the kind's rows).
watch(
  () => [visible.value, guideTag.value] as const,
  async ([open, target]) => {
    if (!open) {
      guideTag.value = null;
      return;
    }
    void loadTags();
    if (!target) return;
    await new Promise((resolve) => setTimeout(resolve, 250));
    await nextTick();
    const id = target === 'tags' ? 'help-tags' : tagSlug(target);
    const element =
      document.getElementById(id) ||
      document.getElementById(tagSlug(target.split(':')[0])) ||
      document.getElementById('help-tags');
    tagFocus.value = element?.id || '';
    element?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  },
);

interface TourStep {
  selector: string;
  fallback?: string;
  title: string;
  description: string;
}
// Steps for every page; a tour shows only the steps whose element is on the current page.
const steps: TourStep[] = [
  {
    selector: '.lp-search',
    title: 'Search',
    description:
      'Search benchmarks by title or description, or by the software that has published results for them.',
  },
  {
    selector: '.search-state',
    title: 'Your search',
    description:
      'The catalogue shows only matching benchmarks. Clear the search with ✕, or go back to the start page.',
  },
  {
    selector: '.benchmark-grid',
    title: 'Choose a benchmark',
    description:
      'Open a row with the arrow to see its software, parameters, metrics and links, or select its title to open the benchmark.',
  },
  {
    selector: '.notebook-action',
    title: 'Run the benchmark yourself',
    description: 'Open the benchmark repository in Jupyter, or follow its source and RoHub links.',
  },
  {
    selector: '.reload-button',
    title: 'Reload',
    description: 'Request the latest benchmarks and results instead of the five-minute cache.',
  },
  {
    selector: '.runs-grid',
    title: 'Published results by software',
    description:
      'Each software keeps one colour throughout the dashboard. Open a result for its values, or follow its source, RoHub and named graph links.',
  },
  {
    selector: '.toolbar .search',
    title: 'Find results',
    description:
      'Search by software, version or date. Turn off Latest releases only to include results from other branches.',
  },
  {
    selector: '.compare-trigger',
    title: 'Compare results',
    description: 'Select two or more results of this benchmark, then choose Compare.',
  },
  {
    selector: '.ws-tabs .p-tablist',
    title: 'Plot and all values',
    description:
      'The comparison has two tabs. Each has its own address, so you can share a link to either.',
  },
  {
    selector: '.axis-groups',
    title: 'Choose what to plot',
    description:
      'Pick the x and y columns and their scales. Lines are split by software and, where it varies, by a parameter such as element degree.',
  },
  {
    selector: '.plot-leg',
    title: 'Legend and provenance',
    description:
      'Every curve with its software version, publication date and RO-Crate on RoHub. Hover a row to highlight its curves.',
  },
  {
    selector: '.download-button',
    title: 'Download',
    description:
      'Save the values as CSV or JSON, or the figure as PNG or SVG with its provenance drawn in and stored as metadata.',
  },
  {
    selector: '.value-actions',
    title: 'Values and queries',
    description:
      'Sort, filter and add formula columns in the spreadsheet; the plot follows. SPARQL query shows the query behind each result.',
  },
  {
    selector: '.log-launcher',
    title: 'Query log',
    description: 'Logs lists the live queries to RoHub, with their status and duration.',
  },
  {
    selector: '.theme-switch',
    title: 'Appearance',
    description: 'Switch between the light and the dark theme.',
  },
];
const tourVisible = ref(false);
const stepIndex = ref(0);
const card = ref<HTMLElement | null>(null);
const cardStyle = ref<Record<string, string>>({ top: '16px', left: '16px' });
const tourSteps = ref<TourStep[]>(steps);
const currentStep = computed(() => tourSteps.value[stepIndex.value]);
let highlighted: HTMLElement | null = null;
let timer: number | undefined;

function clearHighlight(): void {
  highlighted?.classList.remove('tour-target');
  highlighted = null;
}

function resolveElement(): HTMLElement | null {
  const { selector, fallback } = currentStep.value;
  return (
    document.querySelector<HTMLElement>(selector) ||
    (fallback ? document.querySelector<HTMLElement>(fallback) : null)
  );
}

async function positionTour(scroll = false): Promise<void> {
  await nextTick();
  const element = resolveElement();
  if (element && scroll) element.scrollIntoView({ behavior: 'smooth', block: 'center' });
  clearHighlight();
  if (element) {
    element.classList.add('tour-target');
    highlighted = element;
  }
  window.clearTimeout(timer);
  timer = window.setTimeout(() => {
    if (!card.value) return;
    const width = Math.min(360, window.innerWidth - 32);
    const height = card.value.offsetHeight || 240;
    const rect = element?.getBoundingClientRect();
    const top = rect
      ? rect.top < height + 48
        ? rect.bottom + 16
        : rect.top - height - 16
      : (window.innerHeight - height) / 2;
    const left = rect ? rect.left + rect.width / 2 - width / 2 : (window.innerWidth - width) / 2;
    cardStyle.value = {
      top: `${Math.max(16, Math.min(top, window.innerHeight - height - 16))}px`,
      left: `${Math.max(16, Math.min(left, window.innerWidth - width - 16))}px`,
      width: `${width}px`,
    };
  }, 220);
}

function startTour(): void {
  visible.value = false;
  tourSteps.value = steps.filter((step) => document.querySelector(step.selector));
  if (!tourSteps.value.length) return;
  tourVisible.value = true;
  stepIndex.value = 0;
  void positionTour(true);
}

function closeTour(): void {
  tourVisible.value = false;
  window.clearTimeout(timer);
  clearHighlight();
}

function nextStep(): void {
  if (stepIndex.value === tourSteps.value.length - 1) closeTour();
  else {
    stepIndex.value++;
    void positionTour(true);
  }
}

function previousStep(): void {
  if (stepIndex.value > 0) {
    stepIndex.value--;
    void positionTour(true);
  }
}

function onViewportChange(): void {
  if (tourVisible.value) void positionTour();
}
onMounted(() => {
  window.addEventListener('resize', onViewportChange);
  window.addEventListener('scroll', onViewportChange);
});
onBeforeUnmount(() => {
  closeTour();
  window.removeEventListener('resize', onViewportChange);
  window.removeEventListener('scroll', onViewportChange);
});
</script>

<template>
  <button class="help-link" type="button" @click="visible = true">
    <i class="pi pi-question-circle" aria-hidden="true"></i><span>User guide</span>
  </button>
  <Dialog
    v-model:visible="visible"
    modal
    maximizable
    :style="{ width: 'min(960px, 94vw)' }"
    :content-style="{ height: 'min(760px, 82vh)', overflow: 'auto' }"
  >
    <template #header><h2>User guide</h2></template>
    <section class="help-section intro">
      <div class="intro-actions">
        <Button label="Tour this page" icon="pi pi-directions" size="small" @click="startTour" />
      </div>
      <p>
        The platform shows published results of different simulation codes for the same benchmark
        problem side by side, with the data and provenance behind each one. Results are not ranked.
      </p>
    </section>
    <section class="help-section">
      <h3>Using the platform</h3>
      <div class="help-grid">
        <article class="help-card">
          <h4>1. Search</h4>
          <p>
            On the start page, search for a benchmark or a software. The catalogue then shows only
            matching benchmarks; clear the search or go back to the start page from the bar above
            the table.
          </p>
        </article>
        <article class="help-card">
          <h4>2. Look at a benchmark</h4>
          <p>
            In the catalogue, open a row to see the software with results, the parameters and
            metrics, other versions, and links to RoHub, the source code and Jupyter.
          </p>
        </article>
        <article class="help-card">
          <h4>3. Choose results</h4>
          <p>
            On a benchmark's page, results are grouped by software, each in its own colour. Turn off
            Latest releases only to include other branches. Select two or more and choose Compare,
            or open a single result.
          </p>
        </article>
        <article class="help-card">
          <h4>4. Plot</h4>
          <p>
            The plot starts with element size against an error metric where the benchmark has them,
            on log axes with reference slopes. Colour and marker show the software, line style a
            parameter such as element degree. Zoom with the plot's toolbar.
          </p>
        </article>
        <article class="help-card">
          <h4>5. Check the provenance</h4>
          <p>
            The legend under the plot lists each result's software version, publication date, branch
            and RO-Crate on RoHub. Hover a row to highlight its curves.
          </p>
        </article>
        <article class="help-card">
          <h4>6. All values</h4>
          <p>
            Sort, filter and add formula columns in the spreadsheet; the plot and the downloads
            follow. SPARQL query shows the query behind each result.
          </p>
        </article>
        <article class="help-card">
          <h4>7. Download</h4>
          <p>
            Save the values as CSV, or as JSON with each result's record, and the figure as PNG or
            SVG with the provenance legend drawn in and stored as metadata.
          </p>
        </article>
        <article class="help-card">
          <h4>8. Reload and trace</h4>
          <p>
            Reload bypasses the five-minute cache. Logs lists the live queries to RoHub with their
            status.
          </p>
        </article>
      </div>
    </section>
    <section id="help-tags" class="help-section" :class="{ on: tagFocus === 'help-tags' }">
      <h3>Tags</h3>
      <p>
        Tags under a benchmark's name describe the problem; select one to come here. They come from
        the benchmark's metadata in its results' RO-Crates on RoHub. Each is linked to the matching
        term of a controlled vocabulary in the
        <a href="https://terminology.tib.eu" target="_blank" rel="noopener noreferrer"
          >TIB Terminology Service</a
        >, where there is one.
      </p>
      <div class="help-tags-wrap">
        <table class="help-tags">
          <thead>
            <tr>
              <th>Tag</th>
              <th>Meaning</th>
              <th>Vocabulary term</th>
              <th>Used in</th>
            </tr>
          </thead>
          <tbody v-for="kind in TAG_KINDS" :key="kind.kind">
            <tr
              :id="tagSlug(kind.kind)"
              class="tg-cat"
              :class="{ on: tagFocus === tagSlug(kind.kind) }"
            >
              <th colspan="4">
                {{ kind.label }} <span class="tg-about">{{ kind.about }}</span>
              </th>
            </tr>
            <template v-if="tagRows.get(kind.kind)?.length">
              <tr
                v-for="row in tagRows.get(kind.kind)"
                :id="tagSlug(`${kind.kind}:${row.label}`)"
                :key="row.label"
                :class="{ on: tagFocus === tagSlug(`${kind.kind}:${row.label}`) }"
              >
                <td>
                  <span
                    :class="tagClass(kind.kind, row.label)"
                    :title="row.full !== row.label ? row.full : undefined"
                    >{{ row.label }}</span
                  >
                  <span v-if="row.full !== row.label" class="tg-full">{{ row.full }}</span>
                </td>
                <td>{{ row.meaning }}</td>
                <td class="tg-term">
                  <a
                    v-if="row.link"
                    :href="row.link"
                    target="_blank"
                    rel="noopener noreferrer"
                    :title="`Open “${row.term || row.label}” in the TIB Terminology Service`"
                    >{{ row.term || row.label
                    }}<i class="pi pi-external-link" aria-hidden="true"></i></a
                  ><span v-else>–</span>
                  <span v-if="row.link && row.vocabulary" class="tg-voc">{{ row.vocabulary }}</span>
                </td>
                <td>{{ row.usedIn.join(', ') }}</td>
              </tr>
            </template>
            <tr v-else>
              <td>–</td>
              <td>–</td>
              <td>–</td>
              <td>–</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
    <section class="help-section">
      <h3>Benchmarks and code on GitHub</h3>
      <div class="resource-list">
        <a href="https://github.com/Simulation-Benchmarks" target="_blank" rel="noopener noreferrer"
          >Simulation-Benchmarks</a
        >
        <a
          href="https://github.com/Simulation-Benchmarks/benchmark-dashboard"
          target="_blank"
          rel="noopener noreferrer"
          >benchmark-dashboard</a
        >
      </div>
    </section>
  </Dialog>
  <template v-if="tourVisible">
    <div class="tour-overlay" @click="closeTour"></div>
    <aside
      ref="card"
      class="tour-card"
      :style="cardStyle"
      role="dialog"
      aria-modal="true"
      aria-label="Guided tour"
      @click.stop
    >
      <button type="button" class="tour-close" aria-label="Close guided tour" @click="closeTour">
        <i class="pi pi-times"></i>
      </button>
      <div class="tour-count">Step {{ stepIndex + 1 }} of {{ tourSteps.length }}</div>
      <h3>{{ currentStep.title }}</h3>
      <p>{{ currentStep.description }}</p>
      <div class="tour-actions">
        <button
          type="button"
          class="tour-secondary"
          :disabled="stepIndex === 0"
          @click="previousStep"
        >
          Back
        </button>
        <div class="tour-actions-right">
          <button type="button" class="tour-secondary" @click="closeTour">Close</button
          ><button type="button" class="tour-primary" @click="nextStep">
            {{ stepIndex === tourSteps.length - 1 ? 'Finish' : 'Next' }}
          </button>
        </div>
      </div>
    </aside>
  </template>
</template>
