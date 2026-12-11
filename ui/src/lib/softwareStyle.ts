import type { Run } from './models';

export type MarkerSymbol = 'circle' | 'square' | 'triangle-up' | 'diamond';
export interface SoftwareStyle {
  color: string;
  symbol: MarkerSymbol;
}

const palette = ['#1f6fb3', '#6d4bc4', '#b07d00', '#8a4f2a', '#00763c', '#e6005f', '#4f6475'];
const symbols: MarkerSymbol[] = ['circle', 'square', 'triangle-up', 'diamond'];

export const softwareName = (run: Pick<Run, 'software_name'>): string =>
  run.software_name?.trim() || 'Unknown software';

/**
 * One colour and one marker shape per software, assigned in alphabetical order of the
 * software that has published runs for a benchmark, so the runs list, the plot and the
 * legend agree for every version of the same software.
 */
export function softwareStyles(runs: Pick<Run, 'software_name'>[]): Map<string, SoftwareStyle> {
  const names = [...new Set(runs.map(softwareName))].sort((a, b) =>
    a.localeCompare(b, undefined, { sensitivity: 'base' }),
  );
  return new Map(
    names.map((name, index) => [
      name,
      { color: palette[index % palette.length], symbol: symbols[index % symbols.length] },
    ]),
  );
}

/** SVG markup for a marker, used for legend swatches outside Plotly. */
export function markerSvg(symbol: MarkerSymbol, x: number, y: number, r: number, fill: string) {
  if (symbol === 'square')
    return `<rect x="${x - r * 0.9}" y="${y - r * 0.9}" width="${r * 1.8}" height="${r * 1.8}" fill="${fill}"/>`;
  if (symbol === 'triangle-up') {
    const h = r * 1.25;
    return `<path d="M${x},${y - h} L${x + h * 1.1},${y + h * 0.85} L${x - h * 1.1},${y + h * 0.85}Z" fill="${fill}"/>`;
  }
  if (symbol === 'diamond') {
    const h = r * 1.3;
    return `<path d="M${x},${y - h} L${x + h},${y} L${x},${y + h} L${x - h},${y}Z" fill="${fill}"/>`;
  }
  return `<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}"/>`;
}

export const markerGlyph: Record<MarkerSymbol, string> = {
  circle: '●',
  square: '■',
  'triangle-up': '▲',
  diamond: '◆',
};
