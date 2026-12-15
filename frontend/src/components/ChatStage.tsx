"use client";

import React, { type RefObject } from "react";
import { Hash, Maximize2, Menu, Mic, MicOff, Paperclip, PhoneOff, Send, Trash2, Wifi, WifiOff } from "lucide-react";

import type { Channel, Message, User } from "../api/client";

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

function renderMessageContent(content: string) {
  return content.split(/(@[a-z0-9_.]{3,32})/gi).map((part, index) =>
    /^@[a-z0-9_.]{3,32}$/i.test(part)
      ? <span key={`${index}-${part}`} className="rounded bg-indigo-950/70 px-1 font-medium text-indigo-300">{part}</span>
      : part,
  );
}

function formatDay(iso: string) {
  return new Date(iso).toLocaleDateString([], { day: "numeric", month: "long", year: "numeric" });
}

/** Consecutive messages from the same author within 5 minutes share one header. */
function isGrouped(prev: Message | undefined, cur: Message) {
  if (!prev || prev.author_id !== cur.author_id) return false;
  return new Date(cur.created_at).getTime() - new Date(prev.created_at).getTime() < 5 * 60 * 1000;
}

interface ChatStageProps {
  activeChannel: Channel | undefined;
  messages: Message[];
  user: User;
  draft: string;
  setDraft: (value: string) => void;
  uploading: boolean;
  wsConnected: boolean;
  voiceRoom: string | null;
  micMuted: boolean;
  remoteScreenAuthor: string | null;
  focusRing: string;
  fileInputRef: RefObject<HTMLInputElement | null>;
  videoContainerRef: RefObject<HTMLDivElement | null>;
  bottomRef: RefObject<HTMLDivElement | null>;
  onOpenMenu: () => void;
  onToggleMute: () => void;
  onLeaveVoice: () => void;
  onSendMessage: (e: React.FormEvent) => void;
  onUploadFile: (file: File) => void;
  canModerate: boolean;
  onDeleteMessage: (messageId: string) => void;
}

export function ChatStage({
  activeChannel,
  messages,
  user,
  draft,
  setDraft,
  uploading,
  wsConnected,
  voiceRoom,
  micMuted,
  remoteScreenAuthor,
  focusRing,
  fileInputRef,
  videoContainerRef,
  bottomRef,
  onOpenMenu,
  onToggleMute,
  onLeaveVoice,
  onSendMessage,
  onUploadFile,
  canModerate,
  onDeleteMessage,
}: ChatStageProps) {
  function authorName(message: Message) {
    return message.author_id === user.id ? user.display_name || user.username : message.author_display_name || message.author_username;
  }

  return (
    <main className="flex-1 flex flex-col min-w-0 bg-zinc-950">
      <header className="h-12 shrink-0 px-3 md:px-4 border-b border-zinc-800 flex items-center gap-2">
        <button
          onClick={onOpenMenu}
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
                onClick={onToggleMute}
                aria-label={micMuted ? "Unmute microphone" : "Mute microphone"}
                className={`p-1 rounded-full ${focusRing} ${micMuted ? "text-red-300" : "text-emerald-300"}`}
              >
                {micMuted ? <MicOff className="w-3.5 h-3.5" /> : <Mic className="w-3.5 h-3.5" />}
              </button>
              <button onClick={onLeaveVoice} aria-label="Disconnect from voice" className={`p-1 rounded-full text-zinc-300 ${focusRing}`}>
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
            <span>
              Live Stream — <strong className="text-emerald-400">{remoteScreenAuthor}</strong>
            </span>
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
            const name = authorName(m);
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
                        <span className="text-[11px] text-zinc-500">@{m.author_username}</span>
                        <time dateTime={m.created_at} className="text-[11px] text-zinc-400">
                          {formatTime(m.created_at)}
                        </time>
                      </div>
                    )}
                    {m.content && <p className="text-sm leading-6 text-zinc-200 whitespace-pre-wrap break-words">{renderMessageContent(m.content)}</p>}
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
                          ),
                        )}
                      </div>
                    )}
                  </div>
                  {canModerate && m.author_id !== user.id && (
                    <button type="button" aria-label={`Delete message from ${name}`} title="Delete message" onClick={() => onDeleteMessage(m.id)} className="self-start rounded p-1.5 text-zinc-500 opacity-0 transition hover:bg-rose-950/50 hover:text-rose-300 focus-visible:opacity-100 focus-visible:outline-2 focus-visible:outline-rose-400 group-hover:opacity-100">
                      <Trash2 className="h-4 w-4" />
                    </button>
                  )}
                </div>
              </div>
            );
          })}
          <div ref={bottomRef} />
        </div>
      </div>

      <form onSubmit={onSendMessage} className="shrink-0 px-3 md:px-4 pb-3 pt-2">
        <div className="mx-auto w-full max-w-3xl flex gap-2">
          <input
            ref={fileInputRef}
            type="file"
            accept="image/png,image/jpeg,image/webp,image/gif,application/pdf,text/plain"
            className="hidden"
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.target.value = "";
              if (file) onUploadFile(file);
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
                onUploadFile(file);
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
  );
}
