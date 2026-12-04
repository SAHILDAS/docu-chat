import { afterEach, describe, expect, it, vi } from "vitest";
import { api, citationPattern } from "./api";

afterEach(() => vi.unstubAllGlobals());

describe("DocuChat client", () => {
  it("sends scoped chat settings as JSON and decodes the answer", async () => {
    const fetch = vi
      .fn()
      .mockResolvedValue(new Response('{"text":"answer [S1]"}'));
    vi.stubGlobal("fetch", fetch);
    expect(
      await api("/conversations/id/messages", "POST", {
        question: "Policy?",
        top_k: 3,
      }),
    ).toEqual({ text: "answer [S1]" });
    expect(fetch).toHaveBeenCalledWith("/api/v1/conversations/id/messages", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: '{"question":"Policy?","top_k":3}',
    });
  });

  it("lets the browser supply the multipart boundary", async () => {
    const fetch = vi
      .fn()
      .mockResolvedValue(new Response('{"status":"indexed"}'));
    vi.stubGlobal("fetch", fetch);
    const form = new FormData();
    form.set("file", new Blob(["policy"]), "policy.txt");
    expect(await api("/knowledge-bases/id/documents", "POST", form)).toEqual({
      status: "indexed",
    });
    expect(fetch).toHaveBeenCalledWith("/api/v1/knowledge-bases/id/documents", {
      method: "POST",
      headers: undefined,
      body: form,
    });
  });

  it("surfaces server errors and safely parses a no-content operation", async () => {
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(
        new Response('{"detail":"Upload failed"}', { status: 422 }),
      )
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetch);
    await expect(api("/error")).rejects.toThrow("Upload failed");
    expect(await api("/documents/id", "DELETE")).toBeUndefined();
  });

  it("identifies exact citation markers", () => {
    expect(
      "Answer [S1], source [S13] and [other].".split(citationPattern),
    ).toEqual(["Answer ", "[S1]", ", source ", "[S13]", " and [other]."]);
  });
});
