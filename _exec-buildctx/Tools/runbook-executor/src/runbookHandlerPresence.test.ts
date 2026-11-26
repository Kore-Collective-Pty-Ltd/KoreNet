import { readFileSync } from "node:fs";
import { join } from "node:path";

const INDEX = readFileSync(join(__dirname, "index.ts"), "utf8");

/**
 * A runbook whose handler was never copied into the image stays registered and
 * executable, and only fails when python is handed a path that is not there —
 * after the confirmation phrase and PNR preflight have already been satisfied.
 * The guard has to sit at the spawn, because the registry does not know the path.
 */
describe("runbook handler presence gate", () => {
  it("guards every python handler spawn", () => {
    const lines = INDEX.split(/\r?\n/);
    const unguarded: string[] = [];

    lines.forEach((line, i) => {
      if (!/spawnSync\('python',\s*\[/.test(line)) return;
      const preceding = lines.slice(Math.max(0, i - 4), i).join("\n");
      if (!preceding.includes("assertHandlerPresent(")) {
        unguarded.push(`L${i + 1}: ${line.trim()}`);
      }
    });

    expect(unguarded).toEqual([]);
  });

  it("resolves presence against the running image, not the source tree", () => {
    // Every handler exists in the repository, so a repo-side check always passes
    // and would report these runbooks executable inside an image that lacks them.
    expect(INDEX).toContain("function handlerPresent(scriptPath: string): boolean");
    expect(INDEX).toMatch(/return fs\.existsSync\(scriptPath\)/);
  });

  it("refuses with a reason that does not read as a build failure", () => {
    expect(INDEX).toContain("is INERT in this image");
    expect(INDEX).toContain("changes the gating posture");
  });

  it("treats an unreadable path as absent rather than throwing", () => {
    const fn = INDEX.slice(
      INDEX.indexOf("function handlerPresent"),
      INDEX.indexOf("function assertHandlerPresent"),
    );
    expect(fn).toContain("catch");
    expect(fn).toMatch(/return false/);
  });
});
