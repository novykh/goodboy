# goodboy site

The public site for the goodboy plugin, intended for `https://goodboy.xaiku.com`. It is a dependency-light Node.js 24 `node:http` server that serves static editorial pages from `public/`. There is no database, no form and no visitor state.

## Run locally

Use Node.js 24 or newer.

```sh
npm ci
npm test
npm start
```

Open http://localhost:3000.

## Pages

Every `.html` file under `public/` is a page. The server serves it with and without the file ending, adds its canonical link, share card and structured data, and lists it in `/sitemap.xml`. To add a guide, add `public/guides/<slug>.html` with a `<title>` ending in ` | goodboy` and a `<meta name="description">`, then add its path to `pages` in `test/site.test.mjs`.

The front page hero is `public/assets/hero.svg`. The server places it inline where `index.html` has `<!-- hero -->`, so `press.css` can animate it. `public/assets/share-card.png` is a 1536 by 1024 render of the same file for link previews. Render it again after changing the drawing:

```sh
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --hide-scrollbars \
  --window-size=1536,1024 --screenshot=public/assets/share-card.png "file://$PWD/public/assets/hero.svg"
```

Pages are served under a content policy that allows same-site styles and scripts only. Use classes in `press.css`. Inline `style` attributes, `<style>` elements and inline scripts will not run, and `npm test` fails on them.

Links to other sites open in a new tab automatically. `/go/github` redirects to the plugin repository and counts the click. Add a destination to `outbound` in `server.mjs` to count another one.

## Configure

| Setting | Value |
| --- | --- |
| PUBLIC_ORIGIN | The bare site origin. Production requires HTTPS, for example `https://goodboy.xaiku.com`. Defaults to `http://localhost:3000`. |
| PORT | Listening port, default 3000. |
| OTEL_EXPORTER_OTLP_METRICS_ENDPOINT | Optional OTLP/HTTP metrics URL ending in `/v1/metrics`. Unset disables export. |
| OTEL_METRIC_EXPORT_INTERVAL | Export interval in milliseconds, default 60000. |

Canonical links, the sitemap and share cards always use `https://goodboy.xaiku.com`, set as `productionOrigin` in `seo.mjs`.

## Deploy

Build from this directory with `docker build -t goodboy-site .`. The app is one container with no volume. Run it with `NODE_ENV=production` (the image default), `PUBLIC_ORIGIN=https://goodboy.xaiku.com`, and a reverse proxy that terminates HTTPS and forwards to port 3000. Restrict direct access to the container port.

After a deploy, check that `/`, `/field-guide`, `/guides/building-blind`, `/sitemap.xml` and `/robots.txt` return 200, that `/go/github` redirects to the repository, and that `/server.mjs`, `/package.json` and `/.env` return 404.

## Monitor in Netdata

Set `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` on the site container to a private, reachable OTLP/HTTP metrics URL. The app identifies itself as `goodboy` and sends metrics asynchronously. Use a Collector that forwards to Netdata, or a Netdata Agent with its OTLP/HTTP receiver enabled. A receiver bound to the host's loopback is unreachable from a separate container. [Netdata OTLP ingestion](https://learn.netdata.cloud/docs/opentelemetry/otlp-ingestion)

| Metric | Meaning | Labels |
| --- | --- | --- |
| `goodboy_page_views` | Successful page requests, including reloads and bots | `page`, `source` (`linkedin` for `?utm_source=linkedin`, otherwise `other`) |
| `goodboy_outbound_clicks` | Redirects through `/go/<target>` | `target` |
| `goodboy_request_errors` | Responses with status 400 or above, and aborted requests | `route`, `status_class` |
| `http.server.request.duration` | Request duration in seconds | `route`, `status_class` |

Page views and outbound clicks are also written to standard output as one JSON line each. Labels come from fixed lists. Raw URLs, query strings, IP addresses, cookies and referrers are never recorded.

Open the homepage with `?utm_source=linkedin`, visit the field guide and click through to GitHub, then look for `goodboy_page_views` in the receiving Agent's charts after two export intervals.
