import { formatPublishedDate } from './formatters';
import type { Run } from './models';
import type { Dash, PlotSeries } from './plot';
import { markerGlyph, softwareName, type SoftwareStyle } from './softwareStyle';

export interface BenchmarkRef {
  title: string;
  version: string | null;
  url: string;
}

export interface ProvenanceRow {
  runId: string;
  software: string;
  version: string | null;
  softwareUrl: string | null;
  published: string;
  branch: string | null;
  record: string;
  recordLabel: string;
  style: SoftwareStyle | undefined;
  plotted: boolean;
  /** Line styles of this software's curves, when lines are split further (e.g. by degree). */
  variants: { dash: Dash; label: string; short: string }[];
}

/** Short swatch label for a variant: "element_degree 2" → "p2", otherwise its value(s). */
export function shortVariant(variant: string): string {
  const parts = variant.split(' · ').map((part) => {
    const value = part.slice(part.lastIndexOf(' ') + 1);
    return /degree|order/i.test(part) ? `p${value}` : value;
  });
  return parts.join('·');
}

export function branchName(branchUrl: string | null): string | null {
  const index = branchUrl?.indexOf('/tree/') ?? -1;
  return branchUrl && index >= 0 ? decodeURIComponent(branchUrl.slice(index + 6)) : null;
}

export function recordLabel(runId: string): string {
  const id = runId.replace(/\/$/, '').split('/').at(-1) || runId;
  return `RO-Crate ${id.slice(0, 8)}`;
}

/** One legend row per compared result: what produced it, when, and the record to cite. */
export function provenanceRows(
  runs: Run[],
  styles: Map<string, SoftwareStyle>,
  plottedRuns: Set<string>,
  series: PlotSeries[] = [],
): ProvenanceRow[] {
  return runs.map((run) => {
    const software = softwareName(run);
    const variants = series
      .filter(
        (item) => item.software === software && item.variant && item.runIris.includes(run.run_id),
      )
      .map((item) => ({ dash: item.dash, label: item.variant, short: shortVariant(item.variant) }))
      .sort((a, b) => a.label.localeCompare(b.label, undefined, { numeric: true }));
    return {
      variants,
      runId: run.run_id,
      software,
      version: run.software_version,
      softwareUrl: run.software_url,
      published: formatPublishedDate(run.datePublished),
      branch: branchName(run.branch_url),
      record: run.run_id,
      recordLabel: recordLabel(run.run_id),
      style: styles.get(software),
      plotted: plottedRuns.has(run.run_id),
    };
  });
}

export const formatRetrieved = (date: Date) =>
  date.toLocaleString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });

export const rowTitle = (row: Pick<ProvenanceRow, 'software' | 'version'>) =>
  `${row.software}${row.version ? ` ${row.version}` : ''}`;

const escapeHtml = (value: string) =>
  value.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');

/** Lines drawn under an exported figure, in Plotly's annotation markup. */
export function annotationLines(
  benchmark: BenchmarkRef,
  rows: ProvenanceRow[],
  retrieved: Date,
  bySoftware: boolean,
  note = '',
): string[] {
  const head = `<b>Legend and provenance</b>   Benchmark ${escapeHtml(benchmark.title)}${
    benchmark.version ? ` v${escapeHtml(benchmark.version)}` : ''
  } · ${escapeHtml(benchmark.url)}`;
  const body = rows
    .filter((row) => row.plotted)
    .map((row) => {
      const swatch =
        bySoftware && row.style
          ? `<span style="color:${row.style.color}">${markerGlyph[row.style.symbol]}</span>  `
          : '';
      const branch = row.branch ? ` · branch ${escapeHtml(row.branch)}` : '';
      const variants = row.variants.length
        ? ` (${row.variants.map((item) => `${escapeHtml(item.short)} ${item.dash === 'solid' ? 'solid' : item.dash === 'dash' ? 'dashed' : item.dash}`).join(', ')})`
        : '';
      return `${swatch}<b>${escapeHtml(rowTitle(row))}</b>${variants}   published ${escapeHtml(row.published)}${branch}   ${escapeHtml(row.record)}`;
    });
  const missing = rows.filter((row) => !row.plotted).map((row) => escapeHtml(rowTitle(row)));
  return [
    head,
    ...body,
    ...(note ? [escapeHtml(note)] : []),
    ...(missing.length ? [`Not plotted (no values for these axes): ${missing.join('; ')}`] : []),
    `Retrieved ${formatRetrieved(retrieved)} from the RoHub SPARQL endpoint.`,
  ];
}

/** schema.org description of the figure, stored inside exported files. */
export function figureMetadata(
  title: string,
  benchmark: BenchmarkRef,
  rows: ProvenanceRow[],
  retrieved: Date,
) {
  const json = {
    '@context': 'https://schema.org',
    '@type': 'ImageObject',
    name: title,
    dateCreated: new Date().toISOString(),
    about: {
      '@type': 'Dataset',
      name: `${benchmark.title}${benchmark.version ? ` v${benchmark.version}` : ''}`,
      identifier: benchmark.url,
    },
    isBasedOn: rows
      .filter((row) => row.plotted)
      .map((row) => ({
        '@type': 'SoftwareApplication',
        name: row.software,
        softwareVersion: row.version,
        url: row.record,
      })),
    description: `Values retrieved ${formatRetrieved(retrieved)} from the RoHub SPARQL endpoint.`,
  };
  const text = [
    `Benchmark: ${json.about.name} (${benchmark.url})`,
    ...rows.filter((row) => row.plotted).map((row) => `${rowTitle(row)}: ${row.record}`),
    `Retrieved: ${formatRetrieved(retrieved)}`,
  ].join('\n');
  return { json, text };
}

const CRC_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    table[n] = c >>> 0;
  }
  return table;
})();

function crc32(bytes: Uint8Array): number {
  let c = 0xffffffff;
  for (const byte of bytes) c = CRC_TABLE[(c ^ byte) & 255] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

/** PNG tEXt values are Latin-1: keep those characters, drop the rest. */
const latin1 = (value: string) =>
  Uint8Array.from(value.replace(/[^\t\n\x20-\x7e\xa0-\xff]/g, ''), (ch) => ch.charCodeAt(0));

/** Insert tEXt chunks right after a PNG's header chunk. */
export function pngWithText(png: Uint8Array, entries: Record<string, string>): Blob {
  const type = latin1('tEXt');
  const chunks = Object.entries(entries).map(([key, value]) => {
    const data = new Uint8Array([...latin1(key), 0, ...latin1(value)]);
    const chunk = new Uint8Array(12 + data.length);
    const view = new DataView(chunk.buffer);
    view.setUint32(0, data.length);
    chunk.set(type, 4);
    chunk.set(data, 8);
    view.setUint32(8 + data.length, crc32(new Uint8Array([...type, ...data])));
    return chunk;
  });
  return new Blob([png.slice(0, 33), ...chunks, png.slice(33)], { type: 'image/png' });
}

export function svgWithMetadata(svg: string, json: unknown): string {
  const metadata = `<metadata>${escapeHtml(JSON.stringify(json))}</metadata>`;
  return svg.replace(/<svg\b[^>]*>/, (open) => open + metadata);
}

export function download(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
