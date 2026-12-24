import "@fontsource-variable/archivo/wdth.css";
import "./globals.css";

import type { Metadata } from "next";
import { connection } from "next/server";
import type { ReactNode } from "react";

import { SpecimenBanner } from "@/components/SpecimenBanner";

export const metadata: Metadata = {
  title: { default: "Dynamic CVV Security", template: "%s | Dynamic CVV Security" },
  description: "Simulador educativo de códigos de seguridad dinámicos con datos ficticios.",
  robots: { index: false },
};

export default async function RootLayout({ children }: { children: ReactNode }) {
  await connection(); // El nonce de la CSP exige generar cada página por petición.
  return (
    <html lang="es">
      <body>
        <SpecimenBanner />
        {children}
      </body>
    </html>
  );
}
