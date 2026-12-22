import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { clearStoredTokens } from "../api/authStorage";
import { RecommendationsPage } from "./RecommendationsPage";

function renderRecommendations() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <RecommendationsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("RecommendationsPage", () => {
  afterEach(() => {
    cleanup();
    sessionStorage.clear();
    vi.restoreAllMocks();
  });

  it("restores persisted AI Scout results and clears them on Reset", () => {
    sessionStorage.setItem(
      "kinetrole.recommendations.scout",
      JSON.stringify({
        minScore: 80,
        customRolesText: "",
        scoutResult: {
          evaluated_count: 10,
          min_score: 80,
          items: [
            {
              opportunity: {
                id: 42,
                title: "Backend Engineer",
                company_name: "Sarvam AI",
                opportunity_type: "job",
                location: "Bengaluru, India",
                work_mode: "hybrid",
                application_url: "https://sarvam.example.com/jobs/42",
                posted_date: "2026-12-20",
              },
              ai_score: 88,
              verdict: "Strong Python & FastAPI match.",
              breakdown: {
                role_alignment: 18,
                skill_overlap: 18,
                seniority_fit: 17,
                proof_of_work: 18,
                role_clarity: 17,
              },
              matched_highlights: ["Python", "FastAPI"],
              missing_or_risks: [],
            },
          ],
        },
      }),
    );

    renderRecommendations();
    expect(screen.getByText(/Backend Engineer/i)).toBeInTheDocument();
    expect(screen.getByText(/Sarvam AI/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Reset" }));
    expect(screen.queryByText(/Strong Python & FastAPI match\./i)).not.toBeInTheDocument();
  });

  it("clears kinetrole sessionStorage keys on logout", () => {
    sessionStorage.setItem("kinetrole.recommendations.scout", "{}");
    sessionStorage.setItem("kinetrole.opportunities.filters", "{}");
    sessionStorage.setItem("unrelated.key", "keep");

    clearStoredTokens();

    expect(sessionStorage.getItem("kinetrole.recommendations.scout")).toBeNull();
    expect(sessionStorage.getItem("kinetrole.opportunities.filters")).toBeNull();
    expect(sessionStorage.getItem("unrelated.key")).toBe("keep");
  });
});
