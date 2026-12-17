"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { SequenceTracker, startRealtimeSocket } from "../app/realtime.mjs";
import { getWsUrl } from "../app/urls.mjs";
import type { Message } from "../api/client";

type FetchMessages = (channelId: string, query: { limit?: number; after_seq?: number }) => Promise<Message[]>;
type GuildRemoved = (guildId: string) => void;
type RealtimeFrame = { op?: string; [key: string]: unknown };
type SocketRef = { current: WebSocket | null };

export function useRealtimeMessages(
  token: string | null,
  activeChannelId: string | null,
  fetchMessages: FetchMessages,
  onGuildRemoved?: GuildRemoved,
  onFrame?: (frame: RealtimeFrame) => void,
  externalSocketRef?: SocketRef,
) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [wsConnected, setWsConnected] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);
  const activeChannelRef = useRef<string | null>(null);
  const sequenceTrackersRef = useRef(new Map<string, SequenceTracker>());
  const syncTasksRef = useRef(new Map<string, Promise<void>>());
  const syncAgainRef = useRef(new Set<string>());
  const fetchMessagesRef = useRef(fetchMessages);

  const syncRef = useRef<((channelId: string, resetCursor?: boolean, rerunIfBusy?: boolean) => Promise<void>) | null>(null);

  useEffect(() => {
    activeChannelRef.current = activeChannelId;
    fetchMessagesRef.current = fetchMessages;
  }, [activeChannelId, fetchMessages]);

  const mergeChannelMessages = useCallback((channelId: string, incoming: Message[]) => {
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
  }, []);

  const getSequenceTracker = useCallback((channelId: string) => {
    let tracker = sequenceTrackersRef.current.get(channelId);
    if (!tracker) {
      tracker = new SequenceTracker();
      sequenceTrackersRef.current.set(channelId, tracker);
    }
    return tracker;
  }, []);

  const syncChannelMessages = useCallback(
    (channelId: string, resetCursor = false, rerunIfBusy = false): Promise<void> => {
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
          const latest = await fetchMessagesRef.current(channelId, { limit: 50 });
          if (activeChannelRef.current !== channelId) return;
          mergeChannelMessages(channelId, latest);
          tracker.seed(latest);
        }

        while (activeChannelRef.current === channelId) {
          const cursor = tracker.lastSeq ?? 0;
          const missed = await fetchMessagesRef.current(channelId, { after_seq: cursor, limit: 100 });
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
              void syncRef.current?.(channelId);
            }
          }
        });

      syncTasksRef.current.set(channelId, task);
      return task;
    },
    [getSequenceTracker, mergeChannelMessages],
  );

  useEffect(() => {
    syncRef.current = syncChannelMessages;
  }, [syncChannelMessages]);

  useEffect(() => {
    if (!token) return;
    const stop = startRealtimeSocket({
      url: getWsUrl(),
      token,
      onSocketChange: (socket: WebSocket | null) => {
        wsRef.current = socket;
        if (externalSocketRef) externalSocketRef.current = socket;
      },
      onConnectionChange: (connected) => {
        setWsConnected(connected);
      },
      onReady: () => {
        const channelId = activeChannelRef.current;
        if (channelId) void syncChannelMessages(channelId, false, true);
      },
        onFrame: (frame: {
        op?: string;
        guild_id?: string;
        message_id?: string;
        channel_id?: string;
        data?: Omit<Message, "client_nonce"> & { client_nonce?: string };
      }) => {
          onFrame?.(frame);
        if (frame.op === "GUILD_ACCESS_REVOKED" && frame.guild_id) {
          onGuildRemoved?.(frame.guild_id);
          return;
        }
        if (frame.op === "RESYNC_REQUIRED") {
          const channelId = activeChannelRef.current;
          if (channelId) void syncChannelMessages(channelId, false, true);
        }
        if (frame.op === "MESSAGE_CREATE" && frame.channel_id && frame.data) {
          const channelId = frame.channel_id;
          if (channelId !== activeChannelRef.current) return;
          const msg: Message = { client_nonce: "", ...frame.data };
          mergeChannelMessages(channelId, [msg]);
          const result = getSequenceTracker(channelId).observe(msg);
          if (result === "gap" || result === "uninitialized") {
            void syncChannelMessages(channelId, false, true);
          }
        }
        if (frame.op === "MESSAGE_DELETE" && frame.channel_id && frame.message_id) {
          setMessages((previous) => previous.filter((message) => message.id !== frame.message_id));
        }
      },
    });
    return () => {
      stop();
    };
  }, [token, getSequenceTracker, mergeChannelMessages, onGuildRemoved, onFrame, externalSocketRef, syncChannelMessages]);

  useEffect(() => {
    if (!token || !activeChannelId) return;
    void syncChannelMessages(activeChannelId, true);
  }, [token, activeChannelId, syncChannelMessages]);

  const appendMessage = useCallback((msg: Message) => {
    setMessages((prev) => (prev.some((m) => m.id === msg.id) ? prev : [...prev, msg]));
  }, []);

  const resetRealtime = useCallback(() => {
    wsRef.current?.close();
    wsRef.current = null;
    setWsConnected(false);
    setMessages([]);
  }, []);

  return {
    messages,
    wsConnected,
    appendMessage,
    resetRealtime,
  };
}
