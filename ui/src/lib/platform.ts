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
  ['configurations_run', 'Configurations run'],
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
  /** shown on the tag: short */
  label: string;
  /** the whole text from the metadata (hover, the user guide) */
  full: string;
}

/** A list field's items; a text is split at commas, but not inside brackets. */
function items(value: PlatformValue): string[] {
  if (isEmpty(value)) return [];
  let list: unknown[];
  if (Array.isArray(value)) list = value;
  else {
    list = [];
    let depth = 0;
    let current = '';
    for (const ch of String(text(value))) {
      if ('([{'.includes(ch)) depth += 1;
      if (')]}'.includes(ch)) depth = Math.max(0, depth - 1);
      if (ch === ',' && depth === 0) {
        list.push(current);
        current = '';
      } else current += ch;
    }
    list.push(current);
  }
  return list
    .map((item) => text(item as PlatformValue).trim())
    .filter((item) => item && !isPlaceholder(item));
}

function capitalise(value: string): string {
  return value.charAt(0).toLocaleUpperCase() + value.slice(1);
}

const TAG_MAX = 30;
/** A tag's short form: without what is in brackets and a trailing "equation(s)",
 * cut at a word if still long. */
export function shortTag(full: string): string {
  let label = full
    .replace(/\s*[([][^)\]]*[)\]]?/g, '')
    .replace(/\s+equations?$/i, '')
    .replace(/\s+/g, ' ')
    .trim();
  if (!label) label = full.trim();
  if (label.length <= TAG_MAX) return label;
  const words = label.split(' ');
  let out = '';
  for (const word of words) {
    if ((out ? out.length + 1 : 0) + word.length > TAG_MAX - 1) break;
    out = out ? `${out} ${word}` : word;
  }
  return `${out || label.slice(0, TAG_MAX - 1)}…`;
}

/** The benchmark's tags, as in the mockup; fields without a value give no tag,
 * the same tag twice is shown once. */
export function benchmarkTags(part: Record<string, PlatformValue> | undefined): Tag[] {
  if (!part) return [];
  const tags: Tag[] = [];
  const seen = new Set<string>();
  const add = (kind: TagKind, full: string) => {
    const label = capitalise(shortTag(full));
    const key = label.toLowerCase();
    if (seen.has(key)) return;
    seen.add(key);
    tags.push({ kind, label, full: capitalise(full) });
  };
  for (const vv of items(part.vv_type)) add(/valid/i.test(vv) ? 'vv-val' : 'vv-ver', vv);
  const groups: [TagKind, string][] = [
    ['model', 'governing_equations'],
    ['regime', 'regime'],
    ['dim', 'dimension'],
    ['study', 'study_type'],
  ];
  for (const [kind, key] of groups) {
    for (const full of items(part[key])) add(kind, full);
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

/** A web address from the metadata, only if it is http(s) (never javascript: or data:). */
export function safeUrl(value: PlatformValue): string {
  if (isEmpty(value)) return '';
  const url = text(value).trim();
  return /^https?:\/\//i.test(url) ? url : '';
}

/** The geometry picture's credit, as the metadata gives it (the picture itself comes from the RO-Crate). */
export interface GeometryImage {
  source: 'repository' | 'paper' | 'drawing' | 'wikimedia' | '';
  credit: string;
  page: string;
  author: string;
  license: string;
  licenseUrl: string;
  article: string;
}
const filled = (value: PlatformValue) => (isEmpty(value) ? '' : text(value));
export function geometryImage(part: Record<string, PlatformValue>): GeometryImage | null {
  if (isEmpty(part.geometry_figure) && !safeUrl(part.geometry_image)) return null;
  const source = filled(part.geometry_image_source);
  return {
    source:
      source === 'repository' ||
      source === 'paper' ||
      source === 'drawing' ||
      source === 'wikimedia'
        ? source
        : '',
    credit: filled(part.geometry_image_credit),
    page: safeUrl(part.geometry_image_page),
    author: filled(part.geometry_image_author),
    license: filled(part.geometry_image_license),
    licenseUrl: safeUrl(part.geometry_image_license_url),
    article: source === 'wikimedia' ? safeUrl(part.wikipedia_article) : '',
  };
}

/** The reference page's title, from the kind of reference the metadata names. */
export function referenceTitle(part: Record<string, PlatformValue> | null | undefined): string {
  const kind = part ? text(part.reference_type).toLowerCase() : '';
  return (
    {
      exact: 'Exact solution',
      manufactured: 'Manufactured solution',
      numerical: 'Reference solution',
      experimental: 'Experimental data',
    }[kind] ?? 'Reference solution'
  );
}

/** A curve of the reference solution along one coordinate, as benchmantic evaluated it. */
export interface ProfileCurve {
  label: string;
  unit: string;
  style: 'solid' | 'dashed';
  values: number[];
}
export interface Profiles {
  x: { symbol: string; label: string; unit: string; values: number[] };
  curves: ProfileCurve[];
}

/** benchmark.reference_profiles with its points, or null when it has none (yet). */
export function profilesOf(value: PlatformValue): Profiles | null {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return null;
  const v = value as Record<string, unknown>;
  const x = v.x as Record<string, unknown> | undefined;
  const xs = x?.values;
  if (!x || !Array.isArray(xs) || xs.length < 2 || !Array.isArray(v.curves)) return null;
  const curves = (v.curves as Record<string, unknown>[])
    .filter((c) => Array.isArray(c?.values) && (c.values as unknown[]).length === xs.length)
    .map((c) => ({
      label: String(c.label ?? ''),
      unit: String(c.unit ?? ''),
      style: c.style === 'dashed' ? ('dashed' as const) : ('solid' as const),
      values: (c.values as unknown[]).map(Number),
    }));
  if (!curves.length) return null;
  return {
    x: {
      symbol: String(x.symbol ?? ''),
      label: String(x.label ?? x.symbol ?? ''),
      unit: String(x.unit ?? ''),
      values: xs.map(Number),
    },
    curves,
  };
}

/** m^2/s^2 -> m²/s², s^-1 -> s⁻¹ */
export function prettyUnit(unitText: string): string {
  const sup: Record<string, string> = { '-': '⁻', '1': '¹', '2': '²', '3': '³', '4': '⁴' };
  return unitText.replace(/\^\{?(-?\d)\}?/g, (_, p: string) =>
    [...p].map((ch) => sup[ch] ?? ch).join(''),
  );
}
