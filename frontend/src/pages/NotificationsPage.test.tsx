import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { NotificationsPage } from "./NotificationsPage";

function renderNotifications() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <NotificationsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("NotificationsPage", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders live alerts and saves preferred country filter", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.includes("/notifications/feed")) {
        return new Response(
          JSON.stringify({
            total_count: 1,
            deadlines: [],
            followups: [],
            top_matches: [
              {
                category: "match",
                title: "Software Engineer @ Paytm",
                detail: "score 88/100",
                opportunity_id: 7,
                application_id: null,
                score: 88,
              },
            ],
          }),
          { status: 200 },
        );
      }
      if (init?.method === "PUT") {
        const body = JSON.parse(String(init.body));
        return new Response(JSON.stringify(body), { status: 200 });
      }
      return new Response(
        JSON.stringify({
          email_enabled: true,
          discord_webhook_url: null,
          digest_enabled: true,
          deadline_days: 3,
          followup_days: 7,
          frequency: "daily",
          min_match_score: 60,
          include_deadlines: true,
          include_followups: true,
          include_matches: true,
          preferred_country: null,
        }),
        { status: 200 },
      );
    });

    renderNotifications();

    await waitFor(() => {
      expect(screen.getByText("Software Engineer @ Paytm")).toBeInTheDocument();
      expect(screen.getByText("1 Active Alerts")).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText("Country filter for role alerts"), {
      target: { value: "India" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save Preferences" }));

    await waitFor(() => {
      expect(screen.getByText("Notification preferences saved!")).toBeInTheDocument();
    });

    const putCall = fetchSpy.mock.calls.find(([, init]) => init?.method === "PUT");
    expect(putCall).toBeDefined();
    expect(JSON.parse(String(putCall?.[1]?.body)).preferred_country).toBe("India");
  });
});
