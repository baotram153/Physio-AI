import { PortalShell } from "@/components/portal-shell"
import { copy } from "@/lib/copy"

export default function PatientAppPage() {
  return <PortalShell title={copy.portals.patient.title} subtitle={copy.portals.patient.subtitle} />
}
