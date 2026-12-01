import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { Banknote, Building2, FileText, Gavel, MapPinned } from "lucide-react";
import DistrictClusters from "../modules/district-clusters";
import ImageClassification from "../modules/image-classification";
import LimaHousing from "../modules/lima-housing";
import TenderPortfolio from "../modules/tender-portfolio";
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
    id: "tender-portfolio",
    label: "02 · Portafolio de concursos OECE",
    badge: "READY",
    icon: Gavel,
    Component: () => <TenderPortfolio />,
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
