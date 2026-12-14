/**
 * Resolve backend HTTP, WebSocket, and LiveKit URLs with HTTPS/WSS awareness.
 */

export function getApiUrl({ envUrl = process.env.NEXT_PUBLIC_API_URL, location } = {}) {
  if (envUrl) return envUrl;
  const loc = location ?? (typeof window !== "undefined" ? window.location : undefined);
  if (loc) {
    const scheme = loc.protocol === "https:" ? "https" : "http";
    return `${scheme}://${loc.hostname}:8000`;
  }
  return "http://localhost:8000";
}

export function getWsUrl({ envUrl = process.env.NEXT_PUBLIC_WS_URL, location } = {}) {
  if (envUrl) return envUrl;
  const loc = location ?? (typeof window !== "undefined" ? window.location : undefined);
  if (loc) {
    const scheme = loc.protocol === "https:" ? "wss" : "ws";
    return `${scheme}://${loc.hostname}:8000/ws`;
  }
  return "ws://localhost:8000/ws";
}

export function resolveLivekitUrl(url, { location } = {}) {
  const loc = location ?? (typeof window !== "undefined" ? window.location : undefined);
  if (!loc) return url;
  let resolved = url.includes("://localhost") ? url.replace("://localhost", `://${loc.hostname}`) : url;
  if (loc.protocol === "https:" && resolved.startsWith("ws://")) {
    resolved = `wss://${resolved.slice("ws://".length)}`;
  }
  return resolved;
}
