"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { AlertTriangle, ArrowRight, Bell, CheckCircle2 } from "lucide-react";
import { cn } from "@/lib/utils";
import {
  formatRelativeTime,
  groupNotifications,
  type GenesisNotification,
} from "@/lib/notifications";
import { useNotifications } from "./useNotifications";

function NotificationRow({
  item,
  now,
  onOpen,
}: {
  item: GenesisNotification;
  now: number;
  onOpen: (id: string) => void;
}) {
  const Icon = item.kind === "failure" ? AlertTriangle : CheckCircle2;
  return (
    <li>
      <Link
        href={`/projects/${encodeURIComponent(item.projectId)}`}
        onClick={() => onOpen(item.id)}
        className={cn(
          "flex items-start gap-2 px-3 py-2 text-sm hover:bg-surface-hover",
          !item.read && "bg-accent-subtle"
        )}
      >
        <Icon
          className={cn("mt-0.5 h-4 w-4 shrink-0", item.kind === "failure" ? "text-[color:var(--error)]" : "text-accent")}
          aria-hidden="true"
        />
        <span className="min-w-0 flex-1">
          <span className="block truncate">{item.title}</span>
          {item.detail ? (
            <span className="block truncate text-xs text-[color:var(--text-tertiary)]">{item.detail}</span>
          ) : null}
        </span>
        <span className="shrink-0 text-xs text-[color:var(--text-tertiary)]">{formatRelativeTime(item.createdAt, now)}</span>
        <ArrowRight className="mt-0.5 h-3 w-3 shrink-0 text-[color:var(--text-tertiary)]" aria-hidden="true" />
      </Link>
    </li>
  );
}

function Section({ label, items, now, onOpen }: { label: string; items: GenesisNotification[]; now: number; onOpen: (id: string) => void }) {
  if (items.length === 0) return null;
  return (
    <section aria-label={label}>
      <h3 className="px-3 pb-1 pt-2 text-[11px] font-medium uppercase tracking-wide text-[color:var(--text-tertiary)]">{label}</h3>
      <ul>
        {items.map((item) => (
          <NotificationRow key={item.id} item={item} now={now} onOpen={onOpen} />
        ))}
      </ul>
    </section>
  );
}

export function NotificationCenter() {
  const { items, unread, markAllRead, markRead } = useNotifications();
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    const onPointer = (event: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onPointer);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onPointer);
    };
  }, [open]);

  const now = Date.now();
  const groups = groupNotifications(items, now);
  const label = unread > 0 ? `Notifications, ${unread} unread` : "Notifications";

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-label={label}
        aria-expanded={open}
        aria-haspopup="dialog"
        className="relative flex h-9 w-9 items-center justify-center rounded-sm border border-transparent text-[color:var(--text-tertiary)] transition-colors duration-default hover:bg-surface-hover hover:text-foreground"
      >
        <Bell className={cn("h-4 w-4", unread > 0 && "animate-pulse text-accent")} aria-hidden="true" />
        {unread > 0 ? (
          <span
            data-testid="notification-badge"
            className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-accent px-1 text-[10px] font-semibold text-accent-foreground"
          >
            {unread > 9 ? "9+" : unread}
          </span>
        ) : null}
      </button>

      {open ? (
        <div
          role="dialog"
          aria-label="Notifications"
          className="absolute bottom-0 left-11 z-50 w-[360px] rounded-md border border-border bg-surface-raised shadow-lg"
        >
          <div className="flex items-center justify-between border-b border-border px-3 py-2">
            <h2 className="text-sm font-medium">Notifications</h2>
            <button
              type="button"
              onClick={markAllRead}
              disabled={unread === 0}
              className="text-xs text-accent disabled:cursor-not-allowed disabled:opacity-40"
            >
              Mark all read
            </button>
          </div>
          <div className="max-h-[420px] overflow-y-auto pb-2">
            {items.length === 0 ? (
              <p className="px-3 py-6 text-center text-sm text-[color:var(--text-tertiary)]">
                No notifications yet. Finished and failed compiles show up here.
              </p>
            ) : (
              <>
                <Section label="Unread" items={groups.unread} now={now} onOpen={markRead} />
                <Section label="Earlier today" items={groups.earlierToday} now={now} onOpen={markRead} />
                <Section label="Older" items={groups.older} now={now} onOpen={markRead} />
              </>
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}
