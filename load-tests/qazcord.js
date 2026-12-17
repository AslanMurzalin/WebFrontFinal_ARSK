import http from 'k6/http';
import { check, sleep } from 'k6';
import ws from 'k6/ws';
import { browser } from 'k6/browser';

const tiers = {
  '1K': 1000,
  '5K': 5000,
  '10K': 10000,
  '25K': 25000,
  '50K': 50000,
  '75K': 75000,
  '100K': 100000,
  1000: 1000,
  5000: 5000,
  10000: 10000,
  25000: 25000,
  50000: 50000,
  75000: 75000,
  100000: 100000,
};
const tierInput = String(__ENV.TIER || '1K').toUpperCase();
const tier = tiers[tierInput] || Number(tierInput);
if (!tiers[tierInput] && !Object.values(tiers).includes(tier)) {
  throw new Error(`TIER must be one of ${Object.keys(tiers).join(', ')}`);
}
const protocolVUs = tiers[tier];
const base = __ENV.BASE_URL || 'http://localhost:8000/api/v1';
const browserBase = __ENV.BROWSER_BASE_URL || base.replace(/\/api\/v1$/, '');
const think = Number(__ENV.THINK_TIME_SECONDS || 2);
const token = __ENV.AUTH_TOKEN || '';

export const options = {
  scenarios: {
    protocol: {
      executor: 'ramping-vus',
      startVUs: 1,
      stages: [
        { duration: __ENV.RAMP_UP || '2m', target: protocolVUs },
        { duration: __ENV.HOLD || '5m', target: protocolVUs },
        { duration: '1m', target: 0 },
      ],
      exec: 'protocolFlow',
    },
    browser: {
      executor: 'constant-vus',
      vus: Number(__ENV.BROWSER_VUS || 1),
      duration: __ENV.BROWSER_DURATION || '5m',
      options: { browser: { type: 'chromium' } },
      exec: 'browserFlow',
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<1000'],
  },
};

const headers = token ? { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' } : { 'Content-Type': 'application/json' };

export function protocolFlow() {
  const guilds = http.get(`${base}/guilds`, { headers, tags: { flow: 'guild-list' } });
  check(guilds, { 'guild list succeeds': (r) => r.status === 200 || r.status === 401 });
  const channels = http.get(`${base}/users/me/channels`, { headers, tags: { flow: 'channel-list' } });
  check(channels, { 'channel list responds': (r) => r.status < 500 });
  if (token && channels.status === 200) {
    const channelId = channels.json('0.id');
    if (channelId) {
      const message = http.post(`${base}/channels/${channelId}/messages`, JSON.stringify({ client_nonce: `${__VU}-${__ITER}`, content: 'load-test fixture' }), { headers, tags: { flow: 'message-write' } });
      check(message, { 'message write responds': (r) => r.status < 500 });
      ws.connect(`${base.replace(/^http/, 'ws').replace(/\/api\/v1$/, '')}/ws`, { headers, tags: { flow: 'websocket' } }, () => {});
    }
  }
  sleep(think);
}

export async function browserFlow() {
  const page = await browser.newPage();
  try {
    await page.goto(browserBase);
    await page.locator('body').waitFor();
    await page.locator('body').click({ position: { x: 10, y: 10 } });
    sleep(think);
  } finally {
    await page.close();
  }
}
