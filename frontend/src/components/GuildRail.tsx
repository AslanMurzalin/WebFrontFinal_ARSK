"use client";

import { LogIn, Plus, Search } from "lucide-react";

import type { Guild } from "../api/client";

interface GuildRailProps {
  guilds: Guild[];
  activeGuildId: string | null;
  onSelectGuild: (guildId: string) => void;
  onCreateGuild: () => void;
  onJoinByInvite: () => void;
  onSearchPeople: () => void;
  focusRing: string;
}

export function GuildRail({
  guilds,
  activeGuildId,
  onSelectGuild,
  onCreateGuild,
  onJoinByInvite,
  onSearchPeople,
  focusRing,
}: GuildRailProps) {
  return (
    <nav aria-label="Servers" className="w-16 shrink-0 bg-zinc-950 border-r border-zinc-800 flex flex-col items-center py-3 gap-2 overflow-y-auto">
      {guilds.map((g) => (
        <button
          key={g.id}
          onClick={() => onSelectGuild(g.id)}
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
        onClick={onCreateGuild}
        title="Create Server"
        aria-label="Create Server"
        className={`w-11 h-11 shrink-0 rounded-2xl bg-zinc-900 border border-zinc-800 hover:border-emerald-600 text-emerald-400 flex items-center justify-center ${focusRing}`}
      >
        <Plus className="w-5 h-5" />
      </button>
      <button
        onClick={onJoinByInvite}
        title="Join by Invite Code"
        aria-label="Join by Invite Code"
        className={`w-11 h-11 shrink-0 rounded-2xl bg-zinc-900 border border-zinc-800 hover:border-indigo-500 text-indigo-400 flex items-center justify-center ${focusRing}`}
      >
        <LogIn className="w-5 h-5" />
      </button>
      <button
        onClick={onSearchPeople}
        title="Find People"
        aria-label="Find People"
        className={`w-11 h-11 shrink-0 rounded-2xl bg-zinc-900 border border-zinc-800 hover:border-sky-500 text-sky-300 flex items-center justify-center ${focusRing}`}
      >
        <Search className="w-5 h-5" />
      </button>
    </nav>
  );
}
