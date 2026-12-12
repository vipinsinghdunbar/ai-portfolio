import { Button } from "@portfolio/ui";
import { useState, type FormEvent } from "react";
import { tokenStore } from "../api";

export interface SignInProps {
  reason: string;
  onSignedIn: () => void;
}

/** Shown on 401/403: sign in with GitHub (when configured) or paste an API token. */
export function SignIn({ reason, onSignedIn }: SignInProps) {
  const [token, setToken] = useState("");
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!token.trim()) return;
    tokenStore.set(token.trim());
    setToken("");
    onSignedIn();
  };
  return (
    <section aria-labelledby="signin-title" className="max-w-lg rounded-md border border-border p-4">
      <h1 id="signin-title" className="mb-1 text-lg font-semibold">
        Sign in to review gold labels
      </h1>
      <p className="mb-3 text-ink-muted">{reason}</p>
      <p className="mb-3">
        <a className="text-primary underline" href="/auth/login">
          Sign in with GitHub
        </a>{" "}
        (if configured), or use an API token with the reviewer or approver role.
      </p>
      <form onSubmit={submit} className="flex flex-col gap-2">
        <label htmlFor="token" className="font-medium">
          API token
        </label>
        <input
          id="token"
          type="password"
          autoComplete="off"
          value={token}
          onChange={(e) => setToken(e.target.value)}
          className="rounded-md border border-border bg-surface px-2 py-1"
        />
        <p className="text-ink-muted">Kept for this browser tab only.</p>
        <div>
          <Button type="submit" variant="primary">
            Use token
          </Button>
        </div>
      </form>
    </section>
  );
}
