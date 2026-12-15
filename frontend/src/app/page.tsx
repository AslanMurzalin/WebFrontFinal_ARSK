"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";

import {
  apiRequest,
  type ApiMethod,
  type ApiPath,
  type ApiRequestOptions,
  type AuthResponse,
  type Channel,
  type Guild,
  type User,
} from "../api/client";
import { AuthForm } from "../components/AuthForm";
import { ChannelSidebar } from "../components/ChannelSidebar";
import { ChatStage } from "../components/ChatStage";
import { GuildRail } from "../components/GuildRail";
import { useRealtimeMessages } from "../hooks/useRealtimeMessages";
import { useVoiceRoom } from "../hooks/useVoiceRoom";
import { getApiUrl } from "./urls.mjs";

const FOCUS_RING = "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-400";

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
  const [draft, setDraft] = useState("");
  const [uploading, setUploading] = useState(false);
  const [inviteCode, setInviteCode] = useState<string | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const savedToken = localStorage.getItem("qazcord_token");
    const savedUser = localStorage.getItem("qazcord_user");
    if (savedToken && savedUser) {
      queueMicrotask(() => {
        try {
          const parsed = JSON.parse(savedUser) as User;
          setToken(savedToken);
          setUser(parsed);
        } catch {
          localStorage.removeItem("qazcord_token");
          localStorage.removeItem("qazcord_user");
        }
      });
    }
  }, []);

  const refreshSession = useCallback(async (): Promise<string | null> => {
    try {
      const res = await fetch(`${getApiUrl()}/api/v1/auth/refresh`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
      });
      if (!res.ok) return null;
      const data: AuthResponse = await res.json();
      setToken(data.access_token);
      setUser(data.user);
      localStorage.setItem("qazcord_token", data.access_token);
      localStorage.setItem("qazcord_user", JSON.stringify(data.user));
      return data.access_token;
    } catch {
      return null;
    }
  }, []);

  const voice = useVoiceRoom(
    useCallback(
      (channelId: string) =>
        apiRequest("/channels/{channel_id}/voice/token", "post", {
          token,
          onRefreshSession: refreshSession,
          pathParams: { channel_id: channelId },
        }),
      [token, refreshSession],
    ),
  );

  const fetchMessages = useCallback(
    (channelId: string, query: { limit?: number; after_seq?: number }) =>
      apiRequest("/channels/{channel_id}/messages", "get", {
        token,
        onRefreshSession: refreshSession,
        pathParams: { channel_id: channelId },
        query,
      }),
    [token, refreshSession],
  );

  const { messages, wsConnected, appendMessage, resetRealtime } = useRealtimeMessages(
    token,
    activeChannelId,
    fetchMessages,
  );
  const leaveVoice = voice.leaveVoice;
  const logout = useCallback(() => {
    void leaveVoice();
    if (token) {
      void fetch(`${getApiUrl()}/api/v1/auth/logout`, {
        method: "POST",
        credentials: "include",
        headers: { Authorization: `Bearer ${token}` },
      });
    }
    resetRealtime();
    localStorage.removeItem("qazcord_token");
    localStorage.removeItem("qazcord_user");
    setToken(null);
    setUser(null);
    setGuilds([]);
    setChannels([]);
  }, [token, leaveVoice, resetRealtime]);

  function callApi<P extends ApiPath, M extends ApiMethod<P>>(
    path: P,
    method: M,
    options: Omit<ApiRequestOptions<P, M>, "token" | "onRefreshSession" | "onUnauthorized">,
  ) {
    return apiRequest(path, method, {
      ...(options as ApiRequestOptions<P, M>),
      token,
      onRefreshSession: refreshSession,
      onUnauthorized: logout,
    } as ApiRequestOptions<P, M>);
  }

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    if (!token) return;
    apiRequest("/guilds", "get", {
      token,
      onRefreshSession: refreshSession,
      onUnauthorized: logout,
    })
      .then((list) => {
        setGuilds(list);
        if (list.length > 0) setActiveGuildId(list[0].id);
      })
      .catch(() => {});
  }, [token, refreshSession, logout]);

  useEffect(() => {
    if (!token || !activeGuildId) return;
    apiRequest("/guilds/{guild_id}/channels", "get", {
      token,
      onRefreshSession: refreshSession,
      onUnauthorized: logout,
      pathParams: { guild_id: activeGuildId },
    })
      .then((list) => {
        setChannels(list);
        const firstText = list.find((c) => c.type === "TEXT");
        setActiveChannelId(firstText?.id ?? null);
      })
      .catch(() => {});
  }, [token, activeGuildId, refreshSession, logout]);

  async function handleAuth(e: React.FormEvent) {
    e.preventDefault();
    setAuthError(null);
    try {
      const data =
        authMode === "register"
          ? await apiRequest("/auth/register", "post", {
              body: { email, username, display_name: username, password },
            })
          : await apiRequest("/auth/login", "post", {
              body: { email, password },
            });
      setToken(data.access_token);
      setUser(data.user);
      localStorage.setItem("qazcord_token", data.access_token);
      localStorage.setItem("qazcord_user", JSON.stringify(data.user));
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Auth failed");
    }
  }

  async function createGuild() {
    const name = window.prompt("Server name:");
    if (!name) return;
    const g = await callApi("/guilds", "post", { body: { name } });
    setGuilds((prev) => [...prev, g]);
    setActiveGuildId(g.id);
  }

  async function joinByInvite() {
    const code = window.prompt("Enter invite code:");
    if (!code) return;
    try {
      const g = await callApi("/invites/{code}/join", "post", {
        pathParams: { code: code.trim() },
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
    const ch = await callApi("/guilds/{guild_id}/channels", "post", {
      pathParams: { guild_id: activeGuildId },
      body: { name: name.trim(), type: "TEXT" },
    });
    setChannels((prev) => [...prev, ch]);
    setActiveChannelId(ch.id);
  }

  async function createInvite() {
    if (!activeGuildId) return;
    const inv = await callApi("/guilds/{guild_id}/invites", "post", {
      pathParams: { guild_id: activeGuildId },
      body: {},
    });
    setInviteCode(inv.code);
  }

  async function sendMessage(e: React.FormEvent) {
    e.preventDefault();
    if (!activeChannelId || !draft.trim()) return;
    const content = draft.trim();
    setDraft("");
    const msg = await callApi("/channels/{channel_id}/messages", "post", {
      pathParams: { channel_id: activeChannelId },
      body: { client_nonce: crypto.randomUUID(), content },
    });
    appendMessage(msg);
  }

  async function uploadAndSendFile(file: File) {
    if (!activeChannelId || uploading) return;
    setUploading(true);
    try {
      const presign = await callApi("/uploads/presign", "post", {
        body: {
          channel_id: activeChannelId,
          filename: file.name || "image.png",
          content_type: file.type || "image/png",
          size_bytes: file.size,
        },
      });
      const putRes = await fetch(presign.upload_url, {
        method: "PUT",
        headers: { "Content-Type": file.type || "image/png" },
        body: file,
      });
      if (!putRes.ok) throw new Error("Upload to S3 failed");
      const content = draft.trim();
      setDraft("");
      const msg = await callApi("/channels/{channel_id}/messages", "post", {
        pathParams: { channel_id: activeChannelId },
        body: {
          client_nonce: crypto.randomUUID(),
          content,
          attachment_ids: [presign.attachment_id],
        },
      });
      appendMessage(msg);
    } catch (err) {
      window.alert(err instanceof Error ? err.message : "Failed to upload file");
    } finally {
      setUploading(false);
    }
  }

  if (!token || !user) {
    return (
      <AuthForm
        authMode={authMode}
        setAuthMode={setAuthMode}
        email={email}
        setEmail={setEmail}
        username={username}
        setUsername={setUsername}
        password={password}
        setPassword={setPassword}
        authError={authError}
        onSubmit={handleAuth}
      />
    );
  }

  const activeGuild = guilds.find((g) => g.id === activeGuildId);
  const activeChannel = channels.find((c) => c.id === activeChannelId);
  const textChannels = channels.filter((c) => c.type === "TEXT");
  const voiceChannels = channels.filter((c) => c.type === "VOICE");
  const voiceChannelName = channels.find((c) => c.id === voice.voiceChannelId)?.name ?? "Voice";

  return (
    <div className="h-dvh flex bg-zinc-950 text-zinc-100 overflow-hidden">
      {menuOpen && (
        <button
          aria-label="Close menu"
          onClick={() => setMenuOpen(false)}
          className="fixed inset-0 z-30 bg-black/60 md:hidden"
        />
      )}

      <div
        className={`fixed inset-y-0 left-0 z-40 flex w-[19rem] max-w-[90vw] transition-transform duration-150 motion-reduce:transition-none md:static md:z-auto md:w-auto md:max-w-none md:translate-x-0 ${
          menuOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <GuildRail
          guilds={guilds}
          activeGuildId={activeGuildId}
          onSelectGuild={setActiveGuildId}
          onCreateGuild={createGuild}
          onJoinByInvite={joinByInvite}
          focusRing={FOCUS_RING}
        />

        <ChannelSidebar
          activeGuild={activeGuild}
          textChannels={textChannels}
          voiceChannels={voiceChannels}
          activeChannelId={activeChannelId}
          inviteCode={inviteCode}
          user={user}
          focusRing={FOCUS_RING}
          onCloseMenu={() => setMenuOpen(false)}
          onCreateInvite={createInvite}
          onCreateChannel={createChannel}
          onSelectTextChannel={(id) => {
            setActiveChannelId(id);
            setMenuOpen(false);
          }}
          onLogout={logout}
          audioContainerRef={voice.audioContainerRef}
          voice={{ ...voice, voiceChannelName }}
        />
      </div>

      <ChatStage
        activeChannel={activeChannel}
        messages={messages}
        user={user}
        draft={draft}
        setDraft={setDraft}
        uploading={uploading}
        wsConnected={wsConnected}
        voiceRoom={voice.voiceRoom}
        micMuted={voice.micMuted}
        remoteScreenAuthor={voice.remoteScreenAuthor}
        focusRing={FOCUS_RING}
        fileInputRef={fileInputRef}
        videoContainerRef={voice.videoContainerRef}
        bottomRef={bottomRef}
        onOpenMenu={() => setMenuOpen(true)}
        onToggleMute={voice.toggleMute}
        onLeaveVoice={voice.leaveVoice}
        onSendMessage={sendMessage}
        onUploadFile={uploadAndSendFile}
      />
    </div>
  );
}
