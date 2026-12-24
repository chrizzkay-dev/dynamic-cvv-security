import type { ReactNode } from "react";

export function AuthFrame({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className="grid min-h-[calc(100dvh-2.5rem)] lg:grid-cols-[1fr_1fr]">
      <div className="hidden flex-col justify-end bg-navy p-12 text-white lg:flex">
        <div aria-hidden className="-mx-12 mb-auto mt-4 h-20 bg-navy-deep" />
        <div className="signature mb-10 flex h-24 max-w-md justify-end overflow-hidden rounded-md">
          <span className="flex w-36 items-center justify-center border-b-6 border-green bg-white text-5xl font-bold tracking-[0.15em] text-navy [font-stretch:120%]">
            •••
          </span>
        </div>
        <p className="max-w-md text-3xl leading-snug font-semibold [font-stretch:112%]">
          Un código que caduca deja de servirle a quien lo copia.
        </p>
        <p className="mt-4 max-w-md text-white/80">
          Pruebe cómo funciona un CVV dinámico con tarjetas inventadas. Aquí no se introduce ni se
          guarda ningún dato bancario real.
        </p>
      </div>
      <div className="flex items-center justify-center p-6">
        <div className="w-full max-w-sm space-y-6">
          <p className="font-semibold lg:hidden">Dynamic CVV Security</p>
          <h1>{title}</h1>
          {children}
        </div>
      </div>
    </main>
  );
}
