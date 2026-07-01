import type { RequestStatus, Role } from "../api/types";

/**
 * Frontend mirror of the backend transition table (SPEC §5.1). The backend
 * remains the source of truth and re-validates every transition; this map only
 * decides which actions the UI offers and what extra input to collect.
 */
export interface TransitionDef {
  action: string;
  from: RequestStatus;
  to: RequestStatus;
  role: Role;
  label: string;
  needsSupplier?: boolean;
  needsReason?: boolean;
}

export const TRANSITIONS: TransitionDef[] = [
  { action: "submit", from: "draft", to: "pending_approval", role: "requester", label: "На согласование" },
  { action: "withdraw", from: "pending_approval", to: "draft", role: "requester", label: "Отозвать" },
  { action: "approve", from: "pending_approval", to: "approved", role: "approver", label: "Согласовать" },
  { action: "reject", from: "pending_approval", to: "rejected", role: "approver", label: "Отклонить", needsReason: true },
  { action: "place_order", from: "approved", to: "ordered", role: "approver", label: "Создать заказ", needsSupplier: true },
  { action: "mark_delivered", from: "ordered", to: "delivered", role: "approver", label: "Доставлено" },
  { action: "close", from: "delivered", to: "closed", role: "approver", label: "Закрыть" },
];

export function actionsFor(status: RequestStatus, role: Role): TransitionDef[] {
  return TRANSITIONS.filter((t) => t.from === status && t.role === role);
}

export function transitionBetween(
  from: RequestStatus,
  to: RequestStatus,
): TransitionDef | undefined {
  return TRANSITIONS.find((t) => t.from === from && t.to === to);
}

export const STATUS_LABELS: Record<RequestStatus, string> = {
  draft: "Черновик",
  pending_approval: "На согласовании",
  approved: "Согласована",
  ordered: "Заказана",
  delivered: "Доставлена",
  closed: "Закрыта",
  rejected: "Отклонена",
};

// Columns shown on the Kanban board, in lifecycle order.
export const KANBAN_STATUSES: RequestStatus[] = [
  "draft",
  "pending_approval",
  "approved",
  "ordered",
  "delivered",
  "closed",
];
