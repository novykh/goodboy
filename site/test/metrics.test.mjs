import test from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import {
  AggregationTemporality,
  InMemoryMetricExporter,
  MeterProvider,
  PeriodicExportingMetricReader,
} from "@opentelemetry/sdk-metrics";
import { handler } from "../server.mjs";
import { startMetrics } from "../metrics.mjs";

async function listen(t, listener) {
  const server = createServer(listener);
  await new Promise((resolve, reject) => server.once("error", reject).listen(0, "127.0.0.1", resolve));
  t.after(() => new Promise(resolve => server.close(resolve)));
  return "http://127.0.0.1:" + server.address().port;
}

test("finished requests export bounded page, source, outbound, error and duration measurements", async t => {
  const output = t.mock.method(console, "log", () => {});
  const exporter = new InMemoryMetricExporter(AggregationTemporality.CUMULATIVE);
  const provider = new MeterProvider({ readers: [new PeriodicExportingMetricReader({ exporter })] });
  t.after(() => provider.shutdown());
  const origin = await listen(t, handler({ origin: "http://localhost" }, provider));
  for (const [url, method, status] of [
    ["/?utm_source=linkedin&token=private-marker", "GET", 200],
    ["/index.html?utm_source=LinkedIn", "GET", 200],
    ["/field-guide", "GET", 200],
    ["/field-guide.html?utm_source=private-marker", "GET", 200],
    ["/guides/building-blind", "GET", 200],
    ["/go/github", "GET", 302],
    ["/go/github?ref=private-marker", "GET", 302],
    ["/go/private-marker", "GET", 404],
    ["/private-marker", "GET", 404],
    ["/", "POST", 405],
    ["/", "HEAD", 200],
    ["/press.css", "GET", 200],
  ]) {
    const response = await fetch(origin + url, {
      method, redirect: "manual",
      headers: { referer: "https://private-marker.example/", cookie: "private-marker=test" },
    });
    assert.equal(response.status, status, url);
    await response.arrayBuffer();
  }
  const events = output.mock.calls.map(({ arguments: [line] }) => JSON.parse(line));
  assert.equal(events.filter(event => event.event === "page_view").length, 5);
  assert.equal(events.filter(event => event.event === "outbound_click").length, 2);
  for (const event of events) {
    assert.equal(event.value, 1);
    assert.equal(new Date(event.timestamp).toISOString(), event.timestamp);
    assert.ok(!JSON.stringify(event).includes("private-marker"));
  }
  await provider.forceFlush();
  const metrics = exporter.getMetrics().flatMap(batch => batch.scopeMetrics.flatMap(scope => scope.metrics));
  const points = name => metrics.find(metric => metric.descriptor.name === name)?.dataPoints || [];
  // Netdata charts monotonic sums as per-second rates; non-monotonic sums keep plain counts.
  for (const name of ["goodboy_page_views", "goodboy_outbound_clicks", "goodboy_request_errors"])
    assert.equal(metrics.find(metric => metric.descriptor.name === name)?.isMonotonic, false, name);
  assert.deepEqual(
    points("goodboy_page_views").map(({ attributes: { page, source }, value }) => [page, source, value]).sort(),
    [["home", "linkedin", 1], ["home", "other", 1], ["field-guide", "other", 2], ["building-blind", "other", 1]].sort(),
  );
  assert.deepEqual(
    points("goodboy_outbound_clicks").map(({ attributes, value }) => [attributes.target, value]),
    [["github", 2]],
  );
  const errors = points("goodboy_request_errors");
  assert.equal(errors.filter(p => p.attributes.status_class === "4xx").reduce((n, p) => n + p.value, 0), 3);
  const durations = points("http.server.request.duration");
  assert.equal(durations.reduce((n, p) => n + p.value.count, 0), 12);
  assert.ok(!JSON.stringify(metrics).includes("private-marker"));
  for (const point of [...errors, ...durations])
    assert.ok(["page", "go", "other"].includes(point.attributes.route), point.attributes.route);
});

test("metrics stay off without an endpoint and with an unusable one", t => {
  const complaint = t.mock.method(console, "error", () => {});
  assert.equal(startMetrics({}), undefined);
  assert.equal(startMetrics({ OTEL_EXPORTER_OTLP_METRICS_ENDPOINT: "not a url" }), undefined);
  assert.equal(startMetrics({
    OTEL_EXPORTER_OTLP_METRICS_ENDPOINT: "http://127.0.0.1:4318/v1/metrics", OTEL_METRIC_EXPORT_INTERVAL: "0",
  }), undefined);
  assert.equal(complaint.mock.callCount(), 2);
});
