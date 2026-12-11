import { createHash } from "node:crypto";
import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";

const hashed = /\.(?:css|js|webp|png|jpg|svg|woff2|ico)$/;
export const immutable = "public, max-age=31536000, immutable";
export const brief = "public, max-age=3600";

export function assetVersions(publicRoot) {
  const versions = new Map();
  for (const entry of readdirSync(publicRoot, { recursive: true, withFileTypes: true })) {
    if (!entry.isFile() || !hashed.test(entry.name)) continue;
    const file = path.join(entry.parentPath, entry.name);
    const route = "/" + path.relative(publicRoot, file).split(path.sep).join("/");
    versions.set(route, createHash("sha256").update(readFileSync(file)).digest("hex").slice(0, 12));
  }
  return versions;
}

// Rewrites same-site asset paths inside attribute values, including each srcset candidate.
export function versionAssets(html, versions) {
  return html.replace(/(?<=["\s,])\/[\w./-]+(?=["\s,])/g, route =>
    versions.has(route) ? route + "?v=" + versions.get(route) : route);
}
