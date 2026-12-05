import React from "react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { Header } from "../src/components/Header";
import { navigationMocks } from "./setup";

describe("Header search", () => {
  beforeEach(() => {
    navigationMocks.push.mockReset();
  });

  afterEach(() => {
    cleanup();
  });

  it("navigates to Discover with an encoded search query on submit", () => {
    const onSearchChange = (query: string) => {
      searchQuery = query;
    };
    let searchQuery = "";
    const { rerender } = render(
      <Header
        user={{ id: "user-1", name: "Test User", email: "test@example.com" }}
        searchQuery={searchQuery}
        onSearchChange={onSearchChange}
      />,
    );

    fireEvent.change(
      screen.getByRole("textbox", {
        name: "Search drug, target, or indication",
      }),
      { target: { value: "HER2 & CNS" } },
    );
    rerender(
      <Header
        user={{ id: "user-1", name: "Test User", email: "test@example.com" }}
        searchQuery={searchQuery}
        onSearchChange={onSearchChange}
      />,
    );
    fireEvent.submit(screen.getByRole("form", { name: "Search assets" }));

    expect(navigationMocks.push).toHaveBeenCalledWith(
      "/discover?query=HER2%20%26%20CNS",
    );
  });
});
