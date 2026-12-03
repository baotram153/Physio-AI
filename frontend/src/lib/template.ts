/**
 * Fills `{name}` placeholders in a copy string (src/lib/copy.ts keeps whole
 * sentences, so word order stays translatable when i18n is layered on).
 * Unknown placeholders are left as-is so a missing value is visible, not
 * silently blank.
 */
export function fill(
  template: string,
  values: Record<string, string | number>,
): string {
  return template.replace(/\{(\w+)\}/g, (match, key: string) =>
    key in values ? String(values[key]) : match,
  )
}
