import { describe, expect, it } from "vitest";
import { copy } from "./copy";

/** Recursively asserts every string in the dictionary is non-empty. */
function assertNonEmpty(node: unknown, path: string[]): void {
  if (typeof node === "string") {
    expect(
      node.trim().length,
      `copy at ${path.join(".")} is empty`,
    ).toBeGreaterThan(0);
    return;
  }
  if (Array.isArray(node)) {
    node.forEach((value, i) => assertNonEmpty(value, [...path, String(i)]));
    return;
  }
  if (node === null || typeof node !== "object") {
    throw new Error(
      `copy at ${path.join(".")} must be a string or a container, got ${node === null ? "null" : typeof node}`,
    );
  }
  for (const [key, value] of Object.entries(node)) {
    assertNonEmpty(value, [...path, key]);
  }
}

describe("copy dictionary", () => {
  it("defines an app name and tagline", () => {
    expect(copy.appName).toBe("Physio-AI");
    expect(copy.tagline).toBeTruthy();
  });

  it("contains no empty strings anywhere in the tree", () => {
    assertNonEmpty(copy, ["copy"]);
  });
});
