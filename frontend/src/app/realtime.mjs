/** Track contiguous message sequence numbers and hold newer events across a gap. */
export class SequenceTracker {
  constructor() {
    this.lastSeq = null;
    this.pending = new Map();
  }

  reset() {
    this.lastSeq = null;
    this.pending.clear();
  }

  seed(messages) {
    this.lastSeq = messages.reduce((max, message) => Math.max(max, message.seq), 0);
    this.#advance();
  }

  observe(message) {
    if (this.lastSeq !== null && message.seq <= this.lastSeq) return "duplicate";
    this.pending.set(message.seq, message);
    if (this.lastSeq === null) return "uninitialized";
    if (message.seq > this.lastSeq + 1) return "gap";
    this.#advance();
    return "contiguous";
  }

  reconcile(messages) {
    if (this.lastSeq === null) this.lastSeq = 0;
    for (const message of messages) {
      if (message.seq > this.lastSeq) this.pending.set(message.seq, message);
    }
    this.#advance();
    return this.lastSeq;
  }

  get hasGap() {
    if (this.lastSeq === null) return this.pending.size > 0;
    return [...this.pending.keys()].some((seq) => seq > this.lastSeq + 1);
  }

  #advance() {
    if (this.lastSeq === null) return;
    for (const seq of this.pending.keys()) {
      if (seq <= this.lastSeq) this.pending.delete(seq);
    }
    while (this.pending.has(this.lastSeq + 1)) {
      this.pending.delete(this.lastSeq + 1);
      this.lastSeq += 1;
    }
  }
}

/** Open an authenticated WebSocket and reconnect with bounded exponential backoff. */
/**
 * @param {object} options
 * @param {string} options.url
 * @param {string} options.token
 * @param {(frame: {op?: string, channel_id?: string, guild_id?: string, message_id?: string, data?: {id: string, seq: number, channel_id: string, author_id: string, author_username: string, author_display_name: string, content: string, created_at: string, attachments?: Array<{id: string, filename: string, content_type: string, size_bytes: number, url: string}>}}) => void} [options.onFrame]
 * @param {() => void} [options.onReady]
 * @param {(connected: boolean) => void} [options.onConnectionChange]
 * @param {(socket: WebSocket | null) => void} [options.onSocketChange]
 * @param {typeof WebSocket} [options.WebSocketImpl]
 * @param {(callback: () => void, delay: number) => ReturnType<typeof setTimeout>} [options.setTimer]
 * @param {(timer: ReturnType<typeof setTimeout>) => void} [options.clearTimer]
 * @param {() => number} [options.random]
 */
export function startRealtimeSocket({
  url,
  token,
  onFrame,
  onReady,
  onConnectionChange,
  onSocketChange,
  WebSocketImpl = WebSocket,
  setTimer = setTimeout,
  clearTimer = clearTimeout,
  random = Math.random,
}) {
  let disposed = false;
  let retryAttempt = 0;
  let socket;
  let retryTimer;

  const scheduleReconnect = () => {
    if (disposed) return;
    onConnectionChange?.(false);
    const delay = Math.min(10_000, 500 * 2 ** retryAttempt);
    retryAttempt = Math.min(retryAttempt + 1, 5);
    retryTimer = setTimer(connect, delay + Math.floor(random() * delay * 0.2));
  };

  function connect() {
    if (disposed) return;
    try {
      socket = new WebSocketImpl(url);
    } catch {
      onSocketChange?.(null);
      scheduleReconnect();
      return;
    }

    const currentSocket = socket;
    onSocketChange?.(currentSocket);
    currentSocket.onopen = () => {
      currentSocket.send(JSON.stringify({ op: "AUTH", token }));
    };
    currentSocket.onmessage = (event) => {
      let frame;
      try {
        frame = JSON.parse(event.data);
      } catch {
        return;
      }
      if (frame.op === "READY") {
        retryAttempt = 0;
        onConnectionChange?.(true);
        onReady?.();
      }
      onFrame?.(frame);
    };
    currentSocket.onclose = () => {
      if (socket !== currentSocket) return;
      socket = undefined;
      onSocketChange?.(null);
      scheduleReconnect();
    };
    currentSocket.onerror = () => currentSocket.close();
  }

  connect();

  return () => {
    disposed = true;
    if (retryTimer !== undefined) clearTimer(retryTimer);
    const currentSocket = socket;
    socket = undefined;
    onSocketChange?.(null);
    onConnectionChange?.(false);
    currentSocket?.close();
  };
}
