import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiError, postureColor, postureLabel, sumCounts } from "./api";
import type { Overview } from "./types";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("presentation helpers", () => {
  it("maps posture to distinct colors", () => {
    expect(postureColor("GREEN")).toBe("#1a7f37");
    expect(postureColor("AMBER")).toBe("#bf8700");
    expect(postureColor("RED")).toBe("#cf222e");
  });

  it("maps posture to human labels", () => {
    expect(postureLabel("GREEN")).toMatch(/nominal/i);
    expect(postureLabel("RED")).toMatch(/critical/i);
  });

  it("sums count maps", () => {
    expect(sumCounts({ LOW: 1, HIGH: 2, CRITICAL: 3 })).toBe(6);
    expect(sumCounts({})).toBe(0);
  });
});

describe("api client", () => {
  it("parses overview JSON", async () => {
    const overview: Overview = {
      posture: "AMBER",
      fleet: {
        total: 2,
        counts: { healthy: 1, degraded: 1, down: 0, stale: 0 },
        healthyRatio: 0.5,
        agents: [],
      },
      threats: { active: 0, bySeverity: {}, alerts: [] },
      compliance: { total: 0, byStatus: {}, failing: [] },
      risk: { total: 0, byLevel: {}, risks: [] },
    };
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify(overview), { status: 200 })),
    );
    const result = await api.overview();
    expect(result.posture).toBe("AMBER");
    expect(result.fleet.total).toBe(2);
  });

  it("throws ApiError on non-2xx", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response("nope", { status: 503 })),
    );
    await expect(api.health()).rejects.toBeInstanceOf(ApiError);
  });

  it("posts graph search with the query body", async () => {
    const fetchMock = vi.fn(
      async () =>
        new Response(
          JSON.stringify({ query: "absa", mode: "lexical", count: 0, results: [] }),
          { status: 200 },
        ),
    );
    vi.stubGlobal("fetch", fetchMock);
    const res = await api.graphSearch("absa", 5);
    expect(res.mode).toBe("lexical");
    const [, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body as string)).toEqual({ query: "absa", limit: 5 });
  });

  it("revokes only the KoreNet session token on logout", async () => {
    sessionStorage.setItem("gadget.session.accessToken", "korenet-jwt");
    const fetchMock = vi.fn(async () => new Response("{}", { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    await api.logout();
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/session/logout");
    expect((init.headers as Record<string, string>).authorization).toBe("Bearer korenet-jwt");
    sessionStorage.clear();
  });
});
