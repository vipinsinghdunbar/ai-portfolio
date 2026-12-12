import type { Status } from "@portfolio/ui";
import type { LabelStatus } from "./api";

/** Badge colour and text for each review state (text always accompanies the colour). */
export const STATUS_BADGE: Record<LabelStatus, { status: Status; label: string }> = {
  draft: { status: "pending", label: "Draft" },
  approved: { status: "pass", label: "Approved" },
  rejected: { status: "fail", label: "Rejected" },
  stale: { status: "warning", label: "Changed since approval" },
};
