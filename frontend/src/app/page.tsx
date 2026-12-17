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
import { AppDialog } from "../components/AppDialog";
import { GuildSettingsDialog } from "../components/GuildSettingsDialog";
import { AccountSettingsDialog } from "../components/AccountSettingsDialog";
import { PeopleSearchDialog } from "../components/PeopleSearchDialog";
import { ChannelSidebar } from "../components/ChannelSidebar";
import { ChatStage } from "../components/ChatStage";
import { GuildRail } from "../components/GuildRail";
import { useRealtimeMessages } from "../hooks/useRealtimeMessages";
import { useVoiceRoom } from "../hooks/useVoiceRoom";
import { getApiUrl } from "./urls.mjs";

const FOCUS_RING = "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-400";
type DialogKind = "createGuild" | "joinInvite" | "createChannel";

export default function HomePage() {
  const realtimeSocketRef = useRef<WebSocket | null>(null);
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
  const [dialogKind, setDialogKind] = useState<DialogKind | null>(null);
  const [toastMessage, setToastMessage] = useState<string | null>(null);
  const [guildMembers, setGuildMembers] = useState<import("../api/openapi").components["schemas"]["GuildMember"][]>([]);
  const [settingsGuildId, setSettingsGuildId] = useState<string | null>(null);
  const [accountSettingsOpen, setAccountSettingsOpen] = useState(false);
  const [peopleSearchOpen, setPeopleSearchOpen] = useState(false);

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!toastMessage) return;
    const timeout = window.setTimeout(() => setToastMessage(null), 5000);
    return () => window.clearTimeout(timeout);
  }, [toastMessage]);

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
    realtimeSocketRef,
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

  const handleGuildAccessRevoked = useCallback((guildId: string) => {
    setGuilds((previous) => {
      const remaining = previous.filter((guild) => guild.id !== guildId);
      setActiveGuildId((active) => active === guildId ? (remaining[0]?.id ?? null) : active);
      return remaining;
    });
    setChannels((previous) => previous.filter((channel) => channel.guild_id !== guildId));
    setActiveChannelId(null);
    setSettingsGuildId((current) => current === guildId ? null : current);
  }, []);

  const { messages, wsConnected, appendMessage, resetRealtime } = useRealtimeMessages(
    token,
    activeChannelId,
    fetchMessages,
    handleGuildAccessRevoked,
    voice.handleRealtimeFrame,
    realtimeSocketRef,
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

  async function submitDialog(value: string, joinPassword?: string) {
    if (dialogKind === "createGuild") {
      const guild = await callApi("/guilds", "post", { body: { name: value, is_public: true } });
      setGuilds((prev) => [...prev, guild]);
      setActiveGuildId(guild.id);
    } else if (dialogKind === "joinInvite") {
      const guild = await callApi("/invites/{code}/join", "post", {
        pathParams: { code: value },
        ...(joinPassword ? { body: { password: joinPassword } } : {}),
      });
      setGuilds((prev) => (prev.some((item) => item.id === guild.id) ? prev : [...prev, guild]));
      setActiveGuildId(guild.id);
    } else if (dialogKind === "createChannel" && activeGuildId) {
      const channel = await callApi("/guilds/{guild_id}/channels", "post", {
        pathParams: { guild_id: activeGuildId },
        body: { name: value, type: "TEXT" },
      });
      setChannels((prev) => [...prev, channel]);
      setActiveChannelId(channel.id);
    }
    setDialogKind(null);
  }

  async function createInvite() {
    if (!activeGuildId) return;
    try {
      const inv = await callApi("/guilds/{guild_id}/invites", "post", {
        pathParams: { guild_id: activeGuildId },
        body: {},
      });
      setInviteCode(inv.code);
    } catch (err) {
      setToastMessage(err instanceof Error ? err.message : "Failed to create invite");
    }
  }

  async function openGuildSettings() {
    if (!activeGuildId) return;
    try {
      const members = await callApi("/guilds/{guild_id}/members", "get", {
        pathParams: { guild_id: activeGuildId },
      });
      setGuildMembers(members);
      setSettingsGuildId(activeGuildId);
    } catch (err) {
      setToastMessage(err instanceof Error ? err.message : "Could not load server members");
    }
  }

  async function saveGuildSettings(settings: import("../api/openapi").components["schemas"]["GuildSettingsUpdate"]) {
    if (!settingsGuildId) return;
    const updated = await callApi("/guilds/{guild_id}/settings", "patch", {
      pathParams: { guild_id: settingsGuildId },
      body: settings,
    });
    setGuilds((previous) => previous.map((guild) => guild.id === updated.id ? updated : guild));
  }

  async function saveAccountSettings(profile: import("../api/openapi").components["schemas"]["UpdateProfileRequest"]) {
    const updated = await callApi("/auth/me", "patch", { body: profile });
    setUser(updated);
    localStorage.setItem("qazcord_user", JSON.stringify(updated));
  }

  const searchPeople = useCallback(
    (query: string) => apiRequest("/users/search", "get", {
      token,
      onRefreshSession: refreshSession,
      onUnauthorized: logout,
      query: { q: query },
    }),
    [token, refreshSession, logout],
  );

  function insertMention(username: string) {
    setDraft((previous) => `${previous}${previous && !previous.endsWith(" ") ? " " : ""}@${username} `);
    setPeopleSearchOpen(false);
  }

  async function changeGuildMemberRole(userId: string, role: "ADMIN" | "MODERATOR" | "MEMBER") {
    if (!settingsGuildId) return;
    const member = await callApi("/guilds/{guild_id}/members/{user_id}/role", "patch", {
      pathParams: { guild_id: settingsGuildId, user_id: userId },
      body: { role },
    });
    setGuildMembers((previous) => previous.map((item) => item.user_id === userId ? member : item));
  }

  async function removeGuildMember(userId: string) {
    if (!settingsGuildId) return;
    await callApi("/guilds/{guild_id}/members/{user_id}", "delete", {
      pathParams: { guild_id: settingsGuildId, user_id: userId },
    });
    setGuildMembers((previous) => previous.filter((item) => item.user_id !== userId));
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

  async function deleteMessage(messageId: string) {
    if (!activeGuildId) return;
    try {
      await callApi("/guilds/{guild_id}/messages/{message_id}", "delete", {
        pathParams: { guild_id: activeGuildId, message_id: messageId },
      });
    } catch (err) {
      setToastMessage(err instanceof Error ? err.message : "Could not delete message");
    }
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
      setToastMessage(err instanceof Error ? err.message : "Failed to upload file");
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
  const settingsGuild = guilds.find((g) => g.id === settingsGuildId);
  const activeChannel = channels.find((c) => c.id === activeChannelId);
  const textChannels = channels.filter((c) => c.type === "TEXT");
  const voiceChannels = channels.filter((c) => c.type === "VOICE");
  const voiceChannelName = channels.find((c) => c.id === voice.voiceChannelId)?.name ?? "Voice";
  const dialogConfig = dialogKind === "createGuild"
    ? {
        title: "Create a server",
        description: "Give your community a name. You can change it later.",
        label: "Server name",
        placeholder: "My community",
        submitLabel: "Create server",
        minLength: 2,
        maxLength: 64,
      }
    : dialogKind === "joinInvite"
      ? {
          title: "Join a server",
          description: "Enter an invite code to join an existing community.",
          label: "Invite code",
          placeholder: "Paste invite code",
          submitLabel: "Join server",
          minLength: 1,
          maxLength: 128,
          passwordLabel: "Server password (if required)",
        }
      : dialogKind === "createChannel"
        ? {
            title: "Create a channel",
            description: "Choose a short name for this text channel.",
            label: "Channel name",
            placeholder: "e.g. dev",
            submitLabel: "Create channel",
            minLength: 1,
            maxLength: 48,
          }
        : null;

  return (
    <div className="relative h-dvh flex bg-zinc-950 text-zinc-100 overflow-hidden">
      {toastMessage && (
        <div
          role="alert"
          className="absolute right-4 top-4 z-[90] flex max-w-sm items-start gap-3 rounded-xl border border-rose-800/80 bg-zinc-900 px-4 py-3 text-sm text-rose-100 shadow-xl shadow-black/40"
        >
          <span className="flex-1">{toastMessage}</span>
          <button
            type="button"
            aria-label="Dismiss notification"
            onClick={() => setToastMessage(null)}
            className="-mr-1 -mt-1 rounded p-1 text-rose-200 hover:bg-zinc-800 focus-visible:outline-2 focus-visible:outline-rose-300"
          >
            <span aria-hidden="true">×</span>
          </button>
        </div>
      )}
      {dialogConfig && (
        <AppDialog
          {...dialogConfig}
          onClose={() => setDialogKind(null)}
          onSubmit={submitDialog}
        />
      )}
      {settingsGuild && user && (
        <GuildSettingsDialog
          key={settingsGuild.id}
          guild={settingsGuild}
          user={user}
          members={guildMembers}
          onClose={() => setSettingsGuildId(null)}
          onSave={saveGuildSettings}
          onChangeRole={changeGuildMemberRole}
          onRemoveMember={removeGuildMember}
        />
      )}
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
          onCreateGuild={() => setDialogKind("createGuild")}
          onJoinByInvite={() => setDialogKind("joinInvite")}
          onSearchPeople={() => setPeopleSearchOpen(true)}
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
          onCreateChannel={() => setDialogKind("createChannel")}
          onOpenGuildSettings={openGuildSettings}
          onOpenAccountSettings={() => setAccountSettingsOpen(true)}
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
        canModerate={activeGuild?.role === "OWNER" || activeGuild?.role === "ADMIN" || activeGuild?.role === "MODERATOR"}
        onDeleteMessage={(messageId) => void deleteMessage(messageId)}
      />
      {accountSettingsOpen && user && (
        <AccountSettingsDialog user={user} onClose={() => setAccountSettingsOpen(false)} onSave={saveAccountSettings} />
      )}
      {peopleSearchOpen && (
        <PeopleSearchDialog onClose={() => setPeopleSearchOpen(false)} onSearch={searchPeople} onSelect={insertMention} />
      )}
    </div>
  );
}
