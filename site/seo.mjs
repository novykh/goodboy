export const productionOrigin = "https://goodboy.xaiku.com";
export const siteName = "goodboy";
export const repository = "https://github.com/novykh/goodboy";
const defaultImage = { path: "/assets/share-card.png", width: 1536, height: 1024 };

export function escapeHtml(value) {
  return String(value).replaceAll("&", "&amp;").replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;").replaceAll('"', "&quot;");
}

export function absoluteUrl(pagePath) {
  return productionOrigin + pagePath;
}

export const publisher = { "@type": "Organization", name: siteName, url: repository };

export const website = {
  "@type": "WebSite",
  "@id": absoluteUrl("/#website"),
  name: siteName,
  url: absoluteUrl("/"),
  inLanguage: "en",
  publisher,
};

export function readHead(html) {
  const title = html.match(/<title>([^<]*)<\/title>/)?.[1] ?? siteName;
  const description = html.match(/<meta name="description" content="([^"]*)">/)?.[1] ?? "";
  return { title, description };
}

// Title and description arrive HTML-escaped from page markup, so they are written back unchanged.
export function headTags({ path, title, description, type = "article", graph }) {
  const url = absoluteUrl(path);
  const image = absoluteUrl(defaultImage.path);
  const data = JSON.stringify({ "@context": "https://schema.org", "@graph": graph })
    .replaceAll("<", "\\u003c");
  return [
    `<link rel="canonical" href="${escapeHtml(url)}">`,
    `<meta property="og:site_name" content="${siteName}">`,
    `<meta property="og:type" content="${type}">`,
    `<meta property="og:title" content="${title}">`,
    `<meta property="og:description" content="${description}">`,
    `<meta property="og:url" content="${escapeHtml(url)}">`,
    `<meta property="og:image" content="${image}">`,
    `<meta property="og:image:width" content="${defaultImage.width}">`,
    `<meta property="og:image:height" content="${defaultImage.height}">`,
    `<meta name="twitter:card" content="summary_large_image">`,
    `<script type="application/ld+json">${data}</script>`,
  ].join("\n");
}

export function decodeEntities(value) {
  return value.replaceAll("&quot;", '"').replaceAll("&lt;", "<")
    .replaceAll("&gt;", ">").replaceAll("&amp;", "&");
}

export function openExternalLinks(html) {
  return html.replace(/<a\s[^>]*href="https?:\/\/[^"]*"[^>]*>/g, tag =>
    tag.includes(`href="${productionOrigin}/`) || /\starget=/.test(tag)
      ? tag : tag.replace(/>$/, ' target="_blank" rel="noopener">'));
}
