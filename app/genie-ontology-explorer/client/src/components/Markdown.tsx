import type { ReactNode } from 'react';

/** Renderizador mínimo de markdown para el cuerpo de las Pages (títulos, listas, tablas, negrita, código). */
function inline(text: string, keyBase: string): ReactNode[] {
  const out: ReactNode[] = [];
  const re = /(``.+?``|`[^`]+`|\*\*[^*]+\*\*)/g;
  let last = 0;
  let m: RegExpExecArray | null;
  let i = 0;
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) out.push(text.slice(last, m.index));
    const tok = m[0];
    if (tok.startsWith('``')) {
      out.push(<code key={`${keyBase}-${i++}`} className="vt-code">{tok.slice(2, -2)}</code>);
    } else if (tok.startsWith('`')) {
      out.push(<code key={`${keyBase}-${i++}`} className="vt-code">{tok.slice(1, -1)}</code>);
    } else {
      out.push(<strong key={`${keyBase}-${i++}`} className="font-semibold text-[color:var(--vt-ink)]">{tok.slice(2, -2)}</strong>);
    }
    last = m.index + tok.length;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

export function Markdown({ source }: { source: string }) {
  const lines = source.replace(/<p>&nbsp;<\/p>/g, '').split('\n');
  const blocks: ReactNode[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i].trimEnd();
    if (!line.trim()) {
      i++;
      continue;
    }
    if (line.startsWith('### ') || line.startsWith('## ')) {
      blocks.push(
        <h4 key={i} className="mt-4 mb-1.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-[color:var(--vt-slate)]">
          {line.replace(/^#+\s/, '')}
        </h4>,
      );
      i++;
      continue;
    }
    if (line.startsWith('|')) {
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().startsWith('|')) {
        const cells = lines[i].trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim());
        if (!cells.every((c) => /^-+$/.test(c))) rows.push(cells);
        i++;
      }
      const [head, ...body] = rows;
      blocks.push(
        <div key={`t${i}`} className="my-2 overflow-hidden rounded-lg border border-[color:var(--vt-line)]">
          <table className="w-full text-[12px]">
            <thead className="bg-[color:var(--vt-blue-50)] text-[color:var(--vt-ink)]">
              <tr>{head.map((c, j) => <th key={j} className="px-2.5 py-1.5 text-left font-semibold">{inline(c, `h${j}`)}</th>)}</tr>
            </thead>
            <tbody>
              {body.map((r, ri) => (
                <tr key={ri} className="border-t border-[color:var(--vt-line)]">
                  {r.map((c, j) => <td key={j} className="px-2.5 py-1.5 text-[color:var(--vt-slate)]">{inline(c, `c${ri}${j}`)}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>,
      );
      continue;
    }
    if (/^\s*[-*]\s/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^\s*[-*]\s/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*[-*]\s/, ''));
        i++;
      }
      blocks.push(
        <ul key={`u${i}`} className="my-1.5 space-y-1 pl-4 text-[13px] leading-relaxed text-[color:var(--vt-slate)] list-disc marker:text-[color:var(--vt-blue)]">
          {items.map((it, j) => <li key={j}>{inline(it, `l${j}`)}</li>)}
        </ul>,
      );
      continue;
    }
    blocks.push(
      <p key={i} className="my-1.5 text-[13px] leading-relaxed text-[color:var(--vt-slate)]">
        {inline(line, `p${i}`)}
      </p>,
    );
    i++;
  }
  return <div>{blocks}</div>;
}
