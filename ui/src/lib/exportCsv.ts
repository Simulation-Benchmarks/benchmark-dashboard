import type { AnalysisRow, RunAnalysisData } from './analysis';
import type { ValueColumn } from './models';

export function exportAnalysisCsv(
  analysis: RunAnalysisData,
  columns: ValueColumn[],
  rows: AnalysisRow[],
): void {
  const exportedColumns = [
    ...(analysis.runCount > 1
      ? [
          { key: '__software', label: 'Software' },
          { key: '__software_version', label: 'Software Version' },
          { key: '__run_id', label: 'Run' },
        ]
      : []),
    ...columns,
  ];
  const escape = (value: unknown) => `"${String(value ?? '').replaceAll('"', '""')}"`;
  const csv = [
    exportedColumns.map((column) => escape(column.label)).join(','),
    ...rows.map((row) => exportedColumns.map((column) => escape(row[column.key])).join(',')),
  ].join('\r\n');
  const name = analysis.benchmark
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');
  const blob = new Blob(['\uFEFF', csv], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `${name || 'benchmark-values'}${analysis.runCount > 1 ? '-comparison' : ''}.csv`;
  link.click();
  URL.revokeObjectURL(url);
}

/**
 * The visible values as JSON, with each compared result's software, version and RoHub record,
 * so the data keeps its provenance outside the dashboard.
 */
export function exportAnalysisJson(
  analysis: RunAnalysisData,
  columns: ValueColumn[],
  rows: AnalysisRow[],
  retrieved: Date,
): void {
  const payload = {
    benchmark: analysis.benchmark,
    retrieved: retrieved.toISOString(),
    source: 'RoHub SPARQL endpoint',
    results: analysis.runDetails.map((run) => ({
      software: run.softwareName,
      version: run.softwareVersion,
      record: run.runId,
    })),
    columns: columns.map(({ key, label, kind }) => ({ key, label, kind })),
    rows: rows.map((row) => ({
      software: row.__software ?? null,
      software_version: row.__software_version ?? null,
      record: row.__run_iri ?? null,
      ...Object.fromEntries(columns.map((column) => [column.key, row[column.key] ?? null])),
    })),
  };
  const name = analysis.benchmark
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `${name || 'benchmark-values'}${analysis.runCount > 1 ? '-comparison' : ''}.json`;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
