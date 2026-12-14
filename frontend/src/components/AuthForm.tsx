"use client";

import React from "react";

interface AuthFormProps {
  authMode: "login" | "register";
  setAuthMode: (mode: "login" | "register") => void;
  email: string;
  setEmail: (value: string) => void;
  username: string;
  setUsername: (value: string) => void;
  password: string;
  setPassword: (value: string) => void;
  authError: string | null;
  onSubmit: (e: React.FormEvent) => void;
}

export function AuthForm({
  authMode,
  setAuthMode,
  email,
  setEmail,
  username,
  setUsername,
  password,
  setPassword,
  authError,
  onSubmit,
}: AuthFormProps) {
  return (
    <main className="min-h-dvh flex items-center justify-center bg-zinc-950 p-4">
      <form onSubmit={onSubmit} className="w-full max-w-sm rounded-xl border border-zinc-800 bg-zinc-900 p-6 space-y-4">
        <h1 className="text-xl font-semibold">QazCord</h1>
        <p className="text-xs text-zinc-400">Lightweight, always-available community & voice hub</p>
        {authError && (
          <div role="alert" className="rounded bg-red-950/60 border border-red-800 px-3 py-2 text-xs text-red-200">
            {authError}
          </div>
        )}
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
