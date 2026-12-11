import assert from "node:assert/strict";
import test from "node:test";
import { SequenceTracker, startRealtimeSocket } from "../src/app/realtime.mjs";

class FakeSocket {
  static instances = [];

  constructor(url) {
    this.url = url;
    this.sent = [];
    this.closeCount = 0;
    FakeSocket.instances.push(this);
  }

  send(value) {
    this.sent.push(value);
  }

  close() {
    this.closeCount += 1;
    this.onclose?.({});
  }

  open() {
    this.onopen?.({});
  }

  remoteClose() {
    this.onclose?.({});
  }

  receive(frame) {
    this.onmessage?.({ data: JSON.stringify(frame) });
  }
}

test("WebSocket reconnects with backoff, reauthenticates, and stops cleanly", () => {
  FakeSocket.instances = [];
  const timers = [];
  const connectionStates = [];
  let readyCount = 0;
  const stop = startRealtimeSocket({
    url: "ws://test/ws",
    token: "access-token",
    WebSocketImpl: FakeSocket,
    onConnectionChange: (connected) => connectionStates.push(connected),
    onReady: () => readyCount++,
    setTimer: (callback, delay) => {
      const timer = { callback, delay, cleared: false };
      timers.push(timer);
      return timer;
    },
    clearTimer: (timer) => {
      timer.cleared = true;
    },
    random: () => 0,
  });

  const first = FakeSocket.instances[0];
  first.open();
  assert.deepEqual(JSON.parse(first.sent[0]), { op: "AUTH", token: "access-token" });
  first.remoteClose();
  assert.equal(timers[0].delay, 500);

  timers[0].callback();
  const second = FakeSocket.instances[1];
  second.open();
  assert.deepEqual(JSON.parse(second.sent[0]), { op: "AUTH", token: "access-token" });
  second.remoteClose();
  assert.equal(timers[1].delay, 1_000);

  timers[1].callback();
  const third = FakeSocket.instances[2];
  third.open();
  assert.deepEqual(JSON.parse(third.sent[0]), { op: "AUTH", token: "access-token" });
  third.receive({ op: "READY" });
  assert.equal(readyCount, 1);
  assert.deepEqual(connectionStates, [false, false, true]);

  stop();
  assert.equal(third.closeCount, 1);
  assert.equal(FakeSocket.instances.length, 3);
});

test("sequence tracker detects and fills message gaps without advancing over them", () => {
  const tracker = new SequenceTracker();
  tracker.seed([{ seq: 42 }]);

  assert.equal(tracker.observe({ seq: 45 }), "gap");
  assert.equal(tracker.lastSeq, 42);
  assert.equal(tracker.hasGap, true);

  tracker.reconcile([{ seq: 43 }, { seq: 44 }]);
  assert.equal(tracker.lastSeq, 45);
  assert.equal(tracker.hasGap, false);
  assert.equal(tracker.observe({ seq: 44 }), "duplicate");
});
