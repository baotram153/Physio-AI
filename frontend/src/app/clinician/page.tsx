import { PortalShell } from "@/components/portal-shell"
import { copy } from "@/lib/copy"

export default function ClinicianDashboardPage() {
  return (
    <PortalShell
      title={copy.portals.clinician.title}
      subtitle={copy.portals.clinician.subtitle}
    />
  )
}
