import {
  BookOpen,
  Eye,
  FileCode2,
  Gauge,
  Landmark,
  LayoutDashboard,
  Network,
  NotebookPen,
  RadioTower,
  Sparkles,
  Table2,
  Users,
  type LucideIcon,
} from 'lucide-react';
import type { NodeType } from '../lib/graph';

export const TYPE_ICON: Record<NodeType, LucideIcon> = {
  table: Table2,
  view: Eye,
  metric_view: Gauge,
  dashboard: LayoutDashboard,
  notebook: NotebookPen,
  query: FileCode2,
  genie_agent: Sparkles,
  page: BookOpen,
};

interface IconProps {
  domainId: string;
  width?: number;
  height?: number;
  color?: string;
  strokeWidth?: number;
  className?: string;
}

/** Icono del dominio (componente estático: evita crear componentes durante el render) */
export function DomainIcon({ domainId, ...props }: IconProps) {
  const leaf = domainId.split('/').pop();
  if (leaf === 'Finanzas') return <Landmark {...props} />;
  if (leaf === 'Clientes') return <Users {...props} />;
  if (leaf === 'Red') return <RadioTower {...props} />;
  return <Network {...props} />;
}
