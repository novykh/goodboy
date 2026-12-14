import { after, before, test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { createServer } from "node:http";
import { readFileSync } from "node:fs";
import { config, handler } from "../server.mjs";

const canonicalOrigin = "https://goodboy.xaiku.com";
const pages = ["/", "/field-guide", "/guides/building-blind"];

let server, origin;
before(async () => {
  server = createServer(handler({ origin: "http://localhost:3000" }));
  await new Promise((resolve, reject) => server.once("error", reject).listen(0, "127.0.0.1", resolve));
  origin = "http://127.0.0.1:" + server.address().port;
});
after(async () => {
  if (server) await new Promise(resolve => server.close(resolve));
});

const get = (path, options) => fetch(origin + path, { redirect: "manual", ...options });
const hashOf = path => createHash("sha256")
  .update(readFileSync(new URL("../public" + path, import.meta.url))).digest("hex").slice(0, 12);

test("every editorial page is served as HTML under a strict content policy", async () => {
  for (const path of pages) {
    const response = await get(path);
    assert.equal(response.status, 200, path);
    assert.match(response.headers.get("content-type"), /^text\/html/, path);
    assert.equal(response.headers.get("cache-control"), "no-store", path);
    assert.equal(response.headers.get("x-content-type-options"), "nosniff", path);
    assert.equal(response.headers.get("x-frame-options"), "DENY", path);
    const policy = response.headers.get("content-security-policy");
    assert.match(policy, /default-src 'self'/, path);
    assert.match(policy, /script-src 'self'/, path);
    assert.match(policy, /style-src 'self'/, path);
    assert.match(policy, /form-action 'none'/, path);
  }
});

test("pages carry nothing the content policy would block", async () => {
  for (const path of pages) {
    const html = await (await get(path)).text();
    assert.doesNotMatch(html, /\sstyle="/, path + " has an inline style attribute");
    assert.doesNotMatch(html, /<style[\s>]/, path + " has an inline style element");
    assert.doesNotMatch(html, /\son[a-z]+="/, path + " has an inline event handler");
    for (const [tag] of html.matchAll(/<script[^>]*>/g))
      assert.match(tag, /type="application\/ld\+json"|\ssrc="\//, path + " " + tag);
  }
});

test("the front page draws its hero illustration inline so it can move", async () => {
  const html = await (await get("/")).text();
  assert.doesNotMatch(html, /<!-- hero -->/);
  assert.match(html, /<svg[^>]*class="slap"[^>]*role="img"[^>]*aria-labelledby="slap-title"/);
  assert.match(html, /<title id="slap-title">[^<]{40,}<\/title>/);
  assert.doesNotMatch(html, /<\?xml/);
});

test("each page names its canonical address, share card and structured data", async () => {
  for (const path of pages) {
    const html = await (await get(path)).text();
    assert.ok(html.includes(`<link rel="canonical" href="${canonicalOrigin}${path}">`), path);
    assert.match(html, /<meta name="description" content="[^"]{60,170}">/, path);
    assert.ok(html.includes(`<meta property="og:image" content="${canonicalOrigin}/assets/share-card.png">`), path);
    const data = JSON.parse(html.match(/<script type="application\/ld\+json">(.*?)<\/script>/s)[1]);
    assert.equal(data["@context"], "https://schema.org", path);
    assert.ok(data["@graph"].some(node => node["@type"] === "WebSite"), path);
  }
  const home = await (await get("/")).text();
  const graph = JSON.parse(home.match(/<script type="application\/ld\+json">(.*?)<\/script>/s)[1])["@graph"];
  const app = graph.find(node => node["@type"] === "SoftwareApplication");
  assert.equal(app.offers.price, "0");
});

test("the share card exists at the size the pages announce", async () => {
  const png = readFileSync(new URL("../public/assets/share-card.png", import.meta.url));
  assert.equal(png.readUInt32BE(16), 1536);
  assert.equal(png.readUInt32BE(20), 1024);
});

test("page addresses work with and without the file ending", async () => {
  for (const path of ["/index.html", "/field-guide.html", "/guides/building-blind.html"])
    assert.equal((await get(path)).status, 200, path);
});

test("sitemap lists each editorial page once and robots points to it", async () => {
  const sitemap = await get("/sitemap.xml");
  assert.equal(sitemap.status, 200);
  assert.match(sitemap.headers.get("content-type"), /application\/xml/);
  const locations = [...(await sitemap.text()).matchAll(/<loc>([^<]+)<\/loc>/g)].map(match => match[1]);
  assert.deepEqual(locations.sort(), pages.map(path => canonicalOrigin + path).sort());
  const robots = await get("/robots.txt");
  assert.equal(robots.status, 200);
  const text = await robots.text();
  assert.match(text, /^Disallow: \/go\/$/m);
  assert.ok(text.includes(`Sitemap: ${canonicalOrigin}/sitemap.xml`));
});

test("pages reference local assets by content hash", async () => {
  for (const path of pages) {
    const html = await (await get(path)).text();
    const references = [...html.matchAll(/(?:src|href)="(\/[^"#?]+\.(?:css|js|webp|png|jpg|svg))(?:\?v=([0-9a-f]+))?"/g)];
    assert.ok(references.length > 0, path);
    for (const [, asset, version] of references) assert.equal(version, hashOf(asset), path + " " + asset);
  }
});

test("a hashed asset is cached for a year and an unversioned one briefly", async () => {
  const versioned = await get("/press.css?v=" + hashOf("/press.css"));
  assert.equal(versioned.status, 200);
  assert.equal(versioned.headers.get("cache-control"), "public, max-age=31536000, immutable");
  for (const url of ["/press.css", "/press.css?v=000000000000", "/assets/mark.svg"]) {
    const response = await get(url);
    assert.equal(response.status, 200, url);
    assert.equal(response.headers.get("cache-control"), "public, max-age=3600", url);
  }
});

test("external links open in a new tab without giving the new page access to ours", async () => {
  let external = 0;
  for (const path of pages) {
    const html = await (await get(path)).text();
    for (const [tag] of html.matchAll(/<a\s[^>]*>/g)) {
      const href = tag.match(/href="([^"]*)"/)?.[1] ?? "";
      if (!/^https?:\/\//.test(href) || href.startsWith(canonicalOrigin + "/")) {
        assert.doesNotMatch(tag, /target=/, path + " " + tag);
        continue;
      }
      external++;
      assert.match(tag, /\starget="_blank"/, path + " " + tag);
      assert.match(tag, /\srel="[^"]*\bnoopener\b[^"]*"/, path + " " + tag);
    }
  }
  assert.ok(external >= 6, "found " + external + " external links");
});

test("internal links and fragments on every page lead somewhere", async () => {
  for (const path of pages) {
    const html = await (await get(path)).text();
    for (const [, href] of html.matchAll(/<a\s[^>]*href="(\/[^"]*|#[^"]*)"/g)) {
      const [target, fragment] = href.split("#");
      const response = await get(target || path);
      assert.ok([200, 302].includes(response.status), path + " links to " + href);
      if (fragment && response.status === 200)
        assert.ok((await response.text()).includes(`id="${fragment}"`), path + " links to missing #" + fragment);
    }
  }
});

test("counted outbound links redirect to known destinations only", async () => {
  const github = await get("/go/github");
  assert.equal(github.status, 302);
  assert.equal(github.headers.get("location"), "https://github.com/novykh/goodboy");
  assert.equal((await get("/go/elsewhere")).status, 404);
  assert.equal((await get("/go/github/extra")).status, 404);
});

test("the health check answers ok and is never cached", async () => {
  const health = await get("/health");
  assert.equal(health.status, 200);
  assert.equal(health.headers.get("content-type"), "text/plain; charset=utf-8");
  assert.equal(health.headers.get("cache-control"), "no-store");
  assert.equal(await health.text(), "ok");
});

test("source files, settings and anything outside the public folder stay private", async () => {
  for (const path of ["/server.mjs", "/package.json", "/.env", "/Dockerfile", "/test/site.test.mjs",
    "/..%2fserver.mjs", "/assets/../../server.mjs", "/assets/hero.txt", "/missing"])
    assert.equal((await get(path)).status, 404, path);
});

test("the site only reads, so other request methods are refused", async () => {
  for (const method of ["POST", "PUT", "DELETE"])
    assert.equal((await get("/", { method })).status, 405, method);
  const head = await get("/", { method: "HEAD" });
  assert.equal(head.status, 200);
  assert.equal(await head.text(), "");
});

test("production refuses to start on an address that is not a bare HTTPS origin", () => {
  assert.equal(config({}).origin, "http://localhost:3000");
  assert.equal(config({ NODE_ENV: "production", PUBLIC_ORIGIN: canonicalOrigin }).origin, canonicalOrigin);
  assert.throws(() => config({ NODE_ENV: "production", PUBLIC_ORIGIN: "http://goodboy.xaiku.com" }), /HTTPS/);
  assert.throws(() => config({ PUBLIC_ORIGIN: "https://goodboy.xaiku.com/path" }), /origin/);
  assert.throws(() => config({ PUBLIC_ORIGIN: "ftp://goodboy.xaiku.com" }), /origin/);
});
