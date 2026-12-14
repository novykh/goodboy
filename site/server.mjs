import { assetVersions, brief, immutable, versionAssets } from "./assets.mjs";
import {
  absoluteUrl, decodeEntities, escapeHtml, headTags, openExternalLinks,
  productionOrigin, publisher, readHead, repository, siteName, website,
} from "./seo.mjs";
import { requestMetrics, startMetrics } from "./metrics.mjs";
import http from "node:http";
import path from "node:path";
import { readdirSync, readFileSync } from "node:fs";
import { readFile } from "node:fs/promises";
import { fileURLToPath, pathToFileURL } from "node:url";

const root = path.dirname(fileURLToPath(import.meta.url));
const publicRoot = path.join(root, "public");
const versions = assetVersions(publicRoot);
const hero = readFileSync(path.join(publicRoot, "assets", "hero.svg"), "utf8").replace(/^<\?xml[^>]*\?>\s*/, "");

// Every HTML file under public/ is an editorial page, reachable with or without its file ending.
const pageFiles = new Map();
const pageNames = new Map();
const sitemapPaths = [];
for (const entry of readdirSync(publicRoot, { recursive: true, withFileTypes: true })) {
  if (!entry.isFile() || !/^[a-z0-9-]+\.html$/.test(entry.name)) continue;
  const file = "/" + path.relative(publicRoot, path.join(entry.parentPath, entry.name)).split(path.sep).join("/");
  const bare = file.slice(0, -".html".length);
  const canonical = bare === "/index" ? "/" : bare;
  const name = canonical === "/" ? "home" : canonical.split("/").at(-1);
  for (const route of new Set([canonical, bare, file])) {
    pageFiles.set(route, { file, canonical });
    pageNames.set(route, name);
  }
  sitemapPaths.push(canonical);
}

const outbound = new Map([["github", repository]]);

const robots = ["User-agent: *", "Disallow: /go/", "", `Sitemap: ${productionOrigin}/sitemap.xml`, ""].join("\n");
const sitemap = [
  '<?xml version="1.0" encoding="UTF-8"?>',
  '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
  ...sitemapPaths.sort().map(p => `  <url><loc>${escapeHtml(absoluteUrl(p))}</loc></url>`),
  "</urlset>",
].join("\n");

const types = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css",
  ".js": "text/javascript",
  ".png": "image/png",
  ".webp": "image/webp",
  ".jpg": "image/jpeg",
  ".svg": "image/svg+xml",
  ".woff2": "font/woff2",
  ".ico": "image/x-icon",
};
const security = {
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "same-origin",
  "X-Frame-Options": "DENY",
  "Cache-Control": "no-store",
  "Content-Security-Policy":
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
};

function send(req, res, status, content, headers = {}) {
  const html = headers["Content-Type"] === types[".html"];
  const body = html ? openExternalLinks(versionAssets(String(content), versions)) : content;
  res.writeHead(status, { ...security, "Content-Type": "text/plain; charset=utf-8", ...headers });
  res.end(req.method === "HEAD" ? undefined : body);
}

function stripSiteName(value) {
  return decodeEntities(value.replace(/ \| goodboy$/, ""));
}

function graphFor(canonical, title, description) {
  if (canonical === "/")
    return [website, {
      "@type": "SoftwareApplication", name: siteName, url: absoluteUrl("/"),
      applicationCategory: "DeveloperApplication", operatingSystem: "Any",
      description: decodeEntities(description), license: "https://opensource.org/license/mit",
      offers: { "@type": "Offer", price: "0", priceCurrency: "EUR" },
    }];
  return [website, {
    "@type": "Article", headline: stripSiteName(title), description: decodeEntities(description),
    url: absoluteUrl(canonical), isPartOf: { "@id": website["@id"] }, inLanguage: "en", author: publisher,
  }];
}

function renderPage(html, canonical) {
  const { title, description } = readHead(html);
  const tags = headTags({
    path: canonical, title, description,
    type: canonical === "/" ? "website" : "article", graph: graphFor(canonical, title, description),
  });
  return html.replace("<!-- hero -->", () => hero).replace("</head>", () => tags + "\n</head>");
}

export function config(env = process.env) {
  const base = URL.parse(env.PUBLIC_ORIGIN || "http://localhost:3000");
  if (!base || base.href !== base.origin + "/" || !["https:", "http:"].includes(base.protocol))
    throw new Error("PUBLIC_ORIGIN must be the bare site origin, such as https://goodboy.xaiku.com");
  if (env.NODE_ENV === "production" && base.protocol !== "https:")
    throw new Error("PUBLIC_ORIGIN must use HTTPS in production");
  return { origin: base.origin };
}

export function handler(c, meterProvider) {
  const observe = requestMetrics(meterProvider, pageNames);
  return async (req, res) => {
    const reply = (status, content, headers) => send(req, res, status, content, headers);
    try {
      const url = URL.parse(req.url, "http://localhost");
      observe?.(url, req.method, res);
      if (!url) return reply(400, "Bad request.");
      if (!["GET", "HEAD"].includes(req.method))
        return reply(405, "Method unavailable.", { Allow: "GET, HEAD" });
      const route = url.pathname;

      if (route === "/health") return reply(200, "ok");
      if (route === "/robots.txt") return reply(200, robots);
      if (route === "/sitemap.xml")
        return reply(200, sitemap, { "Content-Type": "application/xml; charset=utf-8" });
      if (route.startsWith("/go/")) {
        const target = route.slice("/go/".length);
        if (!outbound.has(target)) return reply(404, "Page not found.");
        res.outboundTarget = target;
        return reply(302, "", { Location: outbound.get(target) });
      }

      const page = pageFiles.get(route);
      if (page) {
        const html = await readFile(path.join(publicRoot, page.file), "utf8");
        return reply(200, renderPage(html, page.canonical), { "Content-Type": types[".html"] });
      }
      const extension = path.extname(route);
      if (
        !/^\/(?:[a-zA-Z0-9_-]+\/)*[a-zA-Z0-9_-]+\.[a-z0-9]+$/.test(route) ||
        extension === ".html" || !(extension in types)
      )
        return reply(404, "Page not found.");
      try {
        const file = await readFile(path.join(publicRoot, route));
        return reply(200, file, {
          "Content-Type": types[extension],
          "Cache-Control": versions.has(route) && url.searchParams.get("v") === versions.get(route)
            ? immutable : brief,
        });
      } catch (e) {
        if (e.code !== "ENOENT" && e.code !== "ENOTDIR" && e.code !== "EISDIR") throw e;
        return reply(404, "Page not found.");
      }
    } catch {
      console.error("Request failed");
      if (res.headersSent) return res.destroy();
      return reply(503, "Temporarily unavailable. Please try again shortly.");
    }
  };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const provider = startMetrics();
  const server = http
    .createServer({ requestTimeout: 30000, headersTimeout: 15000 }, handler(config(), provider))
    .listen(Number(process.env.PORT || 3000), process.env.HOST || "0.0.0.0");
  const stop = () => server.close(() => {
    provider?.shutdown({ timeoutMillis: 5000 }).catch(() => {
      console.error("Metrics shutdown timed out or failed.");
    });
  });
  process.once("SIGTERM", stop);
  process.once("SIGINT", stop);
}
