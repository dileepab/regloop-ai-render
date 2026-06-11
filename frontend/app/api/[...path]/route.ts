export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const HOP_BY_HOP_HEADERS = new Set([
  "connection",
  "content-length",
  "host",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailer",
  "transfer-encoding",
  "upgrade",
]);

function backendBaseUrl() {
  if (process.env.BACKEND_URL) {
    return validateBackendBaseUrl(process.env.BACKEND_URL);
  }
  if (process.env.BACKEND_HOSTPORT) {
    return validateBackendBaseUrl(`http://${process.env.BACKEND_HOSTPORT}`);
  }
  return "http://localhost:8000";
}

function validateBackendBaseUrl(value: string) {
  const base = value.replace(/\/$/, "");
  if (base === "http://localhost:8000") return base;
  if (/^http:\/\/[a-z0-9.-]+:\d+$/i.test(base)) return base;
  if (/^https:\/\/[a-z0-9-]+\.onrender\.com$/i.test(base)) return base;
  throw new Error("Invalid backend URL");
}

function apiTarget(base: string, path: string[], search: string) {
  const safePath = path.map((part) => encodeURIComponent(part)).join("/");
  return `${base}/api/${safePath}${search}`;
}

function forwardedHeaders(request: Request) {
  const headers = new Headers(request.headers);
  for (const key of HOP_BY_HOP_HEADERS) {
    headers.delete(key);
  }
  return headers;
}

function responseHeaders(upstream: Response) {
  const headers = new Headers(upstream.headers);
  for (const key of HOP_BY_HOP_HEADERS) {
    headers.delete(key);
  }
  return headers;
}

async function proxy(request: Request, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  const url = new URL(request.url);
  const target = apiTarget(backendBaseUrl(), path, url.search);
  const method = request.method.toUpperCase();
  const hasBody = !["GET", "HEAD"].includes(method);

  const init: RequestInit & { duplex?: "half" } = {
    method,
    headers: forwardedHeaders(request),
    redirect: "manual",
  };
  if (hasBody) {
    init.body = request.body;
    init.duplex = "half";
  }

  // nosemgrep: gitlab.nodejs_scan.javascript-ssrf-rule-node_ssrf
  const upstream = await fetch(target, init);
  return new Response(upstream.body, {
    status: upstream.status,
    statusText: upstream.statusText,
    headers: responseHeaders(upstream),
  });
}

export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const PATCH = proxy;
export const DELETE = proxy;
export const OPTIONS = proxy;
