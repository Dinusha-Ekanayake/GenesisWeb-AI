import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { NotificationCenter } from "../src/components/notifications/NotificationCenter";
import { NOTIFICATIONS_STORAGE_KEY } from "../src/lib/notifications";

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    onClick,
    ...rest
  }: {
    href: string;
    children: React.ReactNode;
    onClick?: (event: React.MouseEvent<HTMLAnchorElement>) => void;
  }) => (
    <a
      href={href}
      {...rest}
      onClick={(event) => {
        event.preventDefault();
        onClick?.(event);
      }}
    >
      {children}
    </a>
  ),
}));

class FakeEventSource {
  static instances: FakeEventSource[] = [];
  url: string;
  onmessage: ((event: MessageEvent<string>) => void) | null = null;
  closed = false;
  constructor(url: string) {
    this.url = url;
    FakeEventSource.instances.push(this);
  }
  close() {
    this.closed = true;
  }
  emit(data: unknown) {
    this.onmessage?.({ data: typeof data === "string" ? data : JSON.stringify(data) } as MessageEvent<string>);
  }
}

describe("NotificationCenter", () => {
  beforeEach(() => {
    window.localStorage.clear();
    FakeEventSource.instances = [];
    vi.stubGlobal("EventSource", FakeEventSource);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("does not open a stream when nobody is signed in", () => {
    render(<NotificationCenter />);
    expect(FakeEventSource.instances).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: "Notifications" }));
    expect(screen.getByText(/No notifications yet/)).toBeInTheDocument();
  });

  it("listens to every project's events and shows finished and failed compiles", () => {
    window.localStorage.setItem("genesis_token", "tok en");
    const { unmount } = render(<NotificationCenter />);

    const source = FakeEventSource.instances[0];
    expect(source.url).toContain("/genesis/events?project_id=*&token=tok%20en");

    act(() => {
      source.emit({ phase: "Heartbeat", project_id: "*" });
      source.emit("not json");
      source.emit({ event_id: "e1", project_id: "crm_app_001", phase: "pipeline", status: "completed", timestamp_ms: Date.now() });
      source.emit({ event_id: "e2", project_id: "blog_001", phase: "pipeline", status: "failed", error: "Build failed", timestamp_ms: Date.now() });
      source.emit({ event_id: "e2", project_id: "blog_001", phase: "pipeline", status: "failed", timestamp_ms: Date.now() });
    });

    expect(screen.getByTestId("notification-badge")).toHaveTextContent("2");
    fireEvent.click(screen.getByRole("button", { name: "Notifications, 2 unread" }));

    const dialog = screen.getByRole("dialog", { name: "Notifications" });
    expect(dialog).toHaveTextContent("Crm App compiled successfully");
    expect(dialog).toHaveTextContent("Blog compilation failed");
    expect(dialog).toHaveTextContent("Build failed");
    expect(screen.getByRole("link", { name: /Crm App compiled successfully/ })).toHaveAttribute("href", "/projects/crm_app_001");

    const stored = JSON.parse(window.localStorage.getItem(NOTIFICATIONS_STORAGE_KEY) ?? "[]");
    expect(stored).toHaveLength(2);

    fireEvent.click(screen.getByRole("button", { name: "Mark all read" }));
    expect(screen.queryByTestId("notification-badge")).not.toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Earlier today" })).toBeInTheDocument();

    unmount();
    expect(source.closed).toBe(true);
  });

  it("restores saved notifications and marks one read when opened", () => {
    window.localStorage.setItem(
      NOTIFICATIONS_STORAGE_KEY,
      JSON.stringify([
        { id: "a", projectId: "crm_app_001", kind: "success", title: "Crm App compiled successfully", createdAt: Date.now(), read: false },
      ])
    );
    render(<NotificationCenter />);
    expect(screen.getByTestId("notification-badge")).toHaveTextContent("1");

    fireEvent.click(screen.getByRole("button", { name: "Notifications, 1 unread" }));
    fireEvent.click(screen.getByRole("link", { name: /Crm App compiled successfully/ }));
    expect(screen.queryByTestId("notification-badge")).not.toBeInTheDocument();
  });

  it("closes with Escape and with a click outside", () => {
    render(
      <div>
        <p>outside</p>
        <NotificationCenter />
      </div>
    );
    const bell = screen.getByRole("button", { name: "Notifications" });

    fireEvent.click(bell);
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

    fireEvent.click(bell);
    fireEvent.mouseDown(screen.getByText("outside"));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
});
