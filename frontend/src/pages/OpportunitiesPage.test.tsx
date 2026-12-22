import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { OpportunitiesPage } from "./OpportunitiesPage";

function renderOpportunities() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <OpportunitiesPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("OpportunitiesPage", () => {
  afterEach(() => {
    cleanup();
    sessionStorage.clear();
    vi.restoreAllMocks();
  });

  it("persists filters in sessionStorage and resets them via Reset Filters", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/saved-opportunities")) {
        return new Response(
          JSON.stringify({ items: [], total: 0, limit: 100, offset: 0 }),
          { status: 200 },
        );
      }
      return new Response(
        JSON.stringify({
          items: [
            {
              id: 1,
              title: "Software Engineer",
              company_name: "Swiggy",
              opportunity_type: "job",
              location: "Bengaluru, India",
              work_mode: "hybrid",
              application_url: "https://swiggy.example.com/1",
              posted_date: "2026-12-20",
            },
          ],
          total: 1,
          limit: 20,
          offset: 0,
        }),
        { status: 200 },
      );
    });

    sessionStorage.setItem(
      "kinetrole.opportunities.filters",
      JSON.stringify({
        search: "Swiggy",
        opportunityType: "job",
        workMode: "hybrid",
        country: "India",
        postedWithinDays: "7",
        experienceLevel: "fresher",
        hideStale: true,
        includeClosed: false,
        targetRolesOnly: false,
        offset: 0,
      }),
    );

    renderOpportunities();

    await waitFor(() => {
      expect(screen.getByDisplayValue("Swiggy")).toBeInTheDocument();
      expect(screen.getByDisplayValue("India")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Reset Filters" }));

    await waitFor(() => {
      expect(screen.queryByDisplayValue("Swiggy")).not.toBeInTheDocument();
      const stored = JSON.parse(
        sessionStorage.getItem("kinetrole.opportunities.filters") ?? "{}",
      );
      expect(stored.country).toBe("");
      expect(stored.search).toBe("");
      expect(stored.targetRolesOnly).toBe(true);
    });
  });
});
