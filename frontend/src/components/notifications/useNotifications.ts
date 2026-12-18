"use client";

import { useCallback, useEffect, useState } from "react";
import { API_BASE_URL } from "@/lib/config";
import { getToken } from "@/app/dashboard/lib/api-client";
import {
  addNotification,
  loadNotifications,
  markAllRead as markAllReadIn,
  markRead as markReadIn,
  saveNotifications,
  toNotification,
  unreadCount,
  type GenesisNotification,
  type TelemetryEvent,
} from "@/lib/notifications";

/** Notifications for every project, fed by the backend's live event stream. */
export function useNotifications() {
  const [items, setItems] = useState<GenesisNotification[]>([]);

  useEffect(() => {
    setItems(loadNotifications());
  }, []);

  useEffect(() => {
    if (typeof window === "undefined" || typeof window.EventSource === "undefined") return;
    const token = getToken();
    if (!token) return;

    const url = `${API_BASE_URL}/genesis/events?project_id=*&token=${encodeURIComponent(token)}`;
    const source = new window.EventSource(url);
    source.onmessage = (message: MessageEvent<string>) => {
      let event: TelemetryEvent;
      try {
        event = JSON.parse(message.data) as TelemetryEvent;
      } catch {
        return;
      }
      const notification = toNotification(event);
      if (!notification) return;
      setItems((current) => {
        const next = addNotification(current, notification);
        if (next !== current) saveNotifications(next);
        return next;
      });
    };
    return () => source.close();
  }, []);

  const update = useCallback((change: (list: GenesisNotification[]) => GenesisNotification[]) => {
    setItems((current) => {
      const next = change(current);
      saveNotifications(next);
      return next;
    });
  }, []);

  const markAllRead = useCallback(() => update(markAllReadIn), [update]);
  const markRead = useCallback((id: string) => update((list) => markReadIn(list, id)), [update]);

  return { items, unread: unreadCount(items), markAllRead, markRead };
}
