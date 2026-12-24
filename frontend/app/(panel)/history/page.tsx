import { EventBrowser } from "@/components/EventBrowser";
import { PageHeader } from "@/components/ui";

export default function HistoryPage() {
  return (
    <>
      <PageHeader title="Historial">
        Todo lo ocurrido en su cuenta. Los códigos nunca se guardan aquí.
      </PageHeader>
      <EventBrowser path="/history" />
    </>
  );
}
