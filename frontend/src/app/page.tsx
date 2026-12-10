"use client";

import { useEffect, useRef, useState } from "react";
import { Hash, Headphones, LogIn, LogOut, Mic, MicOff, Plus, Send, Settings, UserPlus, Wifi, WifiOff } from "lucide-react";
import { AudioPresets, Room, RoomEvent, Track } from "livekit-client";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const WS_URL = process.env.NEXT_PUBLIC_WS_URL ?? "ws://localhost:8000/ws";

type User = { id: string; username: string; display_name: string };
type Guild = { id: string; name: string; owner_id: string };
type Channel = { id: string; guild_id: string; name: string; type: "TEXT" | "VOICE"; next_seq: number };
type Message = { id: string; channel_id: string; author_id: string; seq: number; content: string; created_at: string };

export default function HomePage() {
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [authError, setAuthError] = useState<string | null>(null);

  const [guilds, setGuilds] = useState<Guild[]>([]);
  const [activeGuildId, setActiveGuildId] = useState<string | null>(null);
  const [channels, setChannels] = useState<Channel[]>([]);
  const [activeChannelId, setActiveChannelId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState("");
  const [wsConnected, setWsConnected] = useState(false);
  const [voiceRoom, setVoiceRoom] = useState<string | null>(null);
  const [micMuted, setMicMuted] = useState(false);
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const [showMicSettings, setShowMicSettings] = useState(false);
  const [mics, setMics] = useState<MediaDeviceInfo[]>([]);
  const [selectedMicId, setSelectedMicId] = useState("");
  const [noiseSuppression, setNoiseSuppression] = useState(true);
  const [echoCancellation, setEchoCancellation] = useState(true);
  const [micLevel, setMicLevel] = useState(0);
  const [inviteCode, setInviteCode] = useState<string | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const roomRef = useRef<Room | null>(null);
  const audioContainerRef = useRef<HTMLDivElement | null>(null);
  const meterStopRef = useRef<(() => void) | null>(null);
  const activeChannelRef = useRef<string | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  activeChannelRef.current = activeChannelId;

  useEffect(() => {
    const savedToken = localStorage.getItem("qazcord_token");
    const savedUser = localStorage.getItem("qazcord_user");
    if (savedToken && savedUser) {
      setToken(savedToken);
      try {
        setUser(JSON.parse(savedUser));
      } catch {
        localStorage.removeItem("qazcord_token");
        localStorage.removeItem("qazcord_user");
      }
    }
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function apiFetch<T>(path: string, init?: RequestInit, authToken = token): Promise<T> {
    const res = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
        ...(init?.headers ?? {}),
      },
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      const msg = Array.isArray(err.detail)
        ? err.detail.map((d: { msg?: string }) => d.msg ?? "Validation error").join(", ")
        : typeof err.detail === "string"
          ? err.detail
          : "Request failed";
      throw new Error(msg);
    }
    if (res.status === 204) return undefined as T;
    return res.json();
  }

  async function handleAuth(e: React.FormEvent) {
    e.preventDefault();
    setAuthError(null);
    try {
      const endpoint = authMode === "register" ? "/api/v1/auth/register" : "/api/v1/auth/login";
      const body =
        authMode === "register"
          ? { email, username, display_name: username, password }
          : { email, password };
      const data = await apiFetch<{ access_token: string; user: User }>(endpoint, {
        method: "POST",
        body: JSON.stringify(body),
      });
      setToken(data.access_token);
      setUser(data.user);
      localStorage.setItem("qazcord_token", data.access_token);
      localStorage.setItem("qazcord_user", JSON.stringify(data.user));
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Auth failed");
    }
  }

  useEffect(() => {
    if (!token) return;
    apiFetch<Guild[]>("/api/v1/guilds").then((list) => {
      setGuilds(list);
      if (list.length > 0) setActiveGuildId(list[0].id);
    });

    const ws = new WebSocket(WS_URL);
    wsRef.current = ws;
    ws.onopen = () => ws.send(JSON.stringify({ op: "AUTH", token }));
    ws.onmessage = (ev) => {
      const frame = JSON.parse(ev.data);
      if (frame.op === "READY") setWsConnected(true);
      if (frame.op === "MESSAGE_CREATE" && frame.channel_id === activeChannelRef.current) {
        setMessages((prev) => (prev.some((m) => m.id === frame.data.id) ? prev : [...prev, frame.data]));
      }
    };
    ws.onclose = () => setWsConnected(false);
    return () => ws.close();
  }, [token]);

  useEffect(() => {
    if (!token || !activeGuildId) return;
    apiFetch<Channel[]>(`/api/v1/guilds/${activeGuildId}/channels`).then((list) => {
      setChannels(list);
      const firstText = list.find((c) => c.type === "TEXT");
      setActiveChannelId(firstText?.id ?? null);
    });
  }, [token, activeGuildId]);

  useEffect(() => {
    if (!token || !activeChannelId) return;
    apiFetch<Message[]>(`/api/v1/channels/${activeChannelId}/messages?limit=50`).then(setMessages);
  }, [token, activeChannelId]);

  async function createGuild() {
    const name = window.prompt("Server name:");
    if (!name) return;
    const g = await apiFetch<Guild>("/api/v1/guilds", {
      method: "POST",
      body: JSON.stringify({ name }),
    });
    setGuilds((prev) => [...prev, g]);
    setActiveGuildId(g.id);
  }

  async function joinByInvite() {
    const code = window.prompt("Enter invite code:");
    if (!code) return;
    try {
      const g = await apiFetch<Guild>(`/api/v1/invites/${code.trim()}/join`, {
        method: "POST",
      });
      setGuilds((prev) => (prev.some((x) => x.id === g.id) ? prev : [...prev, g]));
      setActiveGuildId(g.id);
    } catch (err) {
      window.alert(err instanceof Error ? err.message : "Failed to join");
    }
  }

  async function createChannel() {
    if (!activeGuildId) return;
    const name = window.prompt("Channel name (e.g. dev):");
    if (!name) return;
    const ch = await apiFetch<Channel>(`/api/v1/guilds/${activeGuildId}/channels`, {
      method: "POST",
      body: JSON.stringify({ name: name.trim(), type: "TEXT" }),
    });
    setChannels((prev) => [...prev, ch]);
    setActiveChannelId(ch.id);
  }

  function logout() {
    localStorage.removeItem("qazcord_token");
    localStorage.removeItem("qazcord_user");
    setToken(null);
    setUser(null);
    setGuilds([]);
    setChannels([]);
    setMessages([]);
  }

  async function createInvite() {
    if (!activeGuildId) return;
    const inv = await apiFetch<{ code: string }>(`/api/v1/guilds/${activeGuildId}/invites`, {
      method: "POST",
      body: JSON.stringify({}),
    });
    setInviteCode(inv.code);
  }

  async function loadMics() {
    try {
      const devices = await Room.getLocalDevices("audioinput");
      setMics(devices);
      if (!selectedMicId && devices.length > 0) setSelectedMicId(devices[0].deviceId);
    } catch {
      // Ignore if browser blocks device enumeration before mic permission
    }
  }

  function startMicMeter(stream: MediaStream) {
    meterStopRef.current?.();
    const ctx = new AudioContext();
    const source = ctx.createMediaStreamSource(stream);
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 256;
    source.connect(analyser);
    const data = new Uint8Array(analyser.frequencyBinCount);
    let raf = 0;
    const tick = () => {
      analyser.getByteFrequencyData(data);
      const avg = data.reduce((a, b) => a + b, 0) / data.length;
      setMicLevel(Math.min(100, Math.round(avg * 1.8)));
      raf = requestAnimationFrame(tick);
    };
    tick();
    meterStopRef.current = () => {
      cancelAnimationFrame(raf);
      ctx.close().catch(() => {});
      setMicLevel(0);
    };
  }

  async function joinVoice(channelId: string) {
    setVoiceError(null);
    await leaveVoice();
    try {
      const res = await apiFetch<{ token: string; livekit_url: string; room_name: string }>(
        `/api/v1/channels/${channelId}/voice/token`,
        { method: "POST" }
      );
      const room = new Room({
        adaptiveStream: true,
        dynacast: true,
        audioCaptureDefaults: {
          deviceId: selectedMicId || undefined,
          noiseSuppression,
          echoCancellation,
          autoGainControl: true,
        },
        publishDefaults: {
          audioPreset: AudioPresets.speech,
          dtx: true,
          red: true,
        },
      });
      room.on(RoomEvent.TrackSubscribed, (track) => {
        if (track.kind === Track.Kind.Audio && audioContainerRef.current) {
          const el = track.attach();
          audioContainerRef.current.appendChild(el);
        }
      });
      room.on(RoomEvent.TrackUnsubscribed, (track) => {
        track.detach().forEach((el) => el.remove());
      });
      await room.connect(res.livekit_url, res.token);
      await room.localParticipant.setMicrophoneEnabled(true);
      roomRef.current = room;
      setMicMuted(false);
      setVoiceRoom(res.room_name);
      await loadMics();
      const micPub = Array.from(room.localParticipant.audioTrackPublications.values())[0];
      if (micPub?.track?.mediaStream) startMicMeter(micPub.track.mediaStream);
    } catch (err) {
      setVoiceError(err instanceof Error ? err.message : "Voice connection failed");
    }
  }

  async function switchMic(deviceId: string) {
    setSelectedMicId(deviceId);
    if (roomRef.current) {
      await roomRef.current.switchActiveDevice("audioinput", deviceId);
    }
  }

  async function toggleMute() {
    const room = roomRef.current;
    if (!room) return;
    const nextMuted = !micMuted;
    await room.localParticipant.setMicrophoneEnabled(!nextMuted);
    setMicMuted(nextMuted);
  }

  async function leaveVoice() {
    meterStopRef.current?.();
    meterStopRef.current = null;
    if (roomRef.current) {
      await roomRef.current.disconnect();
      roomRef.current = null;
    }
    if (audioContainerRef.current) {
      audioContainerRef.current.innerHTML = "";
    }
    setVoiceRoom(null);
    setMicMuted(false);
  }

  async function sendMessage(e: React.FormEvent) {
    e.preventDefault();
    if (!activeChannelId || !draft.trim()) return;
    const content = draft.trim();
    setDraft("");
    const msg = await apiFetch<Message>(`/api/v1/channels/${activeChannelId}/messages`, {
      method: "POST",
      body: JSON.stringify({ client_nonce: crypto.randomUUID(), content }),
    });
    setMessages((prev) => (prev.some((m) => m.id === msg.id) ? prev : [...prev, msg]));
  }

  if (!token || !user) {
    return (
      <main className="min-h-screen flex items-center justify-center bg-zinc-950 p-4">
        <form onSubmit={handleAuth} className="w-full max-w-sm rounded-xl border border-zinc-800 bg-zinc-900 p-6 space-y-4">
          <h1 className="text-xl font-semibold">QazCord</h1>
          <p className="text-xs text-zinc-400">Lightweight, always-available community & voice hub</p>
          {authError && <div className="rounded bg-red-950/60 border border-red-800 px-3 py-2 text-xs text-red-200">{authError}</div>}
          <input
            type="email"
            required
            placeholder="Email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded-lg bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm outline-none focus:border-indigo-500"
          />
          {authMode === "register" && (
            <input
              type="text"
              required
              minLength={3}
              placeholder="Username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="w-full rounded-lg bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm outline-none focus:border-indigo-500"
            />
          )}
          <input
            type="password"
            required
            minLength={8}
            placeholder="Password (min 8 chars)"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded-lg bg-zinc-950 border border-zinc-800 px-3 py-2 text-sm outline-none focus:border-indigo-500"
          />
          <button type="submit" className="w-full rounded-lg bg-indigo-600 hover:bg-indigo-500 py-2 text-sm font-medium">
            {authMode === "register" ? "Create Account" : "Sign In"}
          </button>
          <button
            type="button"
            onClick={() => setAuthMode(authMode === "login" ? "register" : "login")}
            className="w-full text-xs text-zinc-400 hover:text-zinc-200"
          >
            {authMode === "login" ? "Need an account? Register" : "Already have an account? Sign in"}
          </button>
        </form>
      </main>
    );
  }

  const activeGuild = guilds.find((g) => g.id === activeGuildId);
  const activeChannel = channels.find((c) => c.id === activeChannelId);

  return (
    <div className="h-screen flex bg-zinc-950 text-zinc-100 overflow-hidden">
      {/* Column 1: Guild Rail */}
      <aside className="w-16 bg-zinc-950 border-r border-zinc-800/80 flex flex-col items-center py-3 gap-2">
        {guilds.map((g) => (
          <button
            key={g.id}
            onClick={() => setActiveGuildId(g.id)}
            title={g.name}
            className={`w-11 h-11 rounded-2xl flex items-center justify-center text-sm font-semibold transition ${
              g.id === activeGuildId ? "bg-indigo-600 text-white" : "bg-zinc-800 text-zinc-300 hover:bg-zinc-700"
            }`}
          >
            {g.name.slice(0, 2).toUpperCase()}
          </button>
        ))}
        <button
          onClick={createGuild}
          title="Create Server"
          className="w-11 h-11 rounded-2xl bg-zinc-900 border border-zinc-800 hover:border-emerald-600 text-emerald-400 flex items-center justify-center"
        >
          <Plus className="w-5 h-5" />
        </button>
        <button
          onClick={joinByInvite}
          title="Join by Invite Code"
          className="w-11 h-11 rounded-2xl bg-zinc-900 border border-zinc-800 hover:border-indigo-500 text-indigo-400 flex items-center justify-center"
        >
          <LogIn className="w-5 h-5" />
        </button>
      </aside>

      {/* Column 2: Channels & Voice Bar */}
      <aside className="w-60 bg-zinc-900/70 border-r border-zinc-800/80 flex flex-col">
        <div className="h-12 px-4 border-b border-zinc-800/80 flex items-center justify-between">
          <span className="font-semibold text-sm truncate">{activeGuild?.name ?? "No Server"}</span>
          {activeGuild && (
            <div className="flex items-center gap-2">
              <button onClick={createChannel} title="Create Channel" className="text-zinc-400 hover:text-zinc-100">
                <Plus className="w-4 h-4" />
              </button>
              <button onClick={createInvite} title="Create Invite" className="text-zinc-400 hover:text-zinc-100">
                <UserPlus className="w-4 h-4" />
              </button>
            </div>
          )}
        </div>
        {inviteCode && (
          <div className="mx-3 mt-2 rounded bg-indigo-950/60 border border-indigo-700/60 px-2.5 py-1.5 text-xs">
            Invite code: <span className="font-mono font-semibold">{inviteCode}</span>
          </div>
        )}
        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          {channels.map((ch) => (
            <button
              key={ch.id}
              onClick={() => (ch.type === "TEXT" ? setActiveChannelId(ch.id) : joinVoice(ch.id))}
              className={`w-full flex items-center gap-2 px-2.5 py-1.5 rounded-md text-sm ${
                ch.id === activeChannelId ? "bg-zinc-800 text-white" : "text-zinc-400 hover:bg-zinc-800/50 hover:text-zinc-200"
              }`}
            >
              {ch.type === "TEXT" ? <Hash className="w-4 h-4 shrink-0" /> : <Headphones className="w-4 h-4 shrink-0 text-emerald-400" />}
              <span className="truncate">{ch.name}</span>
            </button>
          ))}
        </div>

        {/* Sticky Voice & Connection Footer */}
        <div className="border-t border-zinc-800/80 p-3 space-y-2 bg-zinc-950/60">
          <div ref={audioContainerRef} className="hidden" />
          {voiceError && (
            <div className="text-[11px] text-red-300 bg-red-950/50 px-2 py-1 rounded break-words">
              {voiceError}
            </div>
          )}
          {showMicSettings && (
            <div className="rounded-lg border border-zinc-800 bg-zinc-900 p-2.5 space-y-2 text-xs">
              <div className="font-medium text-zinc-200">Mic Settings</div>
              <select
                value={selectedMicId}
                onChange={(e) => switchMic(e.target.value)}
                className="w-full rounded bg-zinc-950 border border-zinc-800 px-2 py-1 text-[11px]"
              >
                {mics.length === 0 ? (
                  <option value="">Default Microphone</option>
                ) : (
                  mics.map((m) => (
                    <option key={m.deviceId} value={m.deviceId}>
                      {m.label || `Mic ${m.deviceId.slice(0, 6)}`}
                    </option>
                  ))
                )}
              </select>
              <label className="flex items-center justify-between text-[11px] text-zinc-300">
                <span>Noise Suppression</span>
                <input
                  type="checkbox"
                  checked={noiseSuppression}
                  onChange={(e) => setNoiseSuppression(e.target.checked)}
                />
              </label>
              <label className="flex items-center justify-between text-[11px] text-zinc-300">
                <span>Echo Cancellation</span>
                <input
                  type="checkbox"
                  checked={echoCancellation}
                  onChange={(e) => setEchoCancellation(e.target.checked)}
                />
              </label>
              <div className="space-y-1">
                <div className="text-[10px] text-zinc-400">Input Level</div>
                <div className="h-1.5 w-full rounded bg-zinc-950 overflow-hidden">
                  <div
                    className="h-full bg-emerald-500 transition-all duration-75"
                    style={{ width: `${micMuted ? 0 : micLevel}%` }}
                  />
                </div>
              </div>
            </div>
          )}
          {voiceRoom && (
            <div className="flex items-center justify-between gap-1 text-xs text-emerald-400 bg-emerald-950/40 px-2 py-1 rounded">
              <span className="truncate">Voice: {voiceRoom.slice(0, 12)}...</span>
              <div className="flex items-center gap-1.5 shrink-0">
                <button
                  onClick={toggleMute}
                  title={micMuted ? "Unmute" : "Mute"}
                  className={micMuted ? "text-red-400 hover:text-red-300" : "text-emerald-300 hover:text-white"}
                >
                  {micMuted ? <MicOff className="w-3.5 h-3.5" /> : <Mic className="w-3.5 h-3.5" />}
                </button>
                <button onClick={leaveVoice} className="text-zinc-400 hover:text-white">Leave</button>
              </div>
            </div>
          )}
          <div className="flex items-center justify-between text-xs">
            <div className="flex items-center gap-1.5">
              {wsConnected ? <Wifi className="w-3.5 h-3.5 text-emerald-400" /> : <WifiOff className="w-3.5 h-3.5 text-amber-400" />}
              <span className="font-medium truncate">{user.username}</span>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => {
                  loadMics();
                  setShowMicSettings((v) => !v);
                }}
                title="Mic Settings"
                className="text-zinc-400 hover:text-zinc-100"
              >
                <Settings className="w-4 h-4" />
              </button>
              <button onClick={logout} title="Logout" className="text-zinc-400 hover:text-red-400">
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>
      </aside>

      {/* Column 3: Main Chat Stage */}
      <main className="flex-1 flex flex-col min-w-0">
        <header className="h-12 px-4 border-b border-zinc-800/80 flex items-center gap-2">
          <Hash className="w-4 h-4 text-zinc-400" />
          <span className="font-semibold text-sm">{activeChannel?.name ?? "Select a channel"}</span>
        </header>

        <div className="flex-1 overflow-y-auto p-4 space-y-3">
          {messages.map((m) => (
            <div key={m.id} className="text-sm">
              <div className="flex items-baseline gap-2">
                <span className="font-medium text-indigo-400">{m.author_id.slice(0, 8)}</span>
                <span className="text-[11px] text-zinc-500">#{m.seq}</span>
              </div>
              <p className="text-zinc-200 break-words">{m.content}</p>
            </div>
          ))}
          <div ref={bottomRef} />
        </div>

        <form onSubmit={sendMessage} className="p-3 border-t border-zinc-800/80 flex gap-2">
          <input
            type="text"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder={activeChannel ? `Message #${activeChannel.name}` : "Create or select a channel"}
            disabled={!activeChannel}
            className="flex-1 rounded-lg bg-zinc-900 border border-zinc-800 px-3 py-2 text-sm outline-none focus:border-indigo-500 disabled:opacity-50"
          />
          <button
            type="submit"
            disabled={!activeChannel || !draft.trim()}
            className="rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 px-4 py-2 flex items-center gap-1.5 text-sm font-medium"
          >
            <Send className="w-4 h-4" />
          </button>
        </form>
      </main>
    </div>
  );
}
