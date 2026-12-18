/**
 * Notification Center data: turns compiler telemetry events into notifications
 * and keeps the most recent ones in localStorage.
 */

export const NOTIFICATIONS_STORAGE_KEY = "genesis_notifications";
export const MAX_NOTIFICATIONS = 50;

export type NotificationKind = "success" | "failure";

export interface GenesisNotification {
  id: string;
  projectId: string;
  kind: NotificationKind;
  title: string;
  detail?: string;
  createdAt: number;
  read: boolean;
}

export interface TelemetryEvent {
  event_id?: string;
  project_id?: string;
  phase?: string;
  step?: string;
  status?: string;
  error?: string;
  timestamp?: string;
  timestamp_ms?: number;
}

export function projectLabel(projectId: string): string {
  const words = projectId.replace(/_\d+$/, "").split(/[_-]+/).filter(Boolean);
  if (words.length === 0) return projectId;
  return words.map((word) => word.charAt(0).toUpperCase() + word.slice(1)).join(" ");
}

function eventTime(event: TelemetryEvent, now: number): number {
  if (typeof event.timestamp_ms === "number") return event.timestamp_ms;
  if (event.timestamp) {
    const iso = /[zZ]|[+-]\d\d:?\d\d$/.test(event.timestamp) ? event.timestamp : `${event.timestamp}Z`;
    const parsed = Date.parse(iso);
    if (!Number.isNaN(parsed)) return parsed;
  }
  return now;
}

/** A notification for a finished or failed compile, or null for any other event. */
export function toNotification(event: TelemetryEvent, now: number = Date.now()): GenesisNotification | null {
  if (event.phase !== "pipeline" || !event.project_id || event.project_id === "*") return null;
  if (event.status !== "completed" && event.status !== "failed") return null;

  const name = projectLabel(event.project_id);
  const failed = event.status === "failed";
  const createdAt = eventTime(event, now);
  return {
    id: event.event_id ?? `${event.project_id}-${event.status}-${createdAt}`,
    projectId: event.project_id,
    kind: failed ? "failure" : "success",
    title: failed ? `${name} compilation failed` : `${name} compiled successfully`,
    detail: failed && event.error ? event.error : undefined,
    createdAt,
    read: false,
  };
}

/** Adds a notification at the top, skipping duplicates and keeping the newest MAX_NOTIFICATIONS. */
export function addNotification(list: GenesisNotification[], item: GenesisNotification): GenesisNotification[] {
  if (list.some((existing) => existing.id === item.id)) return list;
  return [item, ...list].sort((a, b) => b.createdAt - a.createdAt).slice(0, MAX_NOTIFICATIONS);
}

export function markAllRead(list: GenesisNotification[]): GenesisNotification[] {
  return list.map((item) => (item.read ? item : { ...item, read: true }));
}

export function markRead(list: GenesisNotification[], id: string): GenesisNotification[] {
  return list.map((item) => (item.id === id && !item.read ? { ...item, read: true } : item));
}

export function unreadCount(list: GenesisNotification[]): number {
  return list.filter((item) => !item.read).length;
}

export interface NotificationGroups {
  unread: GenesisNotification[];
  earlierToday: GenesisNotification[];
  older: GenesisNotification[];
}

export function groupNotifications(list: GenesisNotification[], now: number = Date.now()): NotificationGroups {
  const startOfToday = new Date(now);
  startOfToday.setHours(0, 0, 0, 0);
  const groups: NotificationGroups = { unread: [], earlierToday: [], older: [] };
  for (const item of list) {
    if (!item.read) groups.unread.push(item);
    else if (item.createdAt >= startOfToday.getTime()) groups.earlierToday.push(item);
    else groups.older.push(item);
  }
  return groups;
}

export function formatRelativeTime(timestamp: number, now: number = Date.now()): string {
  const seconds = Math.max(0, Math.round((now - timestamp) / 1000));
  if (seconds < 60) return "just now";
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.round(hours / 24);
  return `${days}d ago`;
}

function isNotification(value: unknown): value is GenesisNotification {
  if (!value || typeof value !== "object") return false;
  const item = value as Record<string, unknown>;
  return (
    typeof item.id === "string" &&
    typeof item.projectId === "string" &&
    (item.kind === "success" || item.kind === "failure") &&
    typeof item.title === "string" &&
    typeof item.createdAt === "number" &&
    typeof item.read === "boolean"
  );
}

export function loadNotifications(): GenesisNotification[] {
  if (typeof window === "undefined" || !window.localStorage) return [];
  try {
    const raw = window.localStorage.getItem(NOTIFICATIONS_STORAGE_KEY);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.filter(isNotification).slice(0, MAX_NOTIFICATIONS) : [];
  } catch {
    return [];
  }
}

export function saveNotifications(list: GenesisNotification[]): void {
  if (typeof window === "undefined" || !window.localStorage) return;
  try {
    window.localStorage.setItem(NOTIFICATIONS_STORAGE_KEY, JSON.stringify(list.slice(0, MAX_NOTIFICATIONS)));
  } catch {
    // Storage full or blocked: notifications still work for this session.
  }
}
