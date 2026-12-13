import type { Me } from "./api";

const BUILDER_RANK = 20;
const RANK: Record<string, number> = { viewer: 10, builder: 20, reviewer: 30, approver: 40, admin: 50 };

/** Mirrors the API: builder role or higher, and tokens also need `onboardings:write`. */
export function canWrite(me: Me | null): boolean {
  if (!me?.role || (RANK[me.role] ?? 0) < BUILDER_RANK) return false;
  return me.kind !== "token" || me.scopes.includes("onboardings:write");
}
