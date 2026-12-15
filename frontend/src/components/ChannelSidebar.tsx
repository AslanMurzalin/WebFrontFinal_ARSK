"use client";

import type { RefObject } from "react";
import { Hash, LogOut, Mic, MicOff, Monitor, MonitorOff, PhoneOff, Plus, Settings, UserPlus, UserRound, Volume2, X } from "lucide-react";

import type { Channel, Guild, User } from "../api/client";

interface ChannelSidebarProps {
  activeGuild: Guild | undefined;
  textChannels: Channel[];
  voiceChannels: Channel[];
  activeChannelId: string | null;
  inviteCode: string | null;
  user: User;
  focusRing: string;
  onCloseMenu: () => void;
  onCreateInvite: () => void;
  onCreateChannel: () => void;
  onOpenGuildSettings: () => void;
  onOpenAccountSettings: () => void;
  onSelectTextChannel: (channelId: string) => void;
  onLogout: () => void;
  audioContainerRef: RefObject<HTMLDivElement | null>;
  voice: {
    voiceRoom: string | null;
    voiceChannelId: string | null;
    voiceChannelName: string;
    micMuted: boolean;
    screenSharing: boolean;
    screenQuality: "720p" | "1080p";
    setScreenQuality: (quality: "720p" | "1080p") => void;
    voiceError: string | null;
    showMicSettings: boolean;
    setShowMicSettings: (updater: (prev: boolean) => boolean) => void;
    mics: MediaDeviceInfo[];
    selectedMicId: string;
    noiseSuppression: boolean;
    setNoiseSuppression: (value: boolean) => void;
    echoCancellation: boolean;
    setEchoCancellation: (value: boolean) => void;
    micLevel: number;
    loadMics: () => void;
    joinVoice: (channelId: string) => void;
    leaveVoice: () => void;
    switchMic: (deviceId: string) => void;
    toggleMute: () => void;
    toggleScreenShare: () => void;
  };
}

export function ChannelSidebar({
  activeGuild,
  textChannels,
  voiceChannels,
  activeChannelId,
  inviteCode,
  user,
  focusRing,
  onCloseMenu,
  onCreateInvite,
  onCreateChannel,
  onOpenGuildSettings,
  onOpenAccountSettings,
  onSelectTextChannel,
  onLogout,
  audioContainerRef,
  voice,
}: ChannelSidebarProps) {
  return (
    <aside className="w-60 shrink-0 bg-zinc-900 border-r border-zinc-800 flex flex-col">
      <div className="h-12 px-4 border-b border-zinc-800 flex items-center justify-between gap-2">
        <span className="font-semibold text-sm truncate">{activeGuild?.name ?? "No Server"}</span>
        <div className="flex items-center gap-1 shrink-0">
          {activeGuild && (
            <button
              onClick={onCreateInvite}
              title="Create Invite"
              aria-label="Create Invite"
              className={`p-1.5 rounded text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 ${focusRing}`}
            >
              <UserPlus className="w-4 h-4" />
            </button>
          )}
          {activeGuild && (activeGuild.role === "OWNER" || activeGuild.role === "ADMIN" || activeGuild.role === "MODERATOR") && (
            <button
              onClick={onOpenGuildSettings}
              title="Server Settings"
              aria-label="Server Settings"
              className={`p-1.5 rounded text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 ${focusRing}`}
            >
              <Settings className="w-4 h-4" />
            </button>
          )}
          <button
            onClick={onCloseMenu}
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
                onClick={onCreateChannel}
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
                onClick={() => onSelectTextChannel(ch.id)}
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
                const joined = Boolean(voice.voiceRoom) && voice.voiceChannelId === ch.id;
                return (
                  <button
                    key={ch.id}
                    onClick={() => voice.joinVoice(ch.id)}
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
        {voice.voiceError && (
          <div role="alert" className="mx-2 mt-2 text-[11px] text-red-200 bg-red-950/60 border border-red-900 px-2 py-1 rounded break-words">
            {voice.voiceError}
          </div>
        )}
        {voice.showMicSettings && (
          <div className="m-2 rounded-lg border border-zinc-800 bg-zinc-900 p-2.5 space-y-2 text-xs">
            <div className="font-medium text-zinc-200">Mic Settings</div>
            <select
              value={voice.selectedMicId}
              onChange={(e) => voice.switchMic(e.target.value)}
              aria-label="Microphone"
              className="w-full rounded bg-zinc-950 border border-zinc-800 px-2 py-1 text-[11px]"
            >
              {voice.mics.length === 0 ? (
                <option value="">Default Microphone</option>
              ) : (
                voice.mics.map((m) => (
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
                checked={voice.noiseSuppression}
                onChange={(e) => voice.setNoiseSuppression(e.target.checked)}
              />
            </label>
            <label className="flex items-center justify-between text-[11px] text-zinc-300">
              <span>Echo Cancellation</span>
              <input
                type="checkbox"
                checked={voice.echoCancellation}
                onChange={(e) => voice.setEchoCancellation(e.target.checked)}
              />
            </label>
            <div className="flex items-center justify-between text-[11px] text-zinc-300">
              <span>Screen Share</span>
              <div className="flex rounded border border-zinc-800 bg-zinc-950 p-0.5">
                {(["720p", "1080p"] as const).map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => voice.setScreenQuality(q)}
                    className={`px-1.5 py-0.5 rounded text-[10px] font-medium ${
                      voice.screenQuality === q ? "bg-indigo-600 text-white" : "text-zinc-400 hover:text-zinc-200"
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
                <div
                  className="h-full bg-emerald-500 transition-all duration-75"
                  style={{ width: `${voice.micMuted ? 0 : voice.micLevel}%` }}
                />
              </div>
            </div>
          </div>
        )}
        {voice.voiceRoom && (
          <div className="m-2 rounded-lg border border-emerald-900/70 bg-emerald-950/40 px-2.5 py-2">
            <div className="flex items-center gap-2">
              <span className="relative flex h-2 w-2 shrink-0" aria-hidden="true">
                <span className="absolute inline-flex h-full w-full rounded-full bg-emerald-400" />
              </span>
              <div className="min-w-0 flex-1">
                <div className="text-xs font-semibold text-emerald-300">Voice Connected</div>
                <div className="text-[11px] text-zinc-400 truncate">{voice.voiceChannelName}</div>
              </div>
              <button
                onClick={voice.toggleScreenShare}
                title={voice.screenSharing ? "Stop Screen Share" : `Share Screen (${voice.screenQuality})`}
                aria-label={voice.screenSharing ? "Stop screen share" : "Share screen"}
                aria-pressed={voice.screenSharing}
                className={`p-1.5 rounded ${focusRing} ${
                  voice.screenSharing ? "bg-indigo-600 text-white" : "text-zinc-300 hover:bg-emerald-900/50"
                }`}
              >
                {voice.screenSharing ? <MonitorOff className="w-4 h-4" /> : <Monitor className="w-4 h-4" />}
              </button>
              <button
                onClick={voice.toggleMute}
                title={voice.micMuted ? "Unmute" : "Mute"}
                aria-label={voice.micMuted ? "Unmute microphone" : "Mute microphone"}
                aria-pressed={voice.micMuted}
                className={`p-1.5 rounded ${focusRing} ${
                  voice.micMuted ? "bg-red-950/70 text-red-300 hover:bg-red-900/70" : "text-emerald-300 hover:bg-emerald-900/50"
                }`}
              >
                {voice.micMuted ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
              </button>
              <button
                onClick={voice.leaveVoice}
                title="Disconnect"
                aria-label="Disconnect from voice"
                className={`p-1.5 rounded text-zinc-300 hover:bg-red-950/70 hover:text-red-300 ${focusRing}`}
              >
                <PhoneOff className="w-4 h-4" />
              </button>
            </div>
            <div className="mt-2 h-1 w-full rounded bg-zinc-950 overflow-hidden" aria-hidden="true">
              <div className="h-full bg-emerald-500" style={{ width: `${voice.micMuted ? 0 : voice.micLevel}%` }} />
            </div>
          </div>
        )}
        <div className="flex items-center gap-2 px-3 py-2.5">
          <div className="w-8 h-8 shrink-0 rounded-full bg-indigo-700 flex items-center justify-center text-xs font-semibold" aria-hidden="true">
            {user.username.slice(0, 2).toUpperCase()}
          </div>
          <span className="flex-1 min-w-0 truncate">
            <span className="block truncate text-sm font-medium">{user.display_name}</span>
            <span className="block truncate text-[10px] text-zinc-500">@{user.username}</span>
          </span>
          <button
            onClick={onOpenAccountSettings}
            title="Account Settings"
            aria-label="Account Settings"
            className={`p-1.5 rounded text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 ${focusRing}`}
          >
            <UserRound className="w-4 h-4" />
          </button>
          <button
            onClick={() => {
              voice.loadMics();
              voice.setShowMicSettings((v) => !v);
            }}
            title="Mic Settings"
            aria-label="Mic Settings"
            aria-expanded={voice.showMicSettings}
            className={`p-1.5 rounded text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 ${focusRing}`}
          >
            <Settings className="w-4 h-4" />
          </button>
          <button
            onClick={onLogout}
            title="Logout"
            aria-label="Logout"
            className={`p-1.5 rounded text-zinc-400 hover:text-red-400 hover:bg-zinc-800 ${focusRing}`}
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>
    </aside>
  );
}
