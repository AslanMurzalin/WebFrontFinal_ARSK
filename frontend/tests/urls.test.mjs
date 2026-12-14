import test from "node:test";
import assert from "node:assert/strict";

import { getApiUrl, getWsUrl, resolveLivekitUrl } from "../src/app/urls.mjs";

test("URL helpers use http/ws when page is served over HTTP", () => {
  const location = { protocol: "http:", hostname: "192.168.1.42" };
  assert.equal(getApiUrl({ envUrl: "", location }), "http://192.168.1.42:8000");
  assert.equal(getWsUrl({ envUrl: "", location }), "ws://192.168.1.42:8000/ws");
  assert.equal(
    resolveLivekitUrl("ws://localhost:7880", { location }),
    "ws://192.168.1.42:7880",
  );
});

test("URL helpers upgrade to https/wss when page is served over HTTPS", () => {
  const location = { protocol: "https:", hostname: "app.qazcord.kz" };
  assert.equal(getApiUrl({ envUrl: "", location }), "https://app.qazcord.kz:8000");
  assert.equal(getWsUrl({ envUrl: "", location }), "wss://app.qazcord.kz:8000/ws");
  assert.equal(
    resolveLivekitUrl("ws://localhost:7880", { location }),
    "wss://app.qazcord.kz:7880",
  );
});

test("explicit env URLs take precedence over window.location fallback", () => {
  const location = { protocol: "https:", hostname: "app.qazcord.kz" };
  assert.equal(
    getApiUrl({ envUrl: "https://api.qazcord.kz", location }),
    "https://api.qazcord.kz",
  );
  assert.equal(
    getWsUrl({ envUrl: "wss://api.qazcord.kz/ws", location }),
    "wss://api.qazcord.kz/ws",
  );
});
