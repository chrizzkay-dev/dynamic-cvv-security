import { TriangleAlert } from "lucide-react";

export function SpecimenBanner() {
  return (
    <p
      role="note"
      className="specimen sticky top-0 z-40 flex min-h-10 items-center justify-center gap-2 border-b border-amber/40 px-3 py-1.5 text-center text-sm font-bold text-amber"
    >
      <TriangleAlert aria-hidden className="size-4 shrink-0" />
      SIMULACIÓN — NO UTILIZAR PARA COMPRAS REALES
    </p>
  );
}
