import React from "react";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { DiscoverView } from "../src/components/DiscoverView";
import { navigationMocks } from "./setup";

const discoverResult = {
  query_id: "query-1",
  query: "HER2-mutant oncology opportunity",
  tenant_id: "tenant-context",
  evaluation_cutoff: null,
  status: "AVAILABLE" as const,
  parsed_intent: {
    target_type: "asset",
    entities: { target: ["HER2"], mutation: ["mutant"] },
  },
  filters: [
    { field: "target", operator: "equals", value: "HER2", source_span: "HER2" },
  ],
  candidates: [
    {
      asset_id: "asset-a",
      name: "Asset A",
      ranking: 1,
      scores: {
        derived_search_score: 82.4,
        score_type: "DETERMINISTIC_SEARCH_HEURISTIC",
        ml_ranking_status: "UNAVAILABLE",
        ml_ranking_score: null,
        ml_unavailable_reason: "No validated ranking model.",
      },
      confidence: null,
      confidence_status: "UNKNOWN_UNCALIBRATED",
      reasons: ["Matched target HER2"],
      evidence: [
        {
          evidence_id: "ev-1",
          evidence_type: "publication",
          source_citation: "PMID:12345",
          source_url: null,
        },
      ],
      evidence_status: "AVAILABLE",
      unknowns: ["No calibrated candidate confidence."],
    },
    {
      asset_id: "asset-b",
      name: "Asset B",
      ranking: 2,
      scores: {
        derived_search_score: null,
        score_type: "DETERMINISTIC_SEARCH_HEURISTIC",
        ml_ranking_status: "UNAVAILABLE",
        ml_ranking_score: null,
        ml_unavailable_reason: "No validated ranking model.",
      },
      confidence: null,
      confidence_status: "UNKNOWN_UNCALIBRATED",
      reasons: [],
      evidence: [],
      evidence_status: "UNKNOWN",
      unknowns: ["Supporting evidence unavailable."],
    },
  ],
  ranking_status: "AVAILABLE_DERIVED_SEARCH",
  ml_ranking_status: "UNAVAILABLE",
  unknowns: [],
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("Discover workspace", () => {
  beforeEach(() => {
    navigationMocks.push.mockReset();
    navigationMocks.search = "";
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    navigationMocks.search = "";
  });

  it("submits a natural-language query and renders interpretation, filters, ranking and evidence", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(jsonResponse(discoverResult));
    render(<DiscoverView />);

    fireEvent.change(screen.getByLabelText("Opportunity query"), {
      target: { value: "HER2-mutant oncology opportunity" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));

    expect(await screen.findByText("Matched target HER2")).toBeTruthy();
    expect(screen.getByText("HER2")).toBeTruthy();
    expect(screen.getByText(/target equals HER2/i)).toBeTruthy();
    expect(screen.getByText("82.4 / 100")).toBeTruthy();
    expect(screen.getAllByText("UNKNOWN").length).toBeGreaterThan(0);
    expect(screen.getByText("PMID:12345")).toBeTruthy();
    expect(screen.getByText("Supporting evidence unavailable.")).toBeTruthy();
    expect(fetch).toHaveBeenCalledWith(
      "/api/discover",
      expect.objectContaining({
        method: "POST",
        credentials: "same-origin",
        body: JSON.stringify({ query: "HER2-mutant oncology opportunity" }),
      }),
    );
  });

  it("runs a query submitted through the global search URL", async () => {
    navigationMocks.search = "query=HER2%20assets";
    vi.mocked(fetch).mockResolvedValueOnce(
      jsonResponse({ ...discoverResult, query: "HER2 assets" }),
    );

    render(<DiscoverView />);

    expect(await screen.findByText("Matched target HER2")).toBeTruthy();
    expect(
      (screen.getByLabelText("Opportunity query") as HTMLInputElement).value,
    ).toBe("HER2 assets");
    expect(fetch).toHaveBeenCalledWith(
      "/api/discover",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ query: "HER2 assets" }),
      }),
    );
  });

  it("shows a loading state during the discovery request", async () => {
    let resolveRequest: ((response: Response) => void) | undefined;
    vi.mocked(fetch).mockReturnValueOnce(
      new Promise<Response>((resolve) => {
        resolveRequest = resolve;
      }),
    );
    render(<DiscoverView />);
    fireEvent.change(screen.getByLabelText("Opportunity query"), {
      target: { value: "HER2 asset" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(
      screen.getByRole("status", { name: "Searching opportunities" }),
    ).toBeTruthy();
    resolveRequest?.(jsonResponse({ ...discoverResult, candidates: [] }));
    expect(await screen.findByText("No candidates found")).toBeTruthy();
  });

  it("navigates to evaluation using the canonical candidate identifier", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(jsonResponse(discoverResult));
    render(<DiscoverView />);
    fireEvent.change(screen.getByLabelText("Opportunity query"), {
      target: { value: "HER2" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    const evaluateButtons = await screen.findAllByRole("button", {
      name: "Evaluate",
    });
    const firstEvaluateButton = evaluateButtons[0];
    if (!firstEvaluateButton) throw new Error("Expected an Evaluate action.");
    fireEvent.click(firstEvaluateButton);
    expect(navigationMocks.push).toHaveBeenCalledWith(
      "/evaluate?asset=asset-a",
    );
  });

  it("runs Compare using the existing API and does not fabricate unsupported actions", async () => {
    const compareResult = {
      evaluation_cutoff: "2026-10-08",
      dimensions: [
        {
          dimension: "biology",
          winner_asset_id: null,
          winner_status: "INSUFFICIENT_EVIDENCE",
          confidence: null,
          explanation: "No defensible winner.",
          unknowns: ["Comparable evidence unavailable."],
        },
      ],
    };
    vi.mocked(fetch)
      .mockResolvedValueOnce(jsonResponse(discoverResult))
      .mockResolvedValueOnce(jsonResponse(compareResult));
    render(<DiscoverView />);
    fireEvent.change(screen.getByLabelText("Opportunity query"), {
      target: { value: "HER2" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    const addButtons = await screen.findAllByRole("button", {
      name: "Add to compare",
    });
    const [firstCandidate, secondCandidate] = addButtons;
    if (!firstCandidate || !secondCandidate) {
      throw new Error("Expected two candidate compare buttons.");
    }
    fireEvent.click(firstCandidate);
    fireEvent.click(secondCandidate);
    fireEvent.click(
      screen.getByRole("button", { name: "Compare selected (2/2)" }),
    );

    expect(
      await screen.findByRole("region", { name: "Comparison results" }),
    ).toBeTruthy();
    expect(screen.getByText("INSUFFICIENT_EVIDENCE")).toBeTruthy();
    expect(fetch).toHaveBeenLastCalledWith(
      "/api/compare",
      expect.objectContaining({
        method: "POST",
        credentials: "same-origin",
        body: JSON.stringify({ asset_ids: ["asset-a", "asset-b"] }),
      }),
    );
    expect(
      screen.getAllByRole("button", { name: "Watch" })[0],
    ).toBeTruthy();
    expect(
      screen.getAllByRole("button", { name: "Create opportunity" })[0],
    ).toBeTruthy();
  });

  it("displays API errors and a real empty result state", async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(
        jsonResponse({ detail: "Unsupported filter." }, 422),
      )
      .mockResolvedValueOnce(
        jsonResponse({ ...discoverResult, candidates: [] }),
      );
    render(<DiscoverView />);
    const query = screen.getByLabelText("Opportunity query");
    fireEvent.change(query, { target: { value: "unknown filter" } });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByRole("alert")).toBeTruthy();
    fireEvent.change(query, { target: { value: "HER2" } });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    await waitFor(() =>
      expect(screen.getByText("No candidates found")).toBeTruthy(),
    );
  });

  it("rejects a malformed successful API response instead of rendering it as a result", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      jsonResponse({ status: "AVAILABLE" }),
    );
    render(<DiscoverView />);
    fireEvent.change(screen.getByLabelText("Opportunity query"), {
      target: { value: "HER2" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(
      await screen.findByText(
        "The discovery API returned an invalid response.",
      ),
    ).toBeTruthy();
    expect(screen.queryByText("Ranked candidates")).toBeNull();
  });

  it("adds an asset to watchlist on Watch click and updates button to Remove watch", async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(jsonResponse(discoverResult))
      .mockResolvedValueOnce(
        jsonResponse({
          watchlist_id: "w-1",
          asset_id: "asset-a",
          organization_id: "org-1",
          user_id: "user-1",
          created_at: new Date().toISOString(),
        }, 201),
      );

    render(<DiscoverView />);
    fireEvent.change(screen.getByLabelText("Opportunity query"), {
      target: { value: "HER2" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));

    const watchButtons = await screen.findAllByRole("button", { name: "Watch" });
    const firstWatchButton = watchButtons[0];
    if (!firstWatchButton) throw new Error("Expected a Watch button.");

    fireEvent.click(firstWatchButton);

    expect(await screen.findByRole("button", { name: "Remove watch" })).toBeTruthy();
    expect(await screen.findByText("Asset A added to your watchlist.")).toBeTruthy();
    expect(fetch).toHaveBeenLastCalledWith(
      "/api/watchlist",
      expect.objectContaining({
        method: "POST",
        credentials: "same-origin",
        body: JSON.stringify({ asset_id: "asset-a" }),
      }),
    );
  });

  it("removes an asset from watchlist on Remove watch click", async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(jsonResponse(discoverResult))
      .mockResolvedValueOnce(
        jsonResponse({
          watchlist_id: "w-1",
          asset_id: "asset-a",
          organization_id: "org-1",
          user_id: "user-1",
          created_at: new Date().toISOString(),
        }, 201),
      )
      .mockResolvedValueOnce(jsonResponse({ deleted: true }, 200));

    render(<DiscoverView />);
    fireEvent.change(screen.getByLabelText("Opportunity query"), {
      target: { value: "HER2" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));

    const watchButton = (await screen.findAllByRole("button", { name: "Watch" }))[0];
    if (!watchButton) throw new Error("Expected a Watch button.");
    fireEvent.click(watchButton);

    const removeButton = await screen.findByRole("button", { name: "Remove watch" });
    fireEvent.click(removeButton);

    expect(await screen.findByText("Asset A removed from your watchlist.")).toBeTruthy();
    expect(fetch).toHaveBeenLastCalledWith(
      "/api/watchlist/asset-a",
      expect.objectContaining({
        method: "DELETE",
        credentials: "same-origin",
      }),
    );
  });

  it("creates an opportunity on click and handles duplicate conflicts gracefully", async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(jsonResponse(discoverResult))
      .mockResolvedValueOnce(
        jsonResponse({
          opportunity_id: "opp-1",
          asset_id: "asset-a",
          organization_id: "org-1",
          user_id: "user-1",
          stage: "DISCOVERY",
          status: "IDENTIFIED",
          created_at: new Date().toISOString(),
        }, 201),
      );

    render(<DiscoverView />);
    fireEvent.change(screen.getByLabelText("Opportunity query"), {
      target: { value: "HER2" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));

    const createButtons = await screen.findAllByRole("button", {
      name: "Create opportunity",
    });
    const firstCreateButton = createButtons[0];
    if (!firstCreateButton) throw new Error("Expected a Create opportunity button.");

    fireEvent.click(firstCreateButton);

    expect(await screen.findByText("Opportunity created for Asset A.")).toBeTruthy();
    expect(await screen.findByRole("button", { name: "Opportunity created" })).toBeTruthy();
    expect(fetch).toHaveBeenLastCalledWith(
      "/api/opportunities",
      expect.objectContaining({
        method: "POST",
        credentials: "same-origin",
        body: JSON.stringify({
          asset_id: "asset-a",
          notes: 'Discovered via query: "HER2"',
          priority: "medium",
        }),
      }),
    );
  });

  it("handles duplicate 409 response on Create opportunity gracefully", async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(jsonResponse(discoverResult))
      .mockResolvedValueOnce(
        jsonResponse({ detail: "Opportunity already exists for this asset." }, 409),
      );

    render(<DiscoverView />);
    fireEvent.change(screen.getByLabelText("Opportunity query"), {
      target: { value: "HER2" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));

    const createButton = (
      await screen.findAllByRole("button", { name: "Create opportunity" })
    )[0];
    if (!createButton) throw new Error("Expected a Create opportunity button.");

    fireEvent.click(createButton);

    expect(
      await screen.findByText("Opportunity for Asset A already exists."),
    ).toBeTruthy();
    expect(
      await screen.findByRole("button", { name: "Opportunity created" }),
    ).toBeTruthy();
  });

  it("downloads the complete discovery result as JSON", async () => {
    const blobUrl = "blob:discover-export";
    const createObjectURL = vi.fn((_blob: Blob) => blobUrl);
    const revokeObjectURL = vi.fn();
    vi.stubGlobal("URL", { createObjectURL, revokeObjectURL });
    const click = vi
      .spyOn(HTMLAnchorElement.prototype, "click")
      .mockImplementation(function (this: HTMLAnchorElement) {
        expect(document.body.contains(this)).toBe(true);
        expect(this.href).toBe(blobUrl);
        expect(this.download).toBe("discover-query-1.json");
      });

    vi.mocked(fetch).mockResolvedValueOnce(jsonResponse(discoverResult));
    render(<DiscoverView />);
    fireEvent.change(screen.getByLabelText("Opportunity query"), {
      target: { value: "HER2" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    await screen.findByText("Matched target HER2");
    fireEvent.click(screen.getByRole("button", { name: "Export results" }));

    const exportedBlob = createObjectURL.mock.calls[0]?.[0];
    if (!(exportedBlob instanceof Blob)) {
      throw new Error("Expected export to create a JSON Blob.");
    }
    const exportedText = await new Promise<string>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result));
      reader.onerror = () => reject(reader.error);
      reader.readAsText(exportedBlob);
    });
    expect(JSON.parse(exportedText)).toEqual(discoverResult);
    expect(click).toHaveBeenCalledOnce();
    expect(document.querySelector('a[download="discover-query-1.json"]')).toBeNull();
    await waitFor(() => expect(revokeObjectURL).toHaveBeenCalledWith(blobUrl));
  });

  it("renders unsupported criteria, conflicts, biomarker/CNS details, and excluded candidate reasons", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      jsonResponse({
        ...discoverResult,
        unsupported_criteria: ["ic50 potency ranking (unsupported numerical assay filter)"],
        conflicts: ["Conflicting stage filters: Phase 1 vs Approved"],
        candidates: [
          {
            ...discoverResult.candidates[0],
            clinical_evidence_status: "AVAILABLE",
            attributes: {
              target: "HER2",
              biomarker_profile: "HER2_MUTATION, HER2_EXON20_INSERTION",
              measured_cns_activity: "LIMITED",
              cns_exposure: "LIMITED",
              predicted_cns_potential: "UNAVAILABLE",
            },
          },
        ],
        excluded_candidates: [
          {
            asset_id: "tucatinib",
            name: "Tucatinib",
            failed_reasons: ["No HER2_MUTATION activity recorded"],
            matched_reasons: ["Matched target HER2"],
          },
        ],
      }),
    );

    render(<DiscoverView />);
    fireEvent.change(screen.getByLabelText("Opportunity query"), {
      target: { value: "HER2-mutant Phase 1 approved sorted by IC50" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));

    expect(
      await screen.findByText(/ic50 potency ranking/i),
    ).toBeTruthy();
    expect(
      screen.getByText(/Conflicting stage filters: Phase 1 vs Approved/i),
    ).toBeTruthy();
    expect(
      screen.getByText("HER2_MUTATION, HER2_EXON20_INSERTION"),
    ).toBeTruthy();
    expect(
      screen.getByText(/No HER2_MUTATION activity recorded/i),
    ).toBeTruthy();
  });
});
