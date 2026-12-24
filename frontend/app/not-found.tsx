import Link from "next/link";

export default function NotFound() {
  return (
    <main className="mx-auto max-w-lg space-y-3 p-8">
      <h1>Página no encontrada</h1>
      <p>La dirección no corresponde a ninguna sección.</p>
      <Link className="font-semibold text-green underline" href="/dashboard">
        Ir al panel
      </Link>
    </main>
  );
}
