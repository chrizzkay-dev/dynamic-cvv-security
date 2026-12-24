"use client";

import {
  CreditCard,
  History,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Menu,
  Settings,
  ShieldCheck,
  ShieldQuestion,
  Users,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";

import { useSession } from "@/hooks/useSession";
import { api } from "@/services/api";

const SECTIONS = [
  { href: "/dashboard", label: "Dashboard", Icon: LayoutDashboard },
  { href: "/cards", label: "Mis tarjetas", Icon: CreditCard },
  { href: "/generator", label: "Generador CVV", Icon: KeyRound },
  { href: "/validation", label: "Validación", Icon: ShieldQuestion },
  { href: "/history", label: "Historial", Icon: History },
  { href: "/security", label: "Seguridad", Icon: ShieldCheck },
  { href: "/administration", label: "Administración", Icon: Users, admin: true },
  { href: "/settings", label: "Configuración", Icon: Settings },
];

export function Shell({ children }: { children: ReactNode }) {
  const { user } = useSession();
  const pathname = usePathname();
  const router = useRouter();
  const [open, setOpen] = useState(false);

  async function logout() {
    try {
      await api("POST", "/auth/logout");
    } finally {
      router.replace("/login");
    }
  }

  return (
    <div className="lg:grid lg:min-h-[calc(100dvh-2.5rem)] lg:grid-cols-[16rem_1fr]">
      <a
        href="#contenido"
        className="sr-only z-50 bg-white p-3 font-semibold focus:not-sr-only focus:absolute"
      >
        Saltar al contenido
      </a>
      <div className="bg-navy text-white">
        <div className="lg:sticky lg:top-10 lg:flex lg:h-[calc(100dvh-2.5rem)] lg:flex-col lg:overflow-y-auto">
          <div className="flex items-center justify-between px-5 py-4 lg:py-6">
            <p className="text-lg leading-tight font-semibold [font-stretch:115%]">
              Dynamic CVV Security
            </p>
            <button
              type="button"
              className="rounded-md p-2.5 lg:hidden"
              aria-expanded={open}
              aria-controls="navegacion"
              aria-label={open ? "Cerrar menú" : "Abrir menú"}
              onClick={() => setOpen(!open)}
            >
              {open ? <X aria-hidden /> : <Menu aria-hidden />}
            </button>
          </div>
          <div
            id="navegacion"
            className={`${open ? "flex" : "hidden"} flex-col px-3 pb-4 lg:flex lg:flex-1`}
          >
            <nav aria-label="Principal">
              <ul className="space-y-1">
                {SECTIONS.filter((s) => !s.admin || user.role === "admin").map(
                  ({ href, label, Icon }) => {
                    const active = pathname.startsWith(href);
                    return (
                      <li key={href}>
                        <Link
                          href={href}
                          aria-current={active ? "page" : undefined}
                          onClick={() => setOpen(false)}
                          className={`flex min-h-11 items-center gap-3 rounded-md px-3 outline-green-bright transition-colors ${
                            active
                              ? "bg-white font-semibold text-navy"
                              : "text-white/85 hover:bg-navy-soft hover:text-white"
                          }`}
                        >
                          <Icon aria-hidden className="size-5" />
                          {label}
                        </Link>
                      </li>
                    );
                  },
                )}
              </ul>
            </nav>
            <div className="mt-4 border-t border-white/20 px-3 pt-4 lg:mt-auto">
              <p className="truncate font-medium">{user.username}</p>
              <p className="text-sm text-white/75">
                {user.role === "admin" ? "Administrador" : "Usuario"}
              </p>
              <button
                type="button"
                onClick={logout}
                className="mt-2 flex min-h-11 items-center gap-2 text-white/85 outline-green-bright hover:text-white"
              >
                <LogOut aria-hidden className="size-4" />
                Cerrar sesión
              </button>
            </div>
          </div>
        </div>
      </div>
      <main id="contenido" className="mx-auto w-full max-w-6xl min-w-0 px-4 py-7 sm:px-8 lg:py-10">
        {children}
      </main>
    </div>
  );
}
