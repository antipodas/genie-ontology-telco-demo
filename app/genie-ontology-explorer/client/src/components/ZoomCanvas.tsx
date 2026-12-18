import { useEffect, useRef, useState, type ReactNode } from 'react';
import { select } from 'd3-selection';
import 'd3-transition';
import { zoom, zoomIdentity, type ZoomBehavior, type ZoomTransform } from 'd3-zoom';
import { Maximize2, Minus, Plus } from 'lucide-react';
import { Tooltip, TooltipContent, TooltipTrigger } from '@databricks/appkit-ui/react';

interface Props {
  width: number;
  height: number;
  /** cambia este valor para volver a encuadrar (p. ej. al cambiar de vista) */
  resetKey: string;
  onBackgroundClick?: () => void;
  children: ReactNode;
  defs?: ReactNode;
}

export function ZoomCanvas({ width, height, resetKey, onBackgroundClick, children, defs }: Props) {
  const svgRef = useRef<SVGSVGElement>(null);
  const zoomRef = useRef<ZoomBehavior<SVGSVGElement, unknown> | null>(null);
  const [t, setT] = useState<ZoomTransform>(zoomIdentity);

  useEffect(() => {
    const svg = svgRef.current;
    if (!svg) return;
    const z = zoom<SVGSVGElement, unknown>()
      .scaleExtent([0.4, 3])
      .on('zoom', (ev: { transform: ZoomTransform }) => setT(ev.transform));
    zoomRef.current = z;
    select(svg).call(z).on('dblclick.zoom', null);
    return () => {
      select(svg).on('.zoom', null);
    };
  }, []);

  useEffect(() => {
    const svg = svgRef.current;
    const z = zoomRef.current;
    if (svg && z) select(svg).transition().duration(600).call((tr) => z.transform(tr, zoomIdentity));
  }, [resetKey]);

  // los manejadores leen refs solo en el evento (no durante el render)
  function handleZoom(action: 'in' | 'out' | 'fit') {
    const svg = svgRef.current;
    const z = zoomRef.current;
    if (!svg || !z) return;
    const tr = select(svg).transition().duration(action === 'fit' ? 500 : 300);
    if (action === 'fit') tr.call((t) => z.transform(t, zoomIdentity));
    else tr.call((t) => z.scaleBy(t, action === 'in' ? 1.25 : 0.8));
  }

  return (
    <div className="relative h-full w-full">
      <svg
        ref={svgRef}
        viewBox={`0 0 ${width} ${height}`}
        preserveAspectRatio="xMidYMid meet"
        className="h-full w-full cursor-grab active:cursor-grabbing select-none"
        onClick={(e) => {
          if (e.target === e.currentTarget) onBackgroundClick?.();
        }}
        role="img"
        aria-label="Grafo de la ontología de Viewo Telecom"
      >
        <defs>{defs}</defs>
        <g transform={t.toString()}>{children}</g>
      </svg>
      <div className="absolute bottom-5 right-5 flex flex-col overflow-hidden rounded-xl border border-[color:var(--vt-line)] bg-white/95 shadow-[0_8px_24px_rgba(11,39,57,0.10)] backdrop-blur">
        <ZoomButton label="Acercar" onClick={() => handleZoom('in')}><Plus className="h-4 w-4" /></ZoomButton>
        <ZoomButton label="Alejar" onClick={() => handleZoom('out')}><Minus className="h-4 w-4" /></ZoomButton>
        <ZoomButton label="Encuadrar" onClick={() => handleZoom('fit')}><Maximize2 className="h-4 w-4" /></ZoomButton>
      </div>
    </div>
  );
}

function ZoomButton({ label, onClick, children }: { label: string; onClick: () => void; children: ReactNode }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <button
          type="button"
          onClick={onClick}
          aria-label={label}
          className="grid h-10 w-10 place-items-center text-[color:var(--vt-slate)] transition-colors hover:bg-[color:var(--vt-blue-50)] hover:text-[color:var(--vt-blue)] [&:not(:last-child)]:border-b [&:not(:last-child)]:border-[color:var(--vt-line)]"
        >
          {children}
        </button>
      </TooltipTrigger>
      <TooltipContent side="left">{label}</TooltipContent>
    </Tooltip>
  );
}
