"use client";

import { useCallback, useRef, useState } from "react";
import type { VoiceTokenResponse } from "../api/client";

type RequestVoiceToken = (channelId: string) => Promise<VoiceTokenResponse>;
type VoiceSocketRef = { current: WebSocket | null };
export type VoiceFrame = {
  op?: string; channel_id?: string; participant_id?: string;
  participants?: Array<{ participant_id: string; user_id: string }>;
  description?: RTCSessionDescriptionInit; candidate?: RTCIceCandidateInit;
};
type Peer = { connection: RTCPeerConnection; audio?: HTMLAudioElement };

export const WEBRTC_STUN_SERVERS = [{ urls: "stun:stun.l.google.com:19302" }];

/** Peer-to-peer audio mesh using the application's authenticated WebSocket. */
export class WebRTCMesh {
  private readonly socketRef: VoiceSocketRef;
  private readonly onParticipants: (ids: string[]) => void;
  private readonly onError: (message: string) => void;
  private readonly peers = new Map<string, Peer>();
  private stream: MediaStream | null = null;
  private channelId: string | null = null;
  private participantId: string | null = null;

  constructor(socketRef: VoiceSocketRef, onParticipants: (ids: string[]) => void, onError: (message: string) => void) {
    this.socketRef = socketRef; this.onParticipants = onParticipants; this.onError = onError;
  }

  async join(channelId: string): Promise<void> {
    if (!navigator.mediaDevices?.getUserMedia) throw new Error("Microphone access is unavailable");
    this.stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
    this.channelId = channelId;
    const socket = this.socketRef.current;
    if (!socket || socket.readyState !== WebSocket.OPEN) throw new Error("Realtime connection is not ready");
    socket.send(JSON.stringify({ op: "voice.join", channel_id: channelId }));
  }

  async handle(frame: VoiceFrame): Promise<void> {
    if (!this.channelId || frame.channel_id !== this.channelId) return;
    if (frame.op === "voice.roster") {
      this.participantId = frame.participant_id ?? null;
      for (const participant of frame.participants ?? []) await this.createPeer(participant.participant_id, true);
      this.publishParticipants(); return;
    }
    if (frame.op === "voice.join" && frame.participant_id) { await this.createPeer(frame.participant_id, false); return; }
    if (frame.op === "voice.leave" && frame.participant_id) { this.removePeer(frame.participant_id); return; }
    if (frame.op === "voice.offer" && frame.participant_id && frame.description) {
      const peer = await this.createPeer(frame.participant_id, false);
      await peer.connection.setRemoteDescription(frame.description);
      const answer = await peer.connection.createAnswer(); await peer.connection.setLocalDescription(answer);
      this.send("voice.answer", frame.participant_id, { description: answer }); return;
    }
    if (frame.op === "voice.answer" && frame.participant_id && frame.description) {
      const peer = this.peers.get(frame.participant_id); if (peer) await peer.connection.setRemoteDescription(frame.description); return;
    }
    if (frame.op === "voice.ice" && frame.participant_id && frame.candidate) {
      await this.peers.get(frame.participant_id)?.connection.addIceCandidate(frame.candidate);
    }
  }

  async leave(): Promise<void> {
    if (this.channelId) this.send("voice.leave");
    for (const id of [...this.peers.keys()]) this.removePeer(id);
    this.stream?.getTracks().forEach((track) => track.stop()); this.stream = null;
    this.channelId = null; this.participantId = null; this.publishParticipants();
  }

  setMuted(muted: boolean): void { this.stream?.getAudioTracks().forEach((track) => { track.enabled = !muted; }); }

  private async createPeer(participantId: string, initiator: boolean): Promise<Peer> {
    const existing = this.peers.get(participantId); if (existing) return existing;
    const connection = new RTCPeerConnection({ iceServers: WEBRTC_STUN_SERVERS }); const peer: Peer = { connection };
    this.peers.set(participantId, peer); this.stream?.getTracks().forEach((track) => connection.addTrack(track, this.stream!));
    connection.onicecandidate = (event) => { if (event.candidate) this.send("voice.ice", participantId, { candidate: event.candidate.toJSON() }); };
    connection.ontrack = (event) => {
      const stream = event.streams[0]; if (!stream) return;
      const audio = document.createElement("audio"); audio.autoplay = true; audio.srcObject = stream;
      audio.setAttribute("data-voice-participant", participantId); document.body.appendChild(audio); peer.audio = audio;
    };
    connection.onconnectionstatechange = () => { if (["failed", "closed", "disconnected"].includes(connection.connectionState)) this.removePeer(participantId); };
    if (initiator) { const offer = await connection.createOffer(); await connection.setLocalDescription(offer); this.send("voice.offer", participantId, { description: offer }); }
    this.publishParticipants(); return peer;
  }

  private removePeer(participantId: string): void {
    const peer = this.peers.get(participantId); if (!peer) return;
    peer.connection.close(); peer.audio?.remove(); this.peers.delete(participantId); this.publishParticipants();
  }
  private publishParticipants(): void { this.onParticipants([...this.peers.keys()]); }
  private send(op: string, targetId?: string, payload: Record<string, unknown> = {}): void {
    const socket = this.socketRef.current; if (!socket || socket.readyState !== WebSocket.OPEN || !this.channelId) return;
    socket.send(JSON.stringify({ op, channel_id: this.channelId, ...(targetId ? { target_id: targetId } : {}), ...payload }));
  }
}

export function useVoiceRoom(_requestVoiceToken: RequestVoiceToken, socketRef: VoiceSocketRef) {
  const [voiceRoom, setVoiceRoom] = useState<string | null>(null); const [voiceChannelId, setVoiceChannelId] = useState<string | null>(null);
  const [micMuted, setMicMuted] = useState(false); const [voiceError, setVoiceError] = useState<string | null>(null);
  const [micLevel, setMicLevel] = useState(0); const [participants, setParticipants] = useState<string[]>([]);
  const meshRef = useRef<WebRTCMesh | null>(null); const audioContainerRef = useRef<HTMLDivElement | null>(null); const videoContainerRef = useRef<HTMLDivElement | null>(null);
  const leaveVoice = useCallback(async () => { await meshRef.current?.leave(); meshRef.current = null; setVoiceRoom(null); setVoiceChannelId(null); setMicMuted(false); setParticipants([]); setMicLevel(0); }, []);
  const joinVoice = useCallback(async (channelId: string) => { await leaveVoice(); try { const mesh = new WebRTCMesh(socketRef, setParticipants, setVoiceError); await mesh.join(channelId); meshRef.current = mesh; setVoiceChannelId(channelId); setVoiceRoom(channelId); setVoiceError(null); } catch (error) { setVoiceError(error instanceof Error ? error.message : "Voice connection failed"); } }, [leaveVoice, socketRef]);
  const handleRealtimeFrame = useCallback((frame: VoiceFrame) => { if (frame.op?.startsWith("voice.")) void meshRef.current?.handle(frame); }, []);
  const toggleMute = useCallback(async () => { const next = !micMuted; meshRef.current?.setMuted(next); setMicMuted(next); setMicLevel(next ? 0 : 1); }, [micMuted]);
  return { voiceRoom, voiceChannelId, micMuted, screenSharing: false, screenQuality: "720p" as const, setScreenQuality: () => {}, remoteScreenAuthor: null, voiceError, showMicSettings: false, setShowMicSettings: () => {}, mics: [], selectedMicId: "", noiseSuppression: true, setNoiseSuppression: () => {}, echoCancellation: true, setEchoCancellation: () => {}, micLevel, participants, audioContainerRef, videoContainerRef, loadMics: async () => {}, joinVoice, leaveVoice, switchMic: async () => {}, toggleMute, toggleScreenShare: async () => setVoiceError("Screen sharing is not available in WebRTC voice mode"), handleRealtimeFrame };
}
