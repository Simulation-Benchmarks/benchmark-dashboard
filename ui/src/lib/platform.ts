// Metadata for the validation platform, read from a run's RO-Crate
// (GET /api/platform-metadata). benchmantic writes it; a field with no value
// yet is a placeholder "‹label›", shown as such.

import type { Run } from './models';

export type PlatformValue = unknown;
export type PlatformRow = Record<string, PlatformValue>;

export interface PlatformMetadata {
  run_id: string;
  benchmark: { benchmark?: Record<string, PlatformValue> } & Record<string, PlatformValue>;
  implementations: Record<string, Record<string, PlatformValue>>;
  files: string[];
}

export function isPlaceholder(value: PlatformValue): boolean {
  return typeof value === 'string' && /^‹.*›$/.test(value.trim());
}

export function isEmpty(value: PlatformValue): boolean {
  return (
    value === null ||
    value === undefined ||
    value === '' ||
    (Array.isArray(value) && value.length === 0) ||
    isPlaceholder(value)
  );
}

/** A table field: rows, or [] when it is still a placeholder. */
export function rows(value: PlatformValue): PlatformRow[] {
  return Array.isArray(value)
    ? value.filter((row): row is PlatformRow => !!row && typeof row === 'object')
    : [];
}

// Short forms of the QUDT units benchmantic writes (unit:M, unit:PA-SEC, ...).
const UNITS: Record<string, string> = {
  UNITLESS: '–',
  NUM: '–',
  M: 'm',
  M2: 'm²',
  M3: 'm³',
  SEC: 's',
  KiloGM: 'kg',
  'KiloGM-PER-M3': 'kg/m³',
  PA: 'Pa',
  'PA-SEC': 'Pa·s',
  'M2-PER-SEC': 'm²/s',
  'M-PER-SEC': 'm/s',
  'RAD-PER-SEC': 'rad/s',
  'PER-SEC': '1/s',
  DEG: '°',
  K: 'K',
  N: 'N',
  RAD: 'rad',
};

export function unit(value: PlatformValue): string {
  if (typeof value !== 'string' || !value) return '–';
  const key = value.replace(/^(unit:|https?:\/\/qudt\.org\/vocab\/unit\/)/, '');
  return UNITS[key] ?? key;
}

/** A unit after a value: nothing for dimensionless quantities. */
export function unitText(value: PlatformValue): string {
  const short = unit(value);
  return short === '–' ? '' : short;
}

export function text(value: PlatformValue): string {
  if (value === null || value === undefined || value === '' || isPlaceholder(value)) return '–';
  if (Array.isArray(value)) return value.map(text).join(', ');
  if (typeof value === 'object') {
    const record = value as Record<string, PlatformValue>;
    if (typeof record.name === 'string') return record.name;
    if (typeof record.label === 'string') return record.label;
    return JSON.stringify(value);
  }
  return String(value);
}

/** The implementation entry of a run: the only one, or the one named like the run's software. */
export function implementationOf(
  metadata: PlatformMetadata | undefined,
  run: Run,
): Record<string, PlatformValue> | null {
  const entries = Object.entries(metadata?.implementations || {});
  if (!entries.length) return null;
  if (entries.length === 1) return entries[0][1];
  const name = (run.software_name || '').toLocaleLowerCase();
  const match = entries.find(
    ([key, value]) =>
      key.toLocaleLowerCase() === name || text(value.software_name).toLocaleLowerCase() === name,
  );
  return match ? match[1] : null;
}

/** The software rows of section 4, in the mockup's order. */
export const SOFTWARE_FIELDS: [key: string, label: string][] = [
  ['software_version', 'Version'],
  ['implementation_type', 'Implementation'],
  ['language', 'Language'],
  ['discretization', 'Numerical method'],
  ['element_family', 'Element family / scheme'],
  ['cell_type', 'Cell type'],
  ['solver', 'Solver'],
  ['environment', 'Environment'],
  ['container', 'Container image'],
  ['workflow', 'Workflow'],
  ['dependencies', 'Dependencies'],
  ['software_url', 'Website'],
  ['software_repository', 'Source code'],
];
export interface BenchmarkPlatform {
  benchmark_url: string;
  run_id: string | null;
  benchmark: { benchmark?: Record<string, PlatformValue> } & Record<string, PlatformValue>;
}

export type TagKind = 'vv-ver' | 'vv-val' | 'field' | 'model' | 'regime' | 'dim' | 'study';
export interface Tag {
  kind: TagKind;
  label: string;
}

function items(value: PlatformValue): string[] {
  if (isEmpty(value)) return [];
  const list = Array.isArray(value) ? value : String(value).split(',');
  return list.map((item) => text(item).trim()).filter((item) => item && !isPlaceholder(item));
}

function capitalise(value: string): string {
  return value.charAt(0).toLocaleUpperCase() + value.slice(1);
}

/** The benchmark's tags, as in the mockup; fields without a value give no tag. */
export function benchmarkTags(part: Record<string, PlatformValue> | undefined): Tag[] {
  if (!part) return [];
  const tags: Tag[] = [];
  for (const vv of items(part.vv_type)) {
    tags.push({ kind: /valid/i.test(vv) ? 'vv-val' : 'vv-ver', label: capitalise(vv) });
  }
  const groups: [TagKind, string][] = [
    ['model', 'governing_equations'],
    ['regime', 'regime'],
    ['dim', 'dimension'],
    ['study', 'study_type'],
  ];
  for (const [kind, key] of groups) {
    for (const label of items(part[key])) tags.push({ kind, label: capitalise(label) });
  }
  return tags;
}

/** The benchmark part shared by the compared results: the first one that has it. */
export function benchmarkPart(
  runs: Run[],
  byRun: Map<string, PlatformMetadata>,
): Record<string, PlatformValue> {
  for (const run of runs) {
    const part = byRun.get(run.run_id)?.benchmark?.benchmark;
    if (part && Object.keys(part).length) return part;
  }
  return {};
}

/** Text of a field, or a dash when the metadata has no value for it. */
export function show(value: PlatformValue): string {
  return isEmpty(value) ? '–' : text(value);
}

/** The kinds of tag, in the order they are shown, with the metadata field each comes from. */
export const TAG_KINDS: { kind: string; label: string; field: string; about: string }[] = [
  {
    kind: 'vv',
    label: 'Type of check',
    field: 'vv_type',
    about:
      'Verification: results are compared with an exact solution. Validation: with measurements.',
  },
  {
    kind: 'field',
    label: 'Research field',
    field: 'research_field',
    about: 'The research field the benchmark belongs to.',
  },
  {
    kind: 'model',
    label: 'Governing equations',
    field: 'governing_equations',
    about: 'The equations the simulations solve.',
  },
  { kind: 'regime', label: 'Regime', field: 'regime', about: 'The physical regime.' },
  {
    kind: 'dim',
    label: 'Dimension',
    field: 'dimension',
    about: 'The spatial dimension of the model.',
  },
  {
    kind: 'study',
    label: 'Study type',
    field: 'study_type',
    about: 'What the comparison looks at.',
  },
];
export const tagGroup = (kind: string) => (kind.startsWith('vv') ? 'vv' : kind);
