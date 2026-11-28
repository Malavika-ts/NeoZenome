import React from "react";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import RegisterPage from "../src/app/register/page";
import { navigationMocks } from "./setup";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function fillRegistrationForm(password = "secure-test-password") {
  fireEvent.change(screen.getByLabelText("Name"), {
    target: { value: "Test User" },
  });
  fireEvent.change(screen.getByLabelText("Email address"), {
    target: { value: "test@example.invalid" },
  });
  fireEvent.change(screen.getByLabelText("Password"), {
    target: { value: password },
  });
  fireEvent.change(screen.getByLabelText("Confirm password"), {
    target: { value: password },
  });
}

describe("Registration page", () => {
  beforeEach(() => {
    navigationMocks.replace.mockReset();
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("validates password confirmation before making a request", () => {
    render(<RegisterPage />);
    fillRegistrationForm();
    fireEvent.change(screen.getByLabelText("Confirm password"), {
      target: { value: "different-password" },
    });

    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    expect(screen.getByRole("alert").textContent).toBe("Passwords do not match.");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("registers through the same-origin API and redirects to sign in", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(jsonResponse({ success: true }));
    render(<RegisterPage />);
    fillRegistrationForm();

    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    await waitFor(() => {
      expect(navigationMocks.replace).toHaveBeenCalledWith("/login?registered=1");
    });
    expect(fetch).toHaveBeenCalledWith(
      "/api/auth/register",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          displayName: "Test User",
          email: "test@example.invalid",
          password: "secure-test-password",
        }),
      }),
    );
  });

  it("displays duplicate-email errors without redirecting", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      jsonResponse(
        { code: "email_taken", error: "an account with this email already exists" },
        409,
      ),
    );
    render(<RegisterPage />);
    fillRegistrationForm();

    fireEvent.click(screen.getByRole("button", { name: "Create account" }));

    expect((await screen.findByRole("alert")).textContent).toContain(
      "An account with this email already exists. Sign in instead.",
    );
    expect(navigationMocks.replace).not.toHaveBeenCalled();
  });
});
