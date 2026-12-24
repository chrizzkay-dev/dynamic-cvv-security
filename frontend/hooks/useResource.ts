"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { api, ApiError } from "@/services/api";

/** Lee un recurso y expone carga, error y recarga. Ignora respuestas atrasadas. */
export function useResource<T>(path: string) {
  const [state, setState] = useState<{ path?: string; data?: T; error?: ApiError }>({});
  const latest = useRef(0);

  const reload = useCallback(async () => {
    const id = ++latest.current;
    try {
      const data = await api<T>("GET", path);
      if (id === latest.current) setState({ path, data });
    } catch (error) {
      if (id === latest.current) setState({ path, error: error as ApiError });
    }
  }, [path]);

  useEffect(() => {
    void reload();
    return () => {
      latest.current++;
    };
  }, [reload]);

  const current = state.path === path;
  return {
    data: state.data,
    error: current ? state.error : undefined,
    loading: !current,
    reload,
  };
}
