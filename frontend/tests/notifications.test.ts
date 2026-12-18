import { beforeEach, describe, expect, it } from "vitest";
import {
  MAX_NOTIFICATIONS,
  NOTIFICATIONS_STORAGE_KEY,
  addNotification,
  formatRelativeTime,
  groupNotifications,
  loadNotifications,
  markAllRead,
  markRead,
  projectLabel,
  saveNotifications,
  toNotification,
  unreadCount,
  type GenesisNotification,
} from "../src/lib/notifications";

const NOW = Date.parse("2026-12-18T15:00:00Z");

function note(id: string, createdAt: number, read = false): GenesisNotification {
  return { id, projectId: "crm_app_001", kind: "success", title: id, createdAt, read };
}

describe("notifications", () => {
  beforeEach(() => window.localStorage.clear());

  it("names a project from its id", () => {
    expect(projectLabel("blog_platform_001")).toBe("Blog Platform");
    expect(projectLabel("crm-app")).toBe("Crm App");
    expect(projectLabel("___")).toBe("___");
  });

  it("turns a finished compile into a success notification", () => {
    const item = toNotification(
      { event_id: "e1", project_id: "crm_app_001", phase: "pipeline", status: "completed", timestamp_ms: NOW - 1000 },
      NOW
    );
    expect(item).toEqual({
      id: "e1",
      projectId: "crm_app_001",
      kind: "success",
      title: "Crm App compiled successfully",
      detail: undefined,
      createdAt: NOW - 1000,
      read: false,
    });
  });

  it("turns a failed compile into a failure notification with its error", () => {
    const item = toNotification(
      { project_id: "blog_001", phase: "pipeline", status: "failed", error: "Rule failed", timestamp: "2026-12-18T14:00:00" },
      NOW
    );
    expect(item?.kind).toBe("failure");
    expect(item?.title).toBe("Blog compilation failed");
    expect(item?.detail).toBe("Rule failed");
    expect(item?.createdAt).toBe(Date.parse("2026-12-18T14:00:00Z"));
    expect(item?.id).toBe(`blog_001-failed-${item?.createdAt}`);
  });

  it("ignores steps, heartbeats and the wildcard stream", () => {
    expect(toNotification({ project_id: "p", phase: "pipeline", step: "generation", status: "started" })).toBeNull();
    expect(toNotification({ project_id: "p", phase: "Heartbeat" })).toBeNull();
    expect(toNotification({ project_id: "*", phase: "pipeline", status: "completed" })).toBeNull();
    expect(toNotification({ phase: "pipeline", status: "completed" })).toBeNull();
  });

  it("falls back to now when the event has no usable time", () => {
    const item = toNotification({ project_id: "p", phase: "pipeline", status: "completed", timestamp: "not a date" }, NOW);
    expect(item?.createdAt).toBe(NOW);
  });

  it("adds newest first, skips duplicates and keeps a fixed number", () => {
    let list: GenesisNotification[] = [];
    list = addNotification(list, note("a", 1));
    list = addNotification(list, note("b", 2));
    expect(list.map((n) => n.id)).toEqual(["b", "a"]);
    expect(addNotification(list, note("a", 3))).toBe(list);

    for (let i = 0; i < MAX_NOTIFICATIONS + 5; i += 1) list = addNotification(list, note(`n${i}`, 10 + i));
    expect(list).toHaveLength(MAX_NOTIFICATIONS);
    expect(list[0].id).toBe(`n${MAX_NOTIFICATIONS + 4}`);
  });

  it("marks one or all as read and counts unread", () => {
    const list = [note("a", 1), note("b", 2), note("c", 3, true)];
    expect(unreadCount(list)).toBe(2);
    expect(unreadCount(markRead(list, "a"))).toBe(1);
    expect(markRead(list, "c")[2]).toBe(list[2]);
    expect(unreadCount(markAllRead(list))).toBe(0);
  });

  it("groups into unread, earlier today and older", () => {
    const today = new Date(NOW);
    today.setHours(0, 0, 0, 0);
    const list = [note("new", NOW - 1000), note("today", today.getTime() + 1, true), note("old", today.getTime() - 1, true)];
    const groups = groupNotifications(list, NOW);
    expect(groups.unread.map((n) => n.id)).toEqual(["new"]);
    expect(groups.earlierToday.map((n) => n.id)).toEqual(["today"]);
    expect(groups.older.map((n) => n.id)).toEqual(["old"]);
  });

  it("formats relative times", () => {
    expect(formatRelativeTime(NOW - 10_000, NOW)).toBe("just now");
    expect(formatRelativeTime(NOW - 14 * 60_000, NOW)).toBe("14m ago");
    expect(formatRelativeTime(NOW - 3 * 3_600_000, NOW)).toBe("3h ago");
    expect(formatRelativeTime(NOW - 2 * 86_400_000, NOW)).toBe("2d ago");
    expect(formatRelativeTime(NOW + 5000, NOW)).toBe("just now");
  });

  it("saves and loads, dropping anything malformed", () => {
    saveNotifications([note("a", 1)]);
    expect(loadNotifications()).toEqual([note("a", 1)]);

    window.localStorage.setItem(NOTIFICATIONS_STORAGE_KEY, JSON.stringify([note("a", 1), { id: 3 }, null]));
    expect(loadNotifications()).toEqual([note("a", 1)]);

    window.localStorage.setItem(NOTIFICATIONS_STORAGE_KEY, "{broken");
    expect(loadNotifications()).toEqual([]);

    window.localStorage.setItem(NOTIFICATIONS_STORAGE_KEY, JSON.stringify({ not: "a list" }));
    expect(loadNotifications()).toEqual([]);
  });
});
