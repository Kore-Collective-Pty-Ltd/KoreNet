import { readFileSync } from "node:fs";
import { join } from "node:path";

describe("mcp go-live preflight config repair image", () => {
  it("packages the repair script in the runtime image", () => {
    const dockerfile = readFileSync(
      join(__dirname, "..", "Dockerfile"),
      "utf8",
    );

    expect(dockerfile).toContain(
      "COPY Scripts/rb_mcp_golive_preflight_config_repair_001.py ./Scripts/rb_mcp_golive_preflight_config_repair_001.py",
    );
  });
});
