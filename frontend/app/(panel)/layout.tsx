import type { ReactNode } from "react";

import { Shell } from "@/components/Shell";
import { SessionProvider } from "@/hooks/useSession";

export default function PanelLayout({ children }: { children: ReactNode }) {
  return (
    <SessionProvider>
      <Shell>{children}</Shell>
    </SessionProvider>
  );
}
