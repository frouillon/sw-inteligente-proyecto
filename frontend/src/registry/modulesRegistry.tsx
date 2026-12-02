import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { Banknote, Building2, FileText, LineChart, MapPinned } from "lucide-react";
import DistrictClusters from "../modules/district-clusters";
import ImageClassification from "../modules/image-classification";
import LimaHousing from "../modules/lima-housing";
import TourismForecast from "../modules/tourism-forecast";
import TextSummarization from "../modules/text-summarization";

export type ModuleBadge = "READY" | "SLOT";

export type LabModule = {
  id: string;
  label: string;
  badge: ModuleBadge;
  icon: LucideIcon;
  Component: () => ReactNode;
};

/**
 * Registro de módulos del laboratorio.
 * Un integrante añade su carpeta en src/modules/<nombre>/ y una entrada en este arreglo.
 */
export const modules: LabModule[] = [
  {
    id: "lima-housing",
    label: "01 · Tasación Lima",
    badge: "READY",
    icon: Building2,
    Component: () => <LimaHousing />,
  },
  {
    id: "tourism-forecast",
    label: "02 · Demanda turística (series)",
    badge: "READY",
    icon: LineChart,
    Component: () => <TourismForecast />,
  },
  {
    id: "image-classification",
    label: "03 · Clasificación de billetes",
    badge: "READY",
    icon: Banknote,
    Component: () => <ImageClassification />,
  },
  {
    id: "district-clusters",
    label: "04 · Clústeres de Distritos",
    badge: "READY",
    icon: MapPinned,
    Component: () => <DistrictClusters />,
  },
  {
    id: "text-summarization",
    label: "05 · Resumen abstractivo",
    badge: "READY",
    icon: FileText,
    Component: () => <TextSummarization />,
  },
];
