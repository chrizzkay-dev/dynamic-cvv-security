"use client";

import { useEffect, useLayoutEffect, useState } from "react";

/** Milisegundos restantes hasta `deadline` (reloj del navegador). */
export function useCountdown(deadline: number | null): number {
  const [now, setNow] = useState(() => Date.now());
  // Antes de pintar: si no, el primer valor se calcularía con una hora antigua.
  useLayoutEffect(() => setNow(Date.now()), [deadline]);
  useEffect(() => {
    if (deadline === null) return;
    const timer = setInterval(() => {
      setNow(Date.now());
      if (Date.now() >= deadline) clearInterval(timer);
    }, 250);
    return () => clearInterval(timer);
  }, [deadline]);
  return deadline === null ? 0 : Math.max(0, deadline - now);
}
