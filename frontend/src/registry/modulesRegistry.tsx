import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { Banknote, Box, Building2, FileText, MapPinned } from "lucide-react";
import DistrictClusters from "../modules/district-clusters";
import ImageClassification from "../modules/image-classification";
import LimaHousing from "../modules/lima-housing";
import SlotPlaceholder from "../modules/slot-placeholder";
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
    id: "slot-2",
    label: "02 · Módulo Integrante 2",
    badge: "SLOT",
    icon: Box,
    Component: () => (
      <SlotPlaceholder
        title="02 · Módulo Integrante 2"
        ownerHint="el integrante 2"
      />
    ),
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
