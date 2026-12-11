"use client";

import { useEffect, useRef, useState } from "react";
import { Hash, LogIn, LogOut, Maximize2, Menu, Mic, MicOff, Monitor, MonitorOff, Paperclip, PhoneOff, Plus, Send, Settings, UserPlus, Volume2, Wifi, WifiOff, X } from "lucide-react";
import { AudioPresets, Room, RoomEvent, Track, VideoPresets } from "livekit-client";
import { SequenceTracker, startRealtimeSocket } from "./realtime.mjs";

function getApiUrl() {
  if (process.env.NEXT_PUBLIC_API_URL) return process.env.NEXT_PUBLIC_API_URL;
  if (typeof window !== "undefined") return `http://${window.location.hostname}:8000`;
  return "http://localhost:8000";
}

function getWsUrl() {
  if (process.env.NEXT_PUBLIC_WS_URL) return process.env.NEXT_PUBLIC_WS_URL;
  if (typeof window !== "undefined") return `ws://${window.location.hostname}:8000/ws`;
  return "ws://localhost:8000/ws";
}

function resolveLivekitUrl(url: string) {
  if (typeof window !== "undefined" && url.includes("://localhost")) {
    return url.replace("://localhost", `://${window.location.hostname}`);
  }
  return url;
}

type User = { id: string; username: string; display_name: string };
type Guild = { id: string; name: string; owner_id: string };
type Channel = { id: string; guild_id: string; name: string; type: "TEXT" | "VOICE"; next_seq: number };
type Attachment = { id: string; filename: string; content_type: string; size_bytes: number; url: string };
type Message = { id: string; channel_id: string; author_id: string; seq: number; content: string; attachments?: Attachment[]; created_at: string };

const AVATAR_COLORS = ["bg-indigo-600", "bg-emerald-700", "bg-rose-700", "bg-amber-700", "bg-sky-700", "bg-fuchsia-700"];

function avatarColor(id: string) {
  let h = 0;
  for (let i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) >>> 0;
  return AVATAR_COLORS[h % AVATAR_COLORS.length];
}

function formatTime(iso: string) {
  return new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function dayKey(iso: string) {
  return new Date(iso).toDateString();
}

function formatDay(iso: string) {
  return new Date(iso).toLocaleDateString([], { day: "numeric", month: "long", year: "numeric" });
}

/** Consecutive messages from the same author within 5 minutes share one header. */
function isGrouped(prev: Message | undefined, cur: Message) {
  if (!prev || prev.author_id !== cur.author_id) return false;
  return new Date(cur.created_at).getTime() - new Date(prev.created_at).getTime() < 5 * 60 * 1000;
}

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
  const [uploading, setUploading] = useState(false);
  const [wsConnected, setWsConnected] = useState(false);
  const [voiceRoom, setVoiceRoom] = useState<string | null>(null);
  const [micMuted, setMicMuted] = useState(false);
  const [screenSharing, setScreenSharing] = useState(false);
  const [screenQuality, setScreenQuality] = useState<"720p" | "1080p">("720p");
  const [remoteScreenAuthor, setRemoteScreenAuthor] = useState<string | null>(null);
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const [showMicSettings, setShowMicSettings] = useState(false);
  const [mics, setMics] = useState<MediaDeviceInfo[]>([]);
  const [selectedMicId, setSelectedMicId] = useState("");
  const [noiseSuppression, setNoiseSuppression] = useState(true);
  const [echoCancellation, setEchoCancellation] = useState(true);
  const [micLevel, setMicLevel] = useState(0);
  const [inviteCode, setInviteCode] = useState<string | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const [voiceChannelId, setVoiceChannelId] = useState<string | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const roomRef = useRef<Room | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const audioContainerRef = useRef<HTMLDivElement | null>(null);
  const videoContainerRef = useRef<HTMLDivElement | null>(null);
  const meterStopRef = useRef<(() => void) | null>(null);
  const activeChannelRef = useRef<string | null>(null);
  const sequenceTrackersRef = useRef(new Map<string, SequenceTracker>());
  const syncTasksRef = useRef(new Map<string, Promise<void>>());
  const syncAgainRef = useRef(new Set<string>());
  const syncChannelMessagesRef = useRef<
    ((channelId: string, resetCursor?: boolean, rerunIfBusy?: boolean) => Promise<void>) | null
  >(null);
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

  async function refreshSession(): Promise<string | null> {
    const refreshToken = localStorage.getItem("qazcord_refresh");
    if (!refreshToken) return null;
    try {
      const res = await fetch(`${getApiUrl()}/api/v1/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
      if (!res.ok) return null;
      const data: { access_token: string; refresh_token?: string; user: User } = await res.json();
      setToken(data.access_token);
      setUser(data.user);
      localStorage.setItem("qazcord_token", data.access_token);
      if (data.refresh_token) localStorage.setItem("qazcord_refresh", data.refresh_token);
      localStorage.setItem("qazcord_user", JSON.stringify(data.user));
      return data.access_token;
    } catch {
      return null;
    }
  }

  async function apiFetch<T>(path: string, init?: RequestInit, authToken = token, retry = true): Promise<T> {
    const res = await fetch(`${getApiUrl()}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
        ...(init?.headers ?? {}),
      },
    });
    if (res.status === 401 && authToken && retry && !path.startsWith("/api/v1/auth/")) {
      const newToken = await refreshSession();
      if (newToken) return apiFetch<T>(path, init, newToken, false);
      logout();
      throw new Error("Session expired");
    }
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

  function mergeChannelMessages(channelId: string, incoming: Message[]) {
    if (activeChannelRef.current !== channelId) return;
    setMessages((previous) => {
      const byId = new Map(
        previous
          .filter((message) => message.channel_id === channelId)
          .map((message) => [message.id, message]),
      );
      for (const message of incoming) byId.set(message.id, message);
      return [...byId.values()].sort((a, b) => a.seq - b.seq);
    });
  }

  function getSequenceTracker(channelId: string) {
    let tracker = sequenceTrackersRef.current.get(channelId);
    if (!tracker) {
      tracker = new SequenceTracker();
      sequenceTrackersRef.current.set(channelId, tracker);
    }
    return tracker;
  }

  function syncChannelMessages(channelId: string, resetCursor = false, rerunIfBusy = false): Promise<void> {
    const existingTask = syncTasksRef.current.get(channelId);
    if (existingTask) {
      if (rerunIfBusy) syncAgainRef.current.add(channelId);
      return existingTask;
    }

    const tracker = getSequenceTracker(channelId);
    if (resetCursor) {
      tracker.reset();
    }

    const task = (async () => {
      if (tracker.lastSeq === null) {
        const latest = await apiFetch<Message[]>(`/api/v1/channels/${channelId}/messages?limit=50`);
        if (activeChannelRef.current !== channelId) return;
        mergeChannelMessages(channelId, latest);
        tracker.seed(latest);
      }

      while (activeChannelRef.current === channelId) {
        const cursor = tracker.lastSeq ?? 0;

        const missed = await apiFetch<Message[]>(
          `/api/v1/channels/${channelId}/messages?after_seq=${cursor}&limit=100`,
        );
        if (activeChannelRef.current !== channelId) return;
        if (missed.length === 0) break;

        mergeChannelMessages(channelId, missed);
        const nextCursor = tracker.reconcile(missed);
        if (nextCursor === cursor) break;
        if (missed.length < 100 && !tracker.hasGap) break;
      }
    })()
      .catch(() => {})
      .finally(() => {
        if (syncTasksRef.current.get(channelId) === task) {
          syncTasksRef.current.delete(channelId);
          if (syncAgainRef.current.delete(channelId) && activeChannelRef.current === channelId) {
            void syncChannelMessages(channelId);
          }
        }
      });

    syncTasksRef.current.set(channelId, task);
    return task;
  }
  syncChannelMessagesRef.current = syncChannelMessages;

  async function handleAuth(e: React.FormEvent) {
    e.preventDefault();
    setAuthError(null);
    try {
      const endpoint = authMode === "register" ? "/api/v1/auth/register" : "/api/v1/auth/login";
      const body =
        authMode === "register"
          ? { email, username, display_name: username, password }
          : { email, password };
      const data = await apiFetch<{ access_token: string; refresh_token?: string; user: User }>(endpoint, {
        method: "POST",
        body: JSON.stringify(body),
      });
      setToken(data.access_token);
      setUser(data.user);
      localStorage.setItem("qazcord_token", data.access_token);
      if (data.refresh_token) localStorage.setItem("qazcord_refresh", data.refresh_token);
      localStorage.setItem("qazcord_user", JSON.stringify(data.user));
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Auth failed");
    }
  }

  useEffect(() => {
    if (!token) return;
    apiFetch<Guild[]>("/api/v1/guilds")
      .then((list) => {
        setGuilds(list);
        if (list.length > 0) setActiveGuildId(list[0].id);
      })
      .catch(() => {});

    const stop = startRealtimeSocket({
      url: getWsUrl(),
      token,
      onSocketChange: (socket: WebSocket | null) => {
        wsRef.current = socket;
      },
      onConnectionChange: (connected) => {
        setWsConnected(connected);
      },
      onReady: () => {
        const channelId = activeChannelRef.current;
        if (channelId) void syncChannelMessagesRef.current?.(channelId, false, true);
      },
      onFrame: (frame: { op?: string; channel_id?: string; data?: Message }) => {
        if (frame.op === "RESYNC_REQUIRED") {
          const channelId = activeChannelRef.current;
          if (channelId) void syncChannelMessagesRef.current?.(channelId, false, true);
        }
        if (frame.op === "MESSAGE_CREATE" && frame.channel_id && frame.data) {
          const channelId = frame.channel_id;
          if (channelId !== activeChannelRef.current) return;
          mergeChannelMessages(channelId, [frame.data]);
          const result = getSequenceTracker(channelId).observe(frame.data);
          if (result === "gap" || result === "uninitialized") {
            void syncChannelMessagesRef.current?.(channelId, false, true);
          }
        }
      },
    });
    return () => {
      stop();
    };
  }, [token]);

  useEffect(() => {
    if (!token || !activeGuildId) return;
    apiFetch<Channel[]>(`/api/v1/guilds/${activeGuildId}/channels`)
      .then((list) => {
        setChannels(list);
        const firstText = list.find((c) => c.type === "TEXT");
        setActiveChannelId(firstText?.id ?? null);
      })
      .catch(() => {});
  }, [token, activeGuildId]);

  useEffect(() => {
    if (!token || !activeChannelId) return;
    void syncChannelMessagesRef.current?.(activeChannelId, true);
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
    void leaveVoice();
    wsRef.current?.close();
    wsRef.current = null;
    setWsConnected(false);
    localStorage.removeItem("qazcord_token");
    localStorage.removeItem("qazcord_refresh");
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
      room.on(RoomEvent.TrackSubscribed, (track, _pub, participant) => {
        if (track.kind === Track.Kind.Audio && audioContainerRef.current) {
          const el = track.attach();
          audioContainerRef.current.appendChild(el);
        }
        if (track.kind === Track.Kind.Video && videoContainerRef.current) {
          videoContainerRef.current.innerHTML = "";
          const el = track.attach();
          el.className = "w-full max-h-80 rounded-lg bg-black object-contain";
          videoContainerRef.current.appendChild(el);
          setRemoteScreenAuthor(participant.name || participant.identity);
        }
      });
      room.on(RoomEvent.TrackUnsubscribed, (track) => {
        track.detach().forEach((el) => el.remove());
        if (track.kind === Track.Kind.Video) setRemoteScreenAuthor(null);
      });
      room.on(RoomEvent.LocalTrackUnpublished, (pub) => {
        if (pub.source === Track.Source.ScreenShare) setScreenSharing(false);
      });
      await room.connect(resolveLivekitUrl(res.livekit_url), res.token);
      await room.localParticipant.setMicrophoneEnabled(true);
      roomRef.current = room;
      setMicMuted(false);
      setScreenSharing(false);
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

  async function toggleScreenShare() {
    const room = roomRef.current;
    if (!room) return;
    const next = !screenSharing;
    try {
      if (!next) {
        await room.localParticipant.setScreenShareEnabled(false);
        setScreenSharing(false);
        return;
      }
      const is1080 = screenQuality === "1080p";
      await room.localParticipant.setScreenShareEnabled(
        true,
        {
          audio: true,
          resolution: is1080 ? { width: 1920, height: 1080, frameRate: 30 } : { width: 1280, height: 720, frameRate: 24 },
          contentHint: "detail",
        },
        {
          simulcast: true,
          videoEncoding: is1080 ? { maxBitrate: 2_800_000, maxFramerate: 30 } : { maxBitrate: 1_200_000, maxFramerate: 24 },
          screenShareEncoding: is1080 ? VideoPresets.h1080.encoding : VideoPresets.h720.encoding,
          degradationPreference: is1080 ? "maintain-resolution" : "maintain-framerate",
        }
      );
      setScreenSharing(true);
    } catch (err) {
      setVoiceError(err instanceof Error ? err.message : "Screen share cancelled");
      setScreenSharing(false);
    }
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
    if (videoContainerRef.current) {
      videoContainerRef.current.innerHTML = "";
    }
    setVoiceRoom(null);
    setMicMuted(false);
    setScreenSharing(false);
    setRemoteScreenAuthor(null);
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

  async function uploadAndSendFile(file: File) {
    if (!activeChannelId || uploading) return;
    setUploading(true);
    try {
      const presign = await apiFetch<{ attachment_id: string; upload_url: string }>("/api/v1/uploads/presign", {
        method: "POST",
        body: JSON.stringify({
          channel_id: activeChannelId,
          filename: file.name || "image.png",
          content_type: file.type || "image/png",
          size_bytes: file.size,
        }),
      });
      const putRes = await fetch(presign.upload_url, {
        method: "PUT",
        headers: { "Content-Type": file.type || "image/png" },
        body: file,
      });
      if (!putRes.ok) throw new Error("Upload to S3 failed");
      const content = draft.trim();
      setDraft("");
      const msg = await apiFetch<Message>(`/api/v1/channels/${activeChannelId}/messages`, {
        method: "POST",
        body: JSON.stringify({
          client_nonce: crypto.randomUUID(),
          content,
          attachment_ids: [presign.attachment_id],
        }),
      });
      setMessages((prev) => (prev.some((m) => m.id === msg.id) ? prev : [...prev, msg]));
    } catch (err) {
      window.alert(err instanceof Error ? err.message : "Failed to upload file");
    } finally {
      setUploading(false);
    }
  }

  if (!token || !user) {
    return (
      <main className="min-h-dvh flex items-center justify-center bg-zinc-950 p-4">
        <form onSubmit={handleAuth} className="w-full max-w-sm rounded-xl border border-zinc-800 bg-zinc-900 p-6 space-y-4">
          <h1 className="text-xl font-semibold">QazCord</h1>
          <p className="text-xs text-zinc-400">Lightweight, always-available community & voice hub</p>
          {authError && <div role="alert" className="rounded bg-red-950/60 border border-red-800 px-3 py-2 text-xs text-red-200">{authError}</div>}
          <input
            type="email"
            required
            placeholder="Email"
            aria-label="Email"
            autoComplete="email"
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
              aria-label="Username"
              autoComplete="username"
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
            aria-label="Password"
            autoComplete={authMode === "register" ? "new-password" : "current-password"}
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
  const textChannels = channels.filter((c) => c.type === "TEXT");
  const voiceChannels = channels.filter((c) => c.type === "VOICE");
  const voiceChannelName = channels.find((c) => c.id === voiceChannelId)?.name ?? "Voice";

  function authorName(authorId: string) {
    return authorId === user?.id ? user.display_name || user.username : authorId.slice(0, 8);
  }

  function selectTextChannel(id: string) {
    setActiveChannelId(id);
    setMenuOpen(false);
  }

  const focusRing = "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-400";

  return (
    <div className="h-dvh flex bg-zinc-950 text-zinc-100 overflow-hidden">
      {menuOpen && (
        <button
          aria-label="Close menu"
          onClick={() => setMenuOpen(false)}
          className="fixed inset-0 z-30 bg-black/60 md:hidden"
        />
      )}

      {/* Columns 1 + 2: off-canvas drawer on mobile, static on md+ */}
      <div
        className={`fixed inset-y-0 left-0 z-40 flex w-[19rem] max-w-[90vw] transition-transform duration-150 motion-reduce:transition-none md:static md:z-auto md:w-auto md:max-w-none md:translate-x-0 ${
          menuOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        {/* Column 1: Guild Rail (lowest layer, darkest) */}
        <nav aria-label="Servers" className="w-16 shrink-0 bg-zinc-950 border-r border-zinc-800 flex flex-col items-center py-3 gap-2 overflow-y-auto">
          {guilds.map((g) => (
            <button
              key={g.id}
              onClick={() => setActiveGuildId(g.id)}
              title={g.name}
              aria-label={g.name}
              aria-current={g.id === activeGuildId ? "true" : undefined}
              className={`relative w-11 h-11 shrink-0 flex items-center justify-center text-sm font-semibold transition-colors ${focusRing} ${
                g.id === activeGuildId
                  ? "rounded-xl bg-indigo-600 text-white"
                  : "rounded-2xl bg-zinc-800 text-zinc-300 hover:bg-zinc-700 hover:rounded-xl"
              }`}
            >
              {g.id === activeGuildId && <span className="absolute -left-3 h-6 w-1 rounded-r bg-white" aria-hidden="true" />}
              {g.name.slice(0, 2).toUpperCase()}
            </button>
          ))}
          <div className="w-8 border-t border-zinc-800 my-1" aria-hidden="true" />
          <button
            onClick={createGuild}
            title="Create Server"
            aria-label="Create Server"
            className={`w-11 h-11 shrink-0 rounded-2xl bg-zinc-900 border border-zinc-800 hover:border-emerald-600 text-emerald-400 flex items-center justify-center ${focusRing}`}
          >
            <Plus className="w-5 h-5" />
          </button>
          <button
            onClick={joinByInvite}
            title="Join by Invite Code"
            aria-label="Join by Invite Code"
            className={`w-11 h-11 shrink-0 rounded-2xl bg-zinc-900 border border-zinc-800 hover:border-indigo-500 text-indigo-400 flex items-center justify-center ${focusRing}`}
          >
            <LogIn className="w-5 h-5" />
          </button>
        </nav>

        {/* Column 2: Channels & Voice Bar (mid layer) */}
        <aside className="w-60 shrink-0 bg-zinc-900 border-r border-zinc-800 flex flex-col">
          <div className="h-12 px-4 border-b border-zinc-800 flex items-center justify-between gap-2">
            <span className="font-semibold text-sm truncate">{activeGuild?.name ?? "No Server"}</span>
            <div className="flex items-center gap-1 shrink-0">
              {activeGuild && (
                <>
                  <button
                    onClick={createInvite}
                    title="Create Invite"
                    aria-label="Create Invite"
                    className={`p-1.5 rounded text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 ${focusRing}`}
                  >
                    <UserPlus className="w-4 h-4" />
                  </button>
                </>
              )}
              <button
                onClick={() => setMenuOpen(false)}
                aria-label="Close menu"
                className={`p-1.5 rounded text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 md:hidden ${focusRing}`}
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>
          {inviteCode && (
            <div className="mx-3 mt-2 rounded bg-indigo-950/60 border border-indigo-700/60 px-2.5 py-1.5 text-xs">
              Invite code: <span className="font-mono font-semibold select-all">{inviteCode}</span>
            </div>
          )}

          <div className="flex-1 overflow-y-auto px-2 py-3 space-y-4">
            <section aria-label="Text channels">
              <div className="flex items-center justify-between px-2 pb-1">
                <h2 className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400">Text Channels</h2>
                {activeGuild && (
                  <button
                    onClick={createChannel}
                    title="Create Channel"
                    aria-label="Create Channel"
                    className={`p-0.5 rounded text-zinc-400 hover:text-zinc-100 ${focusRing}`}
                  >
                    <Plus className="w-4 h-4" />
                  </button>
                )}
              </div>
              <div className="space-y-0.5">
                {textChannels.map((ch) => (
                  <button
                    key={ch.id}
                    onClick={() => selectTextChannel(ch.id)}
                    aria-current={ch.id === activeChannelId ? "page" : undefined}
                    className={`w-full flex items-center gap-2 px-2.5 py-1.5 rounded-md text-sm text-left ${focusRing} ${
                      ch.id === activeChannelId
                        ? "bg-zinc-800 text-white font-medium"
                        : "text-zinc-400 hover:bg-zinc-800/60 hover:text-zinc-100"
                    }`}
                  >
                    <Hash className="w-4 h-4 shrink-0" />
                    <span className="truncate">{ch.name}</span>
                  </button>
                ))}
                {textChannels.length === 0 && <p className="px-2.5 py-1 text-xs text-zinc-400">No text channels yet</p>}
              </div>
            </section>

            {voiceChannels.length > 0 && (
              <section aria-label="Voice channels">
                <h2 className="px-2 pb-1 text-[11px] font-semibold uppercase tracking-wider text-zinc-400">Voice Channels</h2>
                <div className="space-y-0.5">
                  {voiceChannels.map((ch) => {
                    const joined = Boolean(voiceRoom) && voiceChannelId === ch.id;
                    return (
                      <button
                        key={ch.id}
                        onClick={() => {
                          setVoiceChannelId(ch.id);
                          joinVoice(ch.id);
                        }}
                        aria-pressed={joined}
                        className={`w-full flex items-center gap-2 px-2.5 py-1.5 rounded-md text-sm text-left ${focusRing} ${
                          joined
                            ? "bg-emerald-950/50 text-emerald-300 font-medium"
                            : "text-zinc-400 hover:bg-zinc-800/60 hover:text-zinc-100"
                        }`}
                      >
                        <Volume2 className={`w-4 h-4 shrink-0 ${joined ? "text-emerald-400" : ""}`} />
                        <span className="truncate">{ch.name}</span>
                      </button>
                    );
                  })}
                </div>
              </section>
            )}
          </div>

          {/* Sticky Voice & Account Footer */}
          <div className="border-t border-zinc-800 bg-zinc-950">
            <div ref={audioContainerRef} className="hidden" />
            {voiceError && (
              <div role="alert" className="mx-2 mt-2 text-[11px] text-red-200 bg-red-950/60 border border-red-900 px-2 py-1 rounded break-words">
                {voiceError}
              </div>
            )}
            {showMicSettings && (
              <div className="m-2 rounded-lg border border-zinc-800 bg-zinc-900 p-2.5 space-y-2 text-xs">
                <div className="font-medium text-zinc-200">Mic Settings</div>
                <select
                  value={selectedMicId}
                  onChange={(e) => switchMic(e.target.value)}
                  aria-label="Microphone"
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
                  <input type="checkbox" checked={noiseSuppression} onChange={(e) => setNoiseSuppression(e.target.checked)} />
                </label>
                <label className="flex items-center justify-between text-[11px] text-zinc-300">
                  <span>Echo Cancellation</span>
                  <input type="checkbox" checked={echoCancellation} onChange={(e) => setEchoCancellation(e.target.checked)} />
                </label>
                <div className="flex items-center justify-between text-[11px] text-zinc-300">
                  <span>Screen Share</span>
                  <div className="flex rounded border border-zinc-800 bg-zinc-950 p-0.5">
                    {(["720p", "1080p"] as const).map((q) => (
                      <button
                        key={q}
                        type="button"
                        onClick={() => setScreenQuality(q)}
                        className={`px-1.5 py-0.5 rounded text-[10px] font-medium ${
                          screenQuality === q ? "bg-indigo-600 text-white" : "text-zinc-400 hover:text-zinc-200"
                        }`}
                      >
                        {q}
                      </button>
                    ))}
                  </div>
                </div>
                <div className="space-y-1">
                  <div className="text-[10px] text-zinc-400">Input Level</div>
                  <div className="h-1.5 w-full rounded bg-zinc-950 overflow-hidden">
                    <div className="h-full bg-emerald-500 transition-all duration-75" style={{ width: `${micMuted ? 0 : micLevel}%` }} />
                  </div>
                </div>
              </div>
            )}
            {voiceRoom && (
              <div className="m-2 rounded-lg border border-emerald-900/70 bg-emerald-950/40 px-2.5 py-2">
                <div className="flex items-center gap-2">
                  <span className="relative flex h-2 w-2 shrink-0" aria-hidden="true">
                    <span className="absolute inline-flex h-full w-full rounded-full bg-emerald-400" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="text-xs font-semibold text-emerald-300">Voice Connected</div>
                    <div className="text-[11px] text-zinc-400 truncate">{voiceChannelName}</div>
                  </div>
                  <button
                    onClick={toggleScreenShare}
                    title={screenSharing ? "Stop Screen Share" : `Share Screen (${screenQuality})`}
                    aria-label={screenSharing ? "Stop screen share" : "Share screen"}
                    aria-pressed={screenSharing}
                    className={`p-1.5 rounded ${focusRing} ${
                      screenSharing ? "bg-indigo-600 text-white" : "text-zinc-300 hover:bg-emerald-900/50"
                    }`}
                  >
                    {screenSharing ? <MonitorOff className="w-4 h-4" /> : <Monitor className="w-4 h-4" />}
                  </button>
                  <button
                    onClick={toggleMute}
                    title={micMuted ? "Unmute" : "Mute"}
                    aria-label={micMuted ? "Unmute microphone" : "Mute microphone"}
                    aria-pressed={micMuted}
                    className={`p-1.5 rounded ${focusRing} ${
                      micMuted ? "bg-red-950/70 text-red-300 hover:bg-red-900/70" : "text-emerald-300 hover:bg-emerald-900/50"
                    }`}
                  >
                    {micMuted ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
                  </button>
                  <button
                    onClick={leaveVoice}
                    title="Disconnect"
                    aria-label="Disconnect from voice"
                    className={`p-1.5 rounded text-zinc-300 hover:bg-red-950/70 hover:text-red-300 ${focusRing}`}
                  >
                    <PhoneOff className="w-4 h-4" />
                  </button>
                </div>
                <div className="mt-2 h-1 w-full rounded bg-zinc-950 overflow-hidden" aria-hidden="true">
                  <div className="h-full bg-emerald-500" style={{ width: `${micMuted ? 0 : micLevel}%` }} />
                </div>
              </div>
            )}
            <div className="flex items-center gap-2 px-3 py-2.5">
              <div className="w-8 h-8 shrink-0 rounded-full bg-indigo-700 flex items-center justify-center text-xs font-semibold" aria-hidden="true">
                {user.username.slice(0, 2).toUpperCase()}
              </div>
              <span className="flex-1 min-w-0 truncate text-sm font-medium">{user.username}</span>
              <button
                onClick={() => {
                  loadMics();
                  setShowMicSettings((v) => !v);
                }}
                title="Mic Settings"
                aria-label="Mic Settings"
                aria-expanded={showMicSettings}
                className={`p-1.5 rounded text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 ${focusRing}`}
              >
                <Settings className="w-4 h-4" />
              </button>
              <button
                onClick={logout}
                title="Logout"
                aria-label="Logout"
                className={`p-1.5 rounded text-zinc-400 hover:text-red-400 hover:bg-zinc-800 ${focusRing}`}
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          </div>
        </aside>
      </div>

      {/* Column 3: Main Chat Stage (brightest reading surface) */}
      <main className="flex-1 flex flex-col min-w-0 bg-zinc-950">
        <header className="h-12 shrink-0 px-3 md:px-4 border-b border-zinc-800 flex items-center gap-2">
          <button
            onClick={() => setMenuOpen(true)}
            aria-label="Open menu"
            className={`p-1.5 -ml-1 rounded text-zinc-300 hover:bg-zinc-800 md:hidden ${focusRing}`}
          >
            <Menu className="w-5 h-5" />
          </button>
          <Hash className="w-4 h-4 text-zinc-400 shrink-0" aria-hidden="true" />
          <h1 className="font-semibold text-sm truncate">{activeChannel?.name ?? "Select a channel"}</h1>
          <div className="ml-auto flex items-center gap-2 shrink-0">
            {voiceRoom && (
              <div className="md:hidden flex items-center gap-1 rounded-full border border-emerald-900/70 bg-emerald-950/50 pl-2.5 pr-1 py-0.5 text-[11px] text-emerald-300">
                <span>Voice</span>
                <button
                  onClick={toggleMute}
                  aria-label={micMuted ? "Unmute microphone" : "Mute microphone"}
                  className={`p-1 rounded-full ${focusRing} ${micMuted ? "text-red-300" : "text-emerald-300"}`}
                >
                  {micMuted ? <MicOff className="w-3.5 h-3.5" /> : <Mic className="w-3.5 h-3.5" />}
                </button>
                <button onClick={leaveVoice} aria-label="Disconnect from voice" className={`p-1 rounded-full text-zinc-300 ${focusRing}`}>
                  <PhoneOff className="w-3.5 h-3.5" />
                </button>
              </div>
            )}
            <div
              role="status"
              aria-live="polite"
              className={`flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
                wsConnected
                  ? "border-emerald-900/70 bg-emerald-950/40 text-emerald-300"
                  : "border-amber-900/70 bg-amber-950/40 text-amber-300"
              }`}
            >
              {wsConnected ? <Wifi className="w-3 h-3" aria-hidden="true" /> : <WifiOff className="w-3 h-3" aria-hidden="true" />}
              <span>{wsConnected ? "Connected" : "Offline"}</span>
            </div>
          </div>
        </header>

        <div className={remoteScreenAuthor ? "shrink-0 border-b border-zinc-800 bg-zinc-950 p-3" : "hidden"}>
          <div className="mx-auto w-full max-w-3xl space-y-1.5">
            <div className="flex items-center justify-between text-xs text-zinc-300">
              <span>Live Stream — <strong className="text-emerald-400">{remoteScreenAuthor}</strong></span>
              <button
                type="button"
                onClick={() => videoContainerRef.current?.querySelector("video")?.requestFullscreen()}
                className={`inline-flex items-center gap-1 rounded px-2 py-0.5 text-[11px] bg-zinc-900 border border-zinc-700 hover:bg-zinc-800 ${focusRing}`}
              >
                <Maximize2 className="w-3 h-3" />
                Fullscreen
              </button>
            </div>
            <div ref={videoContainerRef} className="w-full" />
          </div>
        </div>

        <div role="log" aria-live="polite" aria-label="Messages" className="flex-1 overflow-y-auto py-4">
          <div className="mx-auto w-full max-w-3xl px-3 md:px-4">
            {messages.length === 0 && (
              <div className="py-16 text-center text-sm text-zinc-400">
                {activeChannel ? `This is the start of #${activeChannel.name}. Say hello!` : "Create or select a channel to start chatting."}
              </div>
            )}
            {messages.map((m, i) => {
              const prev = messages[i - 1];
              const grouped = isGrouped(prev, m);
              const newDay = !prev || dayKey(prev.created_at) !== dayKey(m.created_at);
              const name = authorName(m.author_id);
              return (
                <div key={m.id}>
                  {newDay && (
                    <div className="flex items-center gap-3 my-4 text-[11px] text-zinc-400" role="separator">
                      <div className="flex-1 border-t border-zinc-800" />
                      <span>{formatDay(m.created_at)}</span>
                      <div className="flex-1 border-t border-zinc-800" />
                    </div>
                  )}
                  <div className={`group flex gap-3 rounded px-2 -mx-2 hover:bg-zinc-900/60 ${grouped && !newDay ? "py-0.5" : "pt-2 pb-0.5"}`}>
                    {grouped && !newDay ? (
                      <div className="w-9 shrink-0 pt-0.5 text-right text-[10px] leading-5 text-transparent group-hover:text-zinc-400" aria-hidden="true">
                        {formatTime(m.created_at)}
                      </div>
                    ) : (
                      <div
                        className={`w-9 h-9 shrink-0 rounded-full flex items-center justify-center text-xs font-semibold text-white ${avatarColor(m.author_id)}`}
                        aria-hidden="true"
                      >
                        {name.slice(0, 2).toUpperCase()}
                      </div>
                    )}
                    <div className="min-w-0 flex-1">
                      {!(grouped && !newDay) && (
                        <div className="flex items-baseline gap-2">
                          <span className="text-sm font-semibold text-zinc-100">{name}</span>
                          <time dateTime={m.created_at} className="text-[11px] text-zinc-400">
                            {formatTime(m.created_at)}
                          </time>
                        </div>
                      )}
                      {m.content && <p className="text-sm leading-6 text-zinc-200 whitespace-pre-wrap break-words">{m.content}</p>}
                      {m.attachments && m.attachments.length > 0 && (
                        <div className="mt-1.5 flex flex-wrap gap-2">
                          {m.attachments.map((att) =>
                            att.content_type.startsWith("image/") ? (
                              <a key={att.id} href={att.url} target="_blank" rel="noreferrer" className="block">
                                <img
                                  src={att.url}
                                  alt={att.filename}
                                  loading="lazy"
                                  className="max-h-72 max-w-full rounded-lg border border-zinc-800 object-contain bg-zinc-900"
                                />
                              </a>
                            ) : (
                              <a
                                key={att.id}
                                href={att.url}
                                target="_blank"
                                rel="noreferrer"
                                className="inline-flex items-center gap-1.5 rounded-md border border-zinc-700 bg-zinc-900 px-2.5 py-1 text-xs text-indigo-300 hover:bg-zinc-800"
                              >
                                <Paperclip className="w-3.5 h-3.5" />
                                <span className="truncate max-w-xs">{att.filename}</span>
                              </a>
                            )
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              );
            })}
            <div ref={bottomRef} />
          </div>
        </div>

        <form onSubmit={sendMessage} className="shrink-0 px-3 md:px-4 pb-3 pt-2">
          <div className="mx-auto w-full max-w-3xl flex gap-2">
            <input
              ref={fileInputRef}
              type="file"
              accept="image/png,image/jpeg,image/webp,image/gif,application/pdf,text/plain"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                e.target.value = "";
                if (file) uploadAndSendFile(file);
              }}
            />
            <button
              type="button"
              disabled={!activeChannel || uploading}
              onClick={() => fileInputRef.current?.click()}
              title="Upload image or file"
              aria-label="Upload image or file"
              className={`rounded-lg border border-zinc-700 bg-zinc-900 hover:bg-zinc-800 disabled:opacity-40 px-3 py-2 flex items-center text-zinc-300 ${focusRing}`}
            >
              <Paperclip className="w-4 h-4" />
            </button>
            <input
              type="text"
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onPaste={(e) => {
                const file = Array.from(e.clipboardData.files).find((f) => f.type.startsWith("image/"));
                if (file) {
                  e.preventDefault();
                  uploadAndSendFile(file);
                }
              }}
              placeholder={uploading ? "Uploading..." : activeChannel ? `Message #${activeChannel.name}` : "Create or select a channel"}
              aria-label="Message"
              disabled={!activeChannel}
              className="flex-1 min-w-0 rounded-lg bg-zinc-900 border border-zinc-700 px-3 py-2.5 text-sm outline-none placeholder:text-zinc-500 focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 disabled:opacity-50"
            />
            <button
              type="submit"
              disabled={!activeChannel || !draft.trim()}
              aria-label="Send message"
              className={`rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 px-4 py-2 flex items-center gap-1.5 text-sm font-medium ${focusRing}`}
            >
              <Send className="w-4 h-4" />
            </button>
          </div>
        </form>
      </main>
    </div>
  );
}
