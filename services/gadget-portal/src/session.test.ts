import { afterEach, describe, expect, it } from "vitest";
import { accessTokenFrom, clearSession, hasSession, sessionHeaders, setSession } from "./session";
import { errorMessage } from "./audit";
import { ApiError } from "./api";

afterEach(() => clearSession());

describe("session", () => {
  it("adds a bearer header only while signed in", () => {
    expect(sessionHeaders()).toEqual({});
    setSession("tok");
    expect(hasSession()).toBe(true);
    expect(sessionHeaders()).toEqual({ authorization: "Bearer tok" });
    clearSession();
    expect(sessionHeaders()).toEqual({});
  });

  it("reads access_token from the login response", () => {
    expect(accessTokenFrom({ access_token: "a", refresh_token: "r" })).toBe("a");
    expect(accessTokenFrom({})).toBeNull();
    expect(accessTokenFrom(null)).toBeNull();
  });

  it("formats ApiError with status and correlation id", () => {
    expect(errorMessage(new ApiError("GET /x failed", 503, "cid"))).toBe("GET /x failed (503, correlationId cid)");
  });
});
