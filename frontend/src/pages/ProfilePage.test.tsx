import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { clearStoredTokens, setStoredTokens } from "../api/authStorage";
import { ProfilePage } from "./ProfilePage";

function renderProfile() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <ProfilePage />
    </QueryClientProvider>,
  );
}

describe("ProfilePage searchable selectors", () => {
  afterEach(() => {
    cleanup();
    clearStoredTokens();
    vi.restoreAllMocks();
  });

  it("lets user search and select engineering roles, skills, Indian location, and stream", async () => {
    setStoredTokens({ accessToken: "tok", refreshToken: "ref" });

    let savedBody: Record<string, unknown> | null = null;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (_input, init) => {
      if (init?.method === "PUT") {
        savedBody = JSON.parse(String(init.body));
        return new Response(JSON.stringify({ id: 1, user_id: 1, ...savedBody }), {
          status: 200,
        });
      }
      return new Response(JSON.stringify({ detail: "Profile not found" }), {
        status: 404,
      });
    });

    renderProfile();

    const rolesInput = await screen.findByPlaceholderText(/Search roles/i);
    fireEvent.focus(rolesInput);
    fireEvent.change(rolesInput, { target: { value: "CAD Engineer" } });
    fireEvent.mouseDown(await screen.findByRole("button", { name: "CAD Engineer" }));

    const skillsInput = screen.getByPlaceholderText(/Search skills/i);
    fireEvent.focus(skillsInput);
    fireEvent.change(skillsInput, { target: { value: "SolidWorks" } });
    fireEvent.mouseDown(await screen.findByRole("button", { name: "SolidWorks" }));

    const locInput = screen.getByPlaceholderText(/Search India, state/i);
    fireEvent.focus(locInput);
    fireEvent.change(locInput, { target: { value: "Karnataka" } });
    fireEvent.mouseDown(await screen.findByRole("button", { name: "Karnataka, India" }));

    const eduInput = screen.getByPlaceholderText(/Search degree/i);
    fireEvent.focus(eduInput);
    fireEvent.change(eduInput, { target: { value: "B.Tech in Mechanical" } });
    fireEvent.mouseDown(
      await screen.findByRole("button", { name: "B.Tech in Mechanical Engineering" }),
    );

    fireEvent.click(screen.getByRole("button", { name: "Save Profile" }));

    await waitFor(() => {
      expect(savedBody).not.toBeNull();
    });
    expect(savedBody).toMatchObject({
      target_roles: ["CAD Engineer"],
      skills: ["SolidWorks"],
      location: "Karnataka, India",
      education: "B.Tech in Mechanical Engineering",
    });
  });
});
