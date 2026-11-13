import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const globalsCss = readFileSync(
  fileURLToPath(new URL("./globals.css", import.meta.url)),
  "utf8",
);
const layout = readFileSync(
  fileURLToPath(new URL("./layout.tsx", import.meta.url)),
  "utf8",
);

describe("design tokens", () => {
  it("loads Newsreader for headings and DM Sans for the interface", () => {
    expect(layout).toContain("Newsreader");
    expect(layout).toContain("DM_Sans");
    expect(layout).toContain("--font-newsreader");
    expect(layout).toContain("--font-dm-sans");
    expect(globalsCss).toMatch(
      /--font-heading:\s*var\(--font-newsreader\)/,
    );
    expect(globalsCss).toMatch(/--font-sans:\s*var\(--font-dm-sans\)/);
  });

  it("does not reference the retired font families", () => {
    for (const source of [layout, globalsCss]) {
      expect(source).not.toMatch(
        /Instrument_Serif|instrument-serif|--font-inter/,
      );
      expect(source).not.toMatch(/\bInter\b/);
    }
  });

  it("defines every glass tier and the solid-panel exception", () => {
    for (const utility of [
      "@utility glass-subtle",
      "@utility glass",
      "@utility glass-strong",
      "@utility glass-bar",
      "@utility glass-interactive",
      "@utility solid-panel",
    ]) {
      expect(globalsCss).toContain(utility);
    }
  });

  it("keeps opaque fallbacks for blur and transparency preferences", () => {
    expect(globalsCss).toContain("@supports not");
    expect(globalsCss).toContain("prefers-reduced-transparency: reduce");
    expect(globalsCss).toContain("prefers-contrast: more");
  });

  it("applies Newsreader to semantic headings and DM Sans to numerals", () => {
    expect(globalsCss).toMatch(/h6,\s*\n\s*th,\s*\n\s*legend\s*{/);
    expect(globalsCss).toMatch(
      /@utility text-numeral\s*{[^}]*font-family:\s*var\(--font-body\)/,
    );
  });
});
