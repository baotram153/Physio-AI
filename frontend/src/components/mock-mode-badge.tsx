"use client"

import { Badge } from "@/components/ui/badge"
import { copy } from "@/lib/copy"

/**
 * The visible mock-mode badge (plan §4): AI results are simulated demo
 * data. Driven by the server-provided flag on jobs / extraction metadata —
 * never a second client-side config.
 */
export function MockModeBadge() {
  return (
    <Badge variant="outline" className="text-warning">
      {copy.common.status.mockMode}
    </Badge>
  )
}
