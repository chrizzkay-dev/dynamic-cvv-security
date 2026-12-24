"use client";

import { useState } from "react";

import type { ApiError } from "@/services/api";

/** Ejecuta una acción evitando dobles envíos y guardando su error. */
export function useAction() {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<ApiError>();

  async function run(action: () => Promise<void>): Promise<boolean> {
    if (pending) return false;
    setPending(true);
    setError(undefined);
    try {
      await action();
      return true;
    } catch (cause) {
      setError(cause as ApiError);
      return false;
    } finally {
      setPending(false);
    }
  }

  return { pending, error, run };
}
