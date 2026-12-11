import type { AnalysisRow } from './analysis';
import type { ValueColumn } from './models';
import type { SoftwareStyle } from './softwareStyle';

export type PlotScale = 'linear' | 'log';

const dashes = ['solid', 'dash', 'dot', 'dashdot', 'longdash'] as const;

function wrapLegendLabel(label: string): string {
  const escape = (part: string) =>
    part.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
  const lines: string[] = [];
  let remaining = label.trim();
  while (remaining.length > 32) {
    const space = remaining.lastIndexOf(' ', 32);
    const split = space > 0 ? space : 32;
    lines.push(escape(remaining.slice(0, split)));
    remaining = remaining.slice(split).trimStart();
  }
  if (remaining) lines.push(escape(remaining));
  return lines.join('<br>');
}

export type Dash = (typeof dashes)[number];
export interface PlotSeries {
  name: string;
  software: string | null;
  dash: Dash;
  /** Values of the grouping columns other than software, e.g. "element_degree 2". */
  variant: string;
  runIris: string[];
  points: [number, number][];
}

const naturalOrder = new Intl.Collator(undefined, { numeric: true, sensitivity: 'base' });

/**
 * Plotly traces for the comparison plot. When the series are split by software, each
 * software keeps its colour and marker shape from `styles`; any further grouping column
 * is shown by line dash within that software.
 */
export function buildPlotTraces(options: {
  rows: AnalysisRow[];
  columns: ValueColumn[];
  xKey: string;
  yKey: string;
  groupKeys: string[];
  groupLabels: Map<string, string>;
  xScale: PlotScale;
  yScale: PlotScale;
  styles?: Map<string, SoftwareStyle>;
}) {
  const { rows, columns, xKey, yKey, groupKeys, groupLabels, xScale, yScale, styles } = options;
  const xLabel = columns.find((column) => column.key === xKey)?.label;
  const yLabel = columns.find((column) => column.key === yKey)?.label;
  const bySoftware = groupKeys.includes('__software') && Boolean(styles?.size);
  const otherKeys = groupKeys.filter((key) => key !== '__software');
  const pairs = rows
    .filter((row) =>
      [row[xKey], row[yKey]].every(
        (value) => value !== null && value !== undefined && value !== '',
      ),
    )
    .map((row) => {
      const values = groupKeys.map((key) => String(row[key] ?? '') || 'No value');
      return {
        x: Number(row[xKey]),
        y: Number(row[yKey]),
        runIri: String(row.__run_iri ?? ''),
        software: String(row.__software ?? ''),
        rest: JSON.stringify(otherKeys.map((key) => String(row[key] ?? '') || 'No value')),
        variant: otherKeys
          .map((key) => `${groupLabels.get(key) || key} ${String(row[key] ?? '') || 'no value'}`)
          .join(' · '),
        seriesId: JSON.stringify(values),
        series: groupKeys.length
          ? groupKeys
              .map((key, index) =>
                key === '__software' && groupKeys.length > 1
                  ? values[index]
                  : `${groupLabels.get(key) || key}: ${values[index]}`,
              )
              .join(' · ')
          : 'All observations',
      };
    })
    .filter(
      (pair) =>
        Number.isFinite(pair.x) &&
        Number.isFinite(pair.y) &&
        (xScale !== 'log' || pair.x > 0) &&
        (yScale !== 'log' || pair.y > 0),
    );
  const groups = new Map<string, typeof pairs>();
  pairs.forEach((pair) => groups.set(pair.seriesId, [...(groups.get(pair.seriesId) || []), pair]));
  // The same further grouping value keeps the same line style in every software,
  // e.g. degree 1 solid and degree 2 dashed.
  const restValues = [...new Set(pairs.map((pair) => pair.rest))].sort(naturalOrder.compare);
  const series: PlotSeries[] = [];
  const traces = [...groups.values()].map((values) => {
    const { series: name, software, rest, variant } = values[0];
    const sorted = [...values].sort((a, b) => a.x - b.x);
    const style = bySoftware ? styles?.get(software) : undefined;
    const dash = bySoftware ? dashes[restValues.indexOf(rest) % dashes.length] : 'solid';
    series.push({
      name,
      software: bySoftware ? software : null,
      dash,
      variant,
      runIris: [...new Set(values.map((value) => value.runIri))],
      points: sorted.map((value) => [value.x, value.y]),
    });
    return {
      name: wrapLegendLabel(name),
      x: sorted.map((value) => value.x),
      y: sorted.map((value) => value.y),
      type: 'scatter' as const,
      mode: 'lines+markers' as const,
      ...(style
        ? {
            line: { color: style.color, dash, width: 2.2 },
            marker: { color: style.color, symbol: style.symbol, size: 9 },
          }
        : {}),
      hovertemplate: `${xLabel}: %{x}<br>${yLabel}: %{y}<extra>${name}</extra>`,
    };
  });
  const plottedRuns = new Set(pairs.map((pair) => pair.runIri));
  return { traces, series, count: pairs.length, xLabel, yLabel, plottedRuns };
}

/** Axis title from a column name and its unit: "l2_error_displacement", "m" → "L2 error displacement [m]". */
export function axisTitle(label: string, unit?: string | null): string {
  const words = label.replace(/_/g, ' ').trim();
  const text = words.charAt(0).toUpperCase() + words.slice(1);
  return unit && unit !== '1' && unit !== 'dimensionless' ? `${text} [${unit}]` : text;
}

const sizePattern = /(^|_)(h|dx|size|element_size|mesh_size|cell_size|resolution|spacing)($|_)/i;
const errorPattern = /err/i;

/**
 * Starting view for a comparison: element size against an error metric where the benchmark has
 * them, logarithmic axes when the values span decades, and lines split by software and by any
 * parameter (other than x) that takes a few values within one result, such as element degree.
 */
export function defaultView(columns: ValueColumn[], rows: AnalysisRow[], multipleRuns: boolean) {
  const parameters = columns.filter((column) => column.kind === 'parameter');
  const metrics = columns.filter((column) => column.kind !== 'parameter');
  const numeric = (key: string) =>
    rows.map((row) => row[key]).filter((value): value is number => typeof value === 'number');
  const x =
    parameters.find((column) => sizePattern.test(column.key) && numeric(column.key).length) ||
    parameters.find((column) => numeric(column.key).length) ||
    parameters[0] ||
    metrics[0];
  const y =
    metrics.find((column) => errorPattern.test(column.key) && numeric(column.key).length) ||
    metrics.find((column) => numeric(column.key).length) ||
    metrics[0];
  const spansDecades = (key?: string) => {
    const values = key ? numeric(key) : [];
    if (!values.length || values.some((value) => value <= 0)) return false;
    return Math.max(...values) / Math.min(...values) >= 20;
  };
  const byRun = new Map<string, AnalysisRow[]>();
  rows.forEach((row) => {
    const id = String(row.__run_iri ?? '');
    byRun.set(id, [...(byRun.get(id) || []), row]);
  });
  const lineSplit = parameters
    .filter((column) => column.key !== x?.key)
    .find((column) =>
      [...byRun.values()].some((runRows) => {
        const distinct = new Set(runRows.map((row) => String(row[column.key] ?? '')));
        return distinct.size >= 2 && distinct.size <= 4;
      }),
    );
  return {
    xKey: x?.key || '',
    yKey: y?.key || '',
    // Element sizes are a convergence study: start on a log axis whenever they are positive.
    xScale: (spansDecades(x?.key) ||
    (x && sizePattern.test(x.key) && numeric(x.key).every((value) => value > 0))
      ? 'log'
      : 'linear') as PlotScale,
    yScale: (spansDecades(y?.key) ? 'log' : 'linear') as PlotScale,
    groupKeys: [...(multipleRuns ? ['__software'] : []), ...(lineSplit ? [lineSplit.key] : [])],
  };
}

const superscript: Record<string, string> = { 1: '', 2: '²', 3: '³', 4: '⁴', 5: '⁵', 6: '⁶' };

/**
 * Grey reference lines for the convergence orders seen in the data, on log–log axes: one line
 * per whole order, all meeting above the coarsest point, labelled at their fine end.
 */
export function referenceSlopes(series: PlotSeries[], xIsSize: boolean, color: string) {
  const slopes = series
    .filter((item) => item.points.length >= 3)
    .map((item) => {
      const pts = item.points.map(([x, y]) => [Math.log10(x), Math.log10(y)]);
      const mx = pts.reduce((sum, [x]) => sum + x, 0) / pts.length;
      const my = pts.reduce((sum, [, y]) => sum + y, 0) / pts.length;
      const sxx = pts.reduce((sum, [x]) => sum + (x - mx) ** 2, 0);
      const sxy = pts.reduce((sum, [x, y]) => sum + (x - mx) * (y - my), 0);
      return sxx > 0 ? sxy / sxx : NaN;
    });
  const orders = [
    ...new Set(
      slopes
        .filter((slope) => Number.isFinite(slope) && slope > 0.6)
        .map((slope) => Math.round(slope))
        .filter((order) => order >= 1 && order <= 6),
    ),
  ].sort((a, b) => a - b);
  const all = series.flatMap((item) => item.points);
  if (!orders.length || !all.length) return { traces: [], annotations: [] };
  const xMin = Math.min(...all.map(([x]) => x));
  const xMax = Math.max(...all.map(([x]) => x));
  const atMax = all.filter(([x]) => x === xMax).map(([, y]) => y);
  const top = Math.max(...(atMax.length ? atMax : all.map(([, y]) => y))) * 1.25;
  const label = (order: number) =>
    xIsSize ? `O(h${superscript[order] ?? `^${order}`})` : `order ${order}`;
  return {
    traces: orders.map((order) => ({
      x: [xMin, xMax],
      y: [top * (xMin / xMax) ** order, top],
      type: 'scatter' as const,
      mode: 'lines' as const,
      line: { color, dash: 'dash' as const, width: 1 },
      hoverinfo: 'skip' as const,
      showlegend: false,
      name: label(order),
    })),
    annotations: orders.map((order) => ({
      x: Math.log10(xMin),
      y: Math.log10(top * (xMin / xMax) ** order),
      xref: 'x' as const,
      yref: 'y' as const,
      text: label(order),
      showarrow: false,
      xanchor: 'right' as const,
      xshift: -6,
      font: { size: 12, color },
    })),
    orders,
  };
}

export const isSizeKey = (key: string) => sizePattern.test(key);

/** Tick values at the distinct x values when there are few of them, as for mesh sizes. */
export function dataTicks(series: PlotSeries[]) {
  const values = [...new Set(series.flatMap((item) => item.points.map(([x]) => x)))].sort(
    (a, b) => a - b,
  );
  if (values.length < 2 || values.length > 9) return null;
  return { tickvals: values, ticktext: values.map((value) => String(+value.toPrecision(4))) };
}
