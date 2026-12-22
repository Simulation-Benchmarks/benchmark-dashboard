<script setup lang="ts">
// Details of a comparison, "What lies behind the numbers", laid out as in the
// platform mockup. Values come from the results' metadata on RoHub (the
// metadata files in each result's RO-Crate) and the published result itself;
// a field without such data shows a dash.
import { computed } from 'vue';
import { texBlock, texCell, texInline, texText } from '../lib/math';
import type { DetailsSection } from '../lib/router';
import type { Run } from '../lib/models';
import { softwareName, type SoftwareStyle } from '../lib/softwareStyle';
import GeometryFigure from './GeometryFigure.vue';
import ReferenceProfiles from './ReferenceProfiles.vue';
import {
  implementationOf,
  isEmpty,
  profilesOf,
  referenceTitle,
  rows,
  show,
  text,
  unit,
  unitText,
  type PlatformMetadata,
  type PlatformValue,
} from '../lib/platform';

const props = defineProps<{
  runs: Run[];
  styles: Map<string, SoftwareStyle>;
  part: Record<string, PlatformValue>;
  byRun: Map<string, PlatformMetadata>;
  fallbackTitle: string;
  fallbackVersion: string | null;
  section: DetailsSection;
}>();

const field = (key: string) => props.part[key];
const profiles = computed(() => profilesOf(props.part.reference_profiles));
const table = (key: string) => rows(props.part[key]);

const columns = computed(() =>
  props.runs.map((run) => ({
    run,
    name: softwareName(run),
    color: props.styles.get(softwareName(run))?.color,
    impl: implementationOf(props.byRun.get(run.run_id), run),
  })),
);
type Column = (typeof columns.value)[number];
const impl = (column: Column, key: string): PlatformValue => column.impl?.[key];
// Tool-specific settings: "aspect: value" per row.
function settingsText(value: PlatformValue): PlatformValue {
  const list = rows(value);
  return list.length
    ? list.map((row) => `${text(row.aspect)}: ${text(row.value)}`).join('; ')
    : null;
}

// Text that may hold $…$ formulas; a dash when the metadata has none.
const observedOrder = texInline(
  String.raw`p = \log_2\left(e_{\text{coarse}} / e_{\text{fine}}\right)`,
);
function mathText(value: PlatformValue): string {
  return isEmpty(value) ? '–' : texText(text(value));
}
function isUrl(value: PlatformValue): value is string {
  return typeof value === 'string' && /^https?:\/\//.test(value);
}
function published(value: string | null): string {
  if (!value) return '–';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toISOString().slice(0, 10);
}

const softwareRows: [label: string, value: (column: Column) => PlatformValue, chip?: boolean][] = [
  ['Version', (column) => impl(column, 'software_version')],
  ['Implementation', (column) => impl(column, 'implementation_type'), true],
  ['Repository', (column) => impl(column, 'software_repository')],
  ['Discretization', (column) => impl(column, 'discretization')],
  ['Nonlinear solver', (column) => impl(column, 'nonlinear_solver')],
  ['Linear solver', (column) => impl(column, 'linear_solver')],
  ['Stopping rule', (column) => impl(column, 'stopping_rule')],
  ['Tool-specific settings', (column) => settingsText(impl(column, 'settings'))],
];
</script>

<template>
  <div class="rep">
    <div class="ctx-main">
      <!-- 1 Setup -->
      <section v-if="section === 'setup'" id="g-case" class="card">
        <h2><span class="n">1</span>Setup</h2>
        <p v-html="mathText(field('domain'))"></p>
        <div class="r-two">
          <figure>
            <GeometryFigure
              :part="props.part"
              :benchmark-url="props.runs[0]?.benchmark_url"
              :caption="isEmpty(field('geometry_caption')) ? '' : text(field('geometry_caption'))"
              box-class="geo-ph"
            />
            <figcaption>
              Figure 1.<template v-if="!isEmpty(field('geometry_caption'))">
                {{ text(field('geometry_caption')) }}</template
              >
            </figcaption>
          </figure>
          <div class="col">
            <h3 style="margin: 0">Domain</h3>
            <p class="small">
              Main dimensions are given in Figure 1; the values below follow from them.
            </p>
            <div class="tbl">
              <table>
                <tbody>
                  <tr v-for="(row, index) in table('domain_quantities')" :key="index">
                    <th>{{ show(row.name) }}</th>
                    <td class="num">{{ show(row.value) }} {{ unitText(row.unit) }}</td>
                  </tr>
                  <tr>
                    <th>Coordinates</th>
                    <td class="num">{{ show(field('dimension')) }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <h3>Boundary conditions</h3>
        <div class="tbl">
          <table>
            <thead>
              <tr>
                <th>Boundary</th>
                <th>Condition</th>
                <th>Value</th>
              </tr>
            </thead>
            <tbody>
              <template v-if="table('boundary_conditions').length">
                <tr v-for="(row, index) in table('boundary_conditions')" :key="index">
                  <th>{{ show(row.boundary) }}</th>
                  <td>{{ show(row.condition) }}</td>
                  <td class="num">{{ show(row.value) }}</td>
                </tr>
              </template>
              <tr v-else>
                <th>–</th>
                <td>–</td>
                <td class="num">–</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="r-two">
          <div class="col">
            <h3 style="margin: 0">Model parameters</h3>
            <p class="small">Physical inputs of the benchmark.</p>
            <div class="tbl">
              <table>
                <tbody>
                  <template v-if="table('model_parameters').length">
                    <tr v-for="row in table('model_parameters')" :key="text(row.name)">
                      <th>{{ show(row.name) }}</th>
                      <td class="num">
                        {{ show(row.value ?? row.values) }} {{ unitText(row.unit) }}
                      </td>
                    </tr>
                  </template>
                  <tr v-else>
                    <th>–</th>
                    <td class="num">–</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
          <div class="col">
            <h3 style="margin: 0">Derived quantities</h3>
            <p class="small">Follow from the parameters above.</p>
            <div class="tbl">
              <table>
                <tbody>
                  <template v-if="table('derived_quantities').length">
                    <tr v-for="(row, index) in table('derived_quantities')" :key="index">
                      <th v-html="mathText(row.name)"></th>
                      <td
                        class="tex"
                        v-html="isEmpty(row.formula) ? '–' : texCell(text(row.formula))"
                      ></td>
                      <td class="num" v-html="mathText(row.value)"></td>
                    </tr>
                  </template>
                  <tr v-else>
                    <th>–</th>
                    <td>–</td>
                    <td class="num">–</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <h3>Numerical parameters</h3>
        <p class="small" v-html="mathText(field('configuration_notes'))"></p>
        <div class="tbl">
          <table>
            <thead>
              <tr>
                <th>Parameter</th>
                <th>Values</th>
                <th>Unit</th>
              </tr>
            </thead>
            <tbody>
              <template v-if="table('numerical_parameters').length">
                <tr v-for="row in table('numerical_parameters')" :key="text(row.name)">
                  <th>{{ show(row.name) }}</th>
                  <td class="num">{{ show(row.values ?? row.value) }}</td>
                  <td class="num">{{ row.unit ? unit(row.unit) : '–' }}</td>
                </tr>
              </template>
              <tr v-else>
                <th>–</th>
                <td class="num">–</td>
                <td class="num">–</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="tbl">
          <table>
            <thead>
              <tr>
                <th>Level</th>
                <th>Configuration</th>
                <th>Description</th>
              </tr>
            </thead>
            <tbody>
              <template v-if="table('configurations').length">
                <tr v-for="(row, index) in table('configurations')" :key="text(row.id)">
                  <th>{{ index + 1 }}</th>
                  <td class="num">{{ show(row.id) }}</td>
                  <td>{{ show(row.label) }}</td>
                </tr>
              </template>
              <tr v-else>
                <th>–</th>
                <td class="num">–</td>
                <td>–</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- 2 Reference solution (its title from the kind of reference: Exact solution, ...) -->
      <section v-if="section === 'reference'" id="g-ref" class="card">
        <h2><span class="n">2</span>{{ referenceTitle(props.part) }}</h2>
        <p
          v-html="
            mathText(
              isEmpty(field('reference_description'))
                ? field('reference_solution')
                : field('reference_description'),
            )
          "
        ></p>
        <div
          v-if="!isEmpty(field('reference_equations'))"
          class="eq tex big"
          v-html="texBlock(text(field('reference_equations')))"
        ></div>
        <div v-else class="eq">–</div>
        <div class="r-two">
          <figure>
            <ReferenceProfiles v-if="profiles" :profiles="profiles" />
            <div v-else class="eq">–</div>
          </figure>
          <div class="col">
            <h3 style="margin: 0">Reading the profiles</h3>
            <p v-html="mathText(field('reference_profile_notes'))"></p>
            <p
              v-if="!isEmpty(field('reference_validity'))"
              class="small"
              v-html="mathText(field('reference_validity'))"
            ></p>
          </div>
        </div>
      </section>

      <!-- 3 Comparison metrics -->
      <section v-if="section === 'metrics'" id="g-meas" class="card">
        <h2><span class="n">3</span>Comparison metrics</h2>
        <p v-if="table('metrics').length">
          {{ table('metrics').length }} metrics compare each result with the reference.
        </p>
        <div class="tbl">
          <table>
            <thead>
              <tr>
                <th>Metric</th>
                <th>Formula</th>
                <th>Ideal value</th>
                <th>Unit</th>
              </tr>
            </thead>
            <tbody>
              <template v-if="table('metrics').length">
                <tr v-for="row in table('metrics')" :key="text(row.name)">
                  <td>
                    <span class="num mono">{{ show(row.name) }}</span
                    ><br /><span class="small">{{
                      isEmpty(row.description) ? '–' : text(row.description)
                    }}</span>
                  </td>
                  <td
                    v-if="!isEmpty(row.formula)"
                    class="tex"
                    v-html="texCell(text(row.formula))"
                  ></td>
                  <td v-else>–</td>
                  <td>{{ show(row.ideal_value) }}</td>
                  <td class="num">{{ row.unit ? unit(row.unit) : '–' }}</td>
                </tr>
              </template>
              <tr v-else>
                <td>–</td>
                <td>–</td>
                <td>–</td>
                <td class="num">–</td>
              </tr>
            </tbody>
          </table>
        </div>
        <h3>How the errors are measured</h3>
        <ul class="plain">
          <li v-html="mathText(field('error_notes'))"></li>
          <li>Observed order between two levels: <span v-html="observedOrder"></span></li>
        </ul>
      </section>

      <!-- 4 Software and methods -->
      <section v-if="section === 'software'" id="g-tools" class="card">
        <h2><span class="n">4</span>Software and methods</h2>
        <div class="tbl">
          <table class="wide-t">
            <thead>
              <tr>
                <th></th>
                <th v-for="column in columns" :key="column.run.run_id">
                  <span class="tool"
                    ><span class="dot" :style="{ background: column.color }"></span
                    >{{ column.name }}</span
                  >
                </th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="[label, value, chip] in softwareRows" :key="label">
                <th>{{ label }}</th>
                <td v-for="column in columns" :key="column.run.run_id">
                  <template v-if="isEmpty(value(column))">–</template>
                  <span v-else-if="chip" class="chip">{{ text(value(column)) }}</span>
                  <a
                    v-else-if="isUrl(value(column))"
                    :href="value(column) as string"
                    target="_blank"
                    rel="noopener"
                    >{{ value(column) }}</a
                  >
                  <template v-else>{{ text(value(column)) }}</template>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- 5 Provenance -->
      <section v-if="section === 'provenance'" id="g-prov" class="card">
        <h2><span class="n">5</span>Provenance</h2>
        <div class="tbl">
          <table class="wide-t">
            <thead>
              <tr>
                <th></th>
                <th v-for="column in columns" :key="column.run.run_id">
                  <span class="tool"
                    ><span class="dot" :style="{ background: column.color }"></span
                    >{{ column.name }}</span
                  >
                </th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th>Submitted by</th>
                <td v-for="column in columns" :key="column.run.run_id">–</td>
              </tr>
              <tr>
                <th>Relation to software</th>
                <td v-for="column in columns" :key="column.run.run_id">–</td>
              </tr>
              <tr>
                <th>Submitted</th>
                <td v-for="column in columns" :key="column.run.run_id">
                  {{ published(column.run.datePublished) }}
                </td>
              </tr>
              <tr>
                <th>Computed on</th>
                <td v-for="column in columns" :key="column.run.run_id">
                  {{ show(impl(column, 'environment')) }}
                </td>
              </tr>
              <tr>
                <th>Computing time, finest level</th>
                <td v-for="column in columns" :key="column.run.run_id">–</td>
              </tr>
              <tr>
                <th>Provenance record</th>
                <td v-for="column in columns" :key="column.run.run_id">
                  <a :href="column.run.run_id" target="_blank" rel="noopener">RO-Crate on RoHub</a>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- 6 Submitter remarks -->
      <section v-if="section === 'remarks'" id="g-rem" class="card">
        <h2><span class="n">6</span>Submitter remarks</h2>
        <p class="small">Notes the submitters attached to their results, shown as entered.</p>
        <p>–</p>
      </section>

      <footer class="small">
        Benchmark:
        <a
          v-if="isUrl(field('repository'))"
          :href="field('repository') as string"
          target="_blank"
          rel="noopener"
          >{{ text(field('repository')).replace('https://github.com/', '') }}</a
        ><template v-else>–</template>
        ·
        <a
          v-if="!isEmpty(field('doi'))"
          :href="`https://doi.org/${text(field('doi'))}`"
          target="_blank"
          rel="noopener"
          >doi:{{ text(field('doi')) }}</a
        ><template v-else>–</template>
      </footer>
    </div>
  </div>
</template>
