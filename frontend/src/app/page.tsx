import { copy } from "@/lib/copy";

/**
 * Placeholder home page — the Mercury-style marketing landing page is
 * built in §9 task 12. This page only proves the copy dictionary wiring.
 */
export default function Home() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-6 p-8">
      <h1 className="text-center text-4xl font-semibold tracking-tight">
        {copy.appName}
      </h1>
      <p className="max-w-xl text-center text-lg text-neutral-600">
        {copy.tagline}
      </p>
    </main>
  );
}
