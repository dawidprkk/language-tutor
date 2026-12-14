import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("next/server", () => ({ connection: async () => {} }));

import { LanguageList } from "./language-list";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("LanguageList", () => {
  it("shows an error message when the API is unreachable", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        throw new TypeError("fetch failed");
      }),
    );
    const el = (await LanguageList()) as { props: { role?: string; children?: unknown } };
    expect(el.props.role).toBe("alert");
    expect(el.props.children).toBe("Could not load languages. Please try again later.");
  });

  it("shows an error message when the API returns 500", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response("{}", { status: 500 })),
    );
    const el = (await LanguageList()) as { props: { role?: string } };
    expect(el.props.role).toBe("alert");
  });

  it("renders a list item per language on success", async () => {
    const body = [{ code: "es", name: "Spanish", native_name: "Español" }];
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify(body), { status: 200 })),
    );
    const el = (await LanguageList()) as { type: string; props: { children: unknown[] } };
    expect(el.type).toBe("ul");
    expect(el.props.children).toHaveLength(1);
  });
});
