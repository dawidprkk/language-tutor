import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { generateApiTypes, OUTPUT_PATH } from "../scripts/generate-api-types.mjs";

describe("api-types.ts", () => {
  it("is up to date with openapi.json (run `npm run gen:api` if this fails)", async () => {
    const generated: string = await generateApiTypes();
    expect(readFileSync(OUTPUT_PATH, "utf8")).toBe(generated);
  });
});
