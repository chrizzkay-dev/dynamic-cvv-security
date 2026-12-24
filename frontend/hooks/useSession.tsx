"use client";

import { useRouter } from "next/navigation";
import { createContext, useContext, useEffect, type ReactNode } from "react";

import { ErrorNotice, Loading } from "@/components/ui";
import { useResource } from "@/hooks/useResource";
import { SESSION_LOST } from "@/services/api";
import type { User } from "@/types/api";

const SessionContext = createContext<{ user: User; reload: () => Promise<void> } | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const { data: user, error, reload } = useResource<User>("/auth/me");

  useEffect(() => {
    const leave = () => router.replace("/login");
    window.addEventListener(SESSION_LOST, leave);
    return () => window.removeEventListener(SESSION_LOST, leave);
  }, [router]);

  if (user) return <SessionContext value={{ user, reload }}>{children}</SessionContext>;
  return (
    <main className="mx-auto max-w-lg p-8">
      {error && error.status !== 401 ? (
        <ErrorNotice error={error} onRetry={reload} />
      ) : (
        <Loading label="Comprobando la sesión" />
      )}
    </main>
  );
}

export function useSession() {
  const session = useContext(SessionContext);
  if (!session) throw new Error("useSession requiere SessionProvider");
  return session;
}
