// LaTeX in the metadata (reference equations, metric formulas, $…$ in text)
// rendered with KaTeX, in the LaTeX font.
import katex from 'katex';
import 'katex/dist/katex.min.css';

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function render(tex: string, displayMode: boolean): string {
  return katex.renderToString(tex, {
    displayMode,
    throwOnError: false, // a typo shows the source in red instead of breaking the page
    strict: 'ignore',
    trust: false,
    output: 'htmlAndMathml', // MathML for screen readers
  });
}

/**
 * A formula or a block of equations (LaTeX without $). Several equations, one
 * per line or separated by \\, are set one under the other.
 */
export function texBlock(tex: string): string {
  const source = tex.trim().replace(/^\$\$?|\$\$?$/g, '');
  const lines = source
    .split(/\n+|\\\\(?![a-zA-Z])/)
    .map((line) => line.trim())
    .filter(Boolean);
  const body =
    lines.length > 1 && !/\\begin\{/.test(source)
      ? `\\begin{gathered}${lines.join('\\\\')}\\end{gathered}`
      : source;
  return render(body, true);
}

/** A formula inside a line of text (LaTeX without $). */
export function texInline(tex: string): string {
  return render(tex.trim().replace(/^\$\$?|\$\$?$/g, ''), false);
}

/** A formula in a table cell: full-size fractions, no centred block. */
export function texCell(tex: string): string {
  return render(`\\displaystyle ${tex.trim().replace(/^\$\$?|\$\$?$/g, '')}`, false);
}

/** Text with $…$ (inline) and $$…$$ (display) formulas; the rest stays plain text. */
export function texText(text: string): string {
  const parts = text.split(/(\$\$[\s\S]+?\$\$|\$[^$\n]+?\$)/g);
  return parts
    .map((part) =>
      part.startsWith('$$') && part.endsWith('$$') && part.length > 4
        ? render(part.slice(2, -2), true)
        : part.startsWith('$') && part.endsWith('$') && part.length > 2
          ? render(part.slice(1, -1), false)
          : escapeHtml(part),
    )
    .join('');
}
