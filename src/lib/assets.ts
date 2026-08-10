/** Resolve static asset paths for offline / relative base builds. */
export function assetUrl(path: string): string {
  const cleaned = path.replace(/^\/+/, "");
  const base = import.meta.env.BASE_URL || "./";
  return base.endsWith("/") ? `${base}${cleaned}` : `${base}/${cleaned}`;
}
