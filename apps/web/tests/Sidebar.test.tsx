import React from "react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Sidebar } from "../src/components/Sidebar";
import { navigationMocks } from "./setup";

describe("Sidebar navigation", () => {
  beforeEach(() => {
    navigationMocks.push.mockReset();
    navigationMocks.pathname = "/evaluate";
  });

  afterEach(() => {
    cleanup();
  });

  it("navigates Compare, Research Copilot, and Decision Reports to their dedicated pages", () => {
    const onSelectSection = vi.fn();
    render(
      <Sidebar activeSection="overview" onSelectSection={onSelectSection} />,
    );

    fireEvent.click(screen.getByRole("button", { name: "COMPARE ASSETS" }));
    expect(navigationMocks.push).toHaveBeenCalledWith("/compare");

    fireEvent.click(screen.getByRole("button", { name: "RESEARCH COPILOT" }));
    expect(navigationMocks.push).toHaveBeenCalledWith("/research");

    fireEvent.click(screen.getByRole("button", { name: "DECISION REPORTS" }));
    expect(navigationMocks.push).toHaveBeenCalledWith("/reports");
  });
});
