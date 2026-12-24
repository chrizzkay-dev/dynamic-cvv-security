"use client";

import { useState, type FormEvent } from "react";

import { ProviderList } from "@/components/ProviderList";
import { Button, ErrorNotice, Field, Loading, Notice, PageHeader } from "@/components/ui";
import { useAction } from "@/hooks/useAction";
import { useResource } from "@/hooks/useResource";
import { useSession } from "@/hooks/useSession";
import { api } from "@/services/api";
import { TTL_OPTIONS, ttlLabel } from "@/services/labels";
import type { Environment, SimulationSettings } from "@/types/api";

function SettingsForm({ initial }: { initial: SimulationSettings }) {
  const isAdmin = useSession().user.role === "admin";
  const [values, setValues] = useState(initial);
  const [saved, setSaved] = useState(false);
  const { pending, error, run } = useAction();

  function change(partial: Partial<SimulationSettings>) {
    setSaved(false);
    setValues({ ...values, ...partial });
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setSaved(await run(() => api("PUT", "/system/settings", values)));
  }

  return (
    <form onSubmit={submit} className="panel">
      <h2 className="mb-4">Simulación</h2>
      {!isAdmin && (
        <p className="mb-4 text-slate">Solo un administrador puede modificar estos valores.</p>
      )}
      <fieldset disabled={!isAdmin} className="space-y-4">
        <Field label="Vigencia predeterminada">
          {(props) => (
            <select
              {...props}
              className="control"
              value={values.default_ttl_hours}
              onChange={(e) => change({ default_ttl_hours: Number(e.target.value) })}
            >
              {TTL_OPTIONS.map((hours) => (
                <option key={hours} value={hours}>
                  {ttlLabel(hours)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field
          label="Intentos fallidos permitidos"
          hint="De 3 a 10. Al alcanzarlos, el código se bloquea."
        >
          {(props) => (
            <input
              {...props}
              type="number"
              className="control"
              min={3}
              max={10}
              required
              value={values.max_failed_attempts || ""}
              onChange={(e) => change({ max_failed_attempts: Number(e.target.value) })}
            />
          )}
        </Field>
        <label className="flex min-h-11 items-center gap-3">
          <input
            type="checkbox"
            className="size-5 accent-green"
            checked={values.registration_enabled}
            onChange={(e) => change({ registration_enabled: e.target.checked })}
          />
          Permitir la creación de cuentas nuevas
        </label>
        <ErrorNotice error={error} />
        {saved && <Notice tone="success">Cambios guardados.</Notice>}
        {isAdmin && (
          <Button type="submit" pending={pending}>
            Guardar cambios
          </Button>
        )}
      </fieldset>
    </form>
  );
}

export default function SettingsPage() {
  const settings = useResource<SimulationSettings>("/system/settings");
  const environment = useResource<Environment>("/system/environment");
  return (
    <>
      <PageHeader title="Configuración">Valores de la simulación y proveedores.</PageHeader>
      <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-2">
        {settings.data ? (
          <SettingsForm initial={settings.data} />
        ) : settings.error ? (
          <ErrorNotice error={settings.error} onRetry={settings.reload} />
        ) : (
          <Loading />
        )}
        <section className="panel">
          <h2 className="mb-1">Proveedores</h2>
          <p className="mb-5 text-slate">
            Se eligen en el archivo .env del servidor. Las credenciales nunca llegan al navegador.
          </p>
          {environment.data ? (
            <ProviderList providers={environment.data.providers} />
          ) : environment.error ? (
            <ErrorNotice error={environment.error} onRetry={environment.reload} />
          ) : (
            <Loading />
          )}
        </section>
      </div>
    </>
  );
}
