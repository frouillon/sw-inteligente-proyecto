import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { Box, Building2, MapPinned } from "lucide-react";
import DistrictClusters from "../modules/district-clusters";
import LimaHousing from "../modules/lima-housing";
import SlotPlaceholder from "../modules/slot-placeholder";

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
    id: "slot-3",
    label: "03 · Módulo Integrante 3",
    badge: "SLOT",
    icon: Box,
    Component: () => (
      <SlotPlaceholder
        title="03 · Módulo Integrante 3"
        ownerHint="el integrante 3"
      />
    ),
  },
  {
    id: "district-clusters",
    label: "04 · Clústeres de Distritos",
    badge: "READY",
    icon: MapPinned,
    Component: () => <DistrictClusters />,
  },
];
