// Where the server is. NEXT_PUBLIC_BRAIN_URL wins (local development, a separately hosted
// server); otherwise the server is the one that served this page, so a shared link works
// whatever its address. Typed chat uses http(s); voice uses a WebSocket, ws(s). Either
// scheme may be configured.

type Place = { protocol: string; host: string };

export function serverUrl(
  kind: "http" | "ws",
  configured: string | undefined = process.env.NEXT_PUBLIC_BRAIN_URL,
  place: Place | undefined = globalThis.location,
): string {
  const base = configured ? configured.replace(/\/$/, "") : place ? `${place.protocol}//${place.host}` : "";
  return kind === "http" ? base.replace(/^ws(s?):/, "http$1:") : base.replace(/^http(s?):/, "ws$1:");
}
