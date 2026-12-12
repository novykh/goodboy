import {
  AggregationTemporality,
  MeterProvider,
  PeriodicExportingMetricReader,
} from "@opentelemetry/sdk-metrics";
import { OTLPMetricExporter } from "@opentelemetry/exporter-metrics-otlp-proto";
import { resourceFromAttributes } from "@opentelemetry/resources";

export function startMetrics(env = process.env) {
  if (!env.OTEL_EXPORTER_OTLP_METRICS_ENDPOINT) return;
  try {
    const endpoint = new URL(env.OTEL_EXPORTER_OTLP_METRICS_ENDPOINT);
    const interval = Number(env.OTEL_METRIC_EXPORT_INTERVAL ?? 60000);
    if (
      !["http:", "https:"].includes(endpoint.protocol) ||
      !Number.isInteger(interval) ||
      interval <= 0 ||
      interval > 2147483647
    )
      throw new Error("Invalid metrics configuration");
    const exporter = new OTLPMetricExporter({
      url: endpoint.href,
      temporalityPreference: AggregationTemporality.CUMULATIVE,
    });
    return new MeterProvider({
      resource: resourceFromAttributes({ "service.name": "goodboy" }),
      readers: [new PeriodicExportingMetricReader({ exporter, exportIntervalMillis: interval })],
    });
  } catch {
    console.error("Metrics disabled because exporter configuration is invalid.");
  }
}

function logEvent(event, attributes = {}) {
  console.log(JSON.stringify({ event, timestamp: new Date().toISOString(), value: 1, ...attributes }));
}

// Labels come from fixed lists only. Raw addresses, queries, cookies and referrers never reach a metric or a log line.
export function requestMetrics(provider, pageNames) {
  if (!provider) return;
  const meter = provider.getMeter("goodboy");
  // Up-down counters reach Netdata as plain totals; monotonic counters become per-second rates.
  const views = meter.createUpDownCounter("goodboy_page_views", { unit: "{view}" });
  const clicks = meter.createUpDownCounter("goodboy_outbound_clicks", { unit: "{click}" });
  const errors = meter.createUpDownCounter("goodboy_request_errors", { unit: "{request}" });
  const duration = meter.createHistogram("http.server.request.duration", {
    unit: "s",
    advice: {
      explicitBucketBoundaries: [0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1, 2.5, 5, 7.5, 10],
    },
  });
  return (url, method, res) => {
    const started = performance.now();
    const page = pageNames.get(url?.pathname);
    const route = page ? "page" : url?.pathname?.startsWith("/go/") ? "go" : "other";
    const source = url?.searchParams.get("utm_source") === "linkedin" ? "linkedin" : "other";
    res.once("close", () => {
      const status = res.statusCode;
      const status_class = res.writableFinished ? Math.floor(status / 100) + "xx" : "aborted";
      const attributes = { route, status_class };
      duration.record((performance.now() - started) / 1000, attributes);
      if (!res.writableFinished || status >= 400) errors.add(1, attributes);
      if (!res.writableFinished || method !== "GET") return;
      if (page && status === 200) {
        views.add(1, { page, source });
        logEvent("page_view", { page, source });
      }
      const target = res.outboundTarget;
      if (target && status === 302) {
        clicks.add(1, { target });
        logEvent("outbound_click", { target });
      }
    });
  };
}
