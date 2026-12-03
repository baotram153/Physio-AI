import Link from "next/link";
import { ArrowRightIcon } from "lucide-react";

import { Button } from "@/components/ui/button";
import { copy } from "@/lib/copy";

/**
 * Placeholder home page — the Mercury-style marketing landing page is
 * built in §9 task 12. Until then this page proves the copy dictionary
 * wiring and gives the portal an entry point.
 */
export default function Home() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-6 p-8">
      <h1 className="text-display-2 text-center">
        {copy.appName}
      </h1>
      <p className="max-w-xl text-center text-lg text-text-secondary">
        {copy.tagline}
      </p>
      <Button
        render={<Link href="/login" />}
        nativeButton={false}
        size="lg"
        className="glass-strong"
      >
        {copy.auth.login.submit}
        <ArrowRightIcon data-icon="inline-end" />
      </Button>
    </main>
  );
}
