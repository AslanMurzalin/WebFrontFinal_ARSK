# ADR-0001: Hybrid Voice Architecture & BYO Voice Node Hook

**Status:** Accepted  
**Date:** 2026-12-10  
**Related Issue:** #28

## Context
Running a centralized WebRTC SFU (LiveKit) for all voice traffic is the primary infrastructure cost driver at scale and creates a single regional point of failure. Meanwhile, TeamSpeak-style self-hosted nodes let communities run voice on their own hardware or regional VPS, while pure browser-to-browser P2P fails behind strict NATs and leaks home IPs.

## Decision
Keep a **centralized lightweight control plane** (Auth, Guilds, Channels, Text Chat, Invites) while adding an explicit extension hook in `Guild.voice_node_url`:
- When `voice_node_url` is `NULL` (default), `POST /api/v1/channels/{id}/voice/token` routes users to the platform's managed LiveKit cluster (`settings.livekit_url`).
- When a Guild `OWNER` sets `voice_node_url` (`ws://` or `wss://`) via `PATCH /api/v1/guilds/{id}/voice-node`, voice sessions for that Guild route to the community's own LiveKit node.

## Consequences
- Zero breaking changes or extra complexity for V1 users.
- Clean migration path for TeamSpeak-style self-hosted voice nodes and future P2P/TURN fallback without rewriting the client or chat gateway.
