"use client";

import { useCallback, useRef, useState } from "react";
import { AudioPresets, Room, RoomEvent, Track, VideoPresets } from "livekit-client";

import { resolveLivekitUrl } from "../app/urls.mjs";
import type { VoiceTokenResponse } from "../api/client";

type RequestVoiceToken = (channelId: string) => Promise<VoiceTokenResponse>;

export function useVoiceRoom(requestVoiceToken: RequestVoiceToken) {
  const [voiceRoom, setVoiceRoom] = useState<string | null>(null);
  const [voiceChannelId, setVoiceChannelId] = useState<string | null>(null);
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

  const roomRef = useRef<Room | null>(null);
  const audioContainerRef = useRef<HTMLDivElement | null>(null);
  const videoContainerRef = useRef<HTMLDivElement | null>(null);
  const meterStopRef = useRef<(() => void) | null>(null);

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

  const leaveVoice = useCallback(async () => {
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
  }, []);

  async function joinVoice(channelId: string) {
    setVoiceChannelId(channelId);
    setVoiceError(null);
    await leaveVoice();
    try {
      const res = await requestVoiceToken(channelId);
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
        },
      );
      setScreenSharing(true);
    } catch (err) {
      setVoiceError(err instanceof Error ? err.message : "Screen share cancelled");
      setScreenSharing(false);
    }
  }

  return {
    voiceRoom,
    voiceChannelId,
    micMuted,
    screenSharing,
    screenQuality,
    setScreenQuality,
    remoteScreenAuthor,
    voiceError,
    showMicSettings,
    setShowMicSettings,
    mics,
    selectedMicId,
    noiseSuppression,
    setNoiseSuppression,
    echoCancellation,
    setEchoCancellation,
    micLevel,
    audioContainerRef,
    videoContainerRef,
    loadMics,
    joinVoice,
    leaveVoice,
    switchMic,
    toggleMute,
    toggleScreenShare,
  };
}
