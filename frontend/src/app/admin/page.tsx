import { PortalShell } from "@/components/portal-shell"
import { copy } from "@/lib/copy"

export default function AdminPage() {
  return <PortalShell title={copy.portals.admin.title} subtitle={copy.portals.admin.subtitle} />
}
