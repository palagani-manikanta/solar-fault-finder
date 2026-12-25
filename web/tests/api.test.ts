import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { api, postJson } from "../lib/api";

const answer = (status: number, body: unknown = {}) => new Response(JSON.stringify(body), { status });
const fetchMock = vi.fn();

beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal("fetch", fetchMock.mockReset());
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it("waits for a sleeping server", async () => {
  fetchMock.mockResolvedValueOnce(answer(502)).mockResolvedValueOnce(answer(500)).mockResolvedValueOnce(answer(200, { ok: 1 }));
  const result = api("/systems");
  await vi.runAllTimersAsync();
  expect(await result).toEqual({ ok: 1 });
});

it("gives up in the end", async () => {
  fetchMock.mockImplementation(async () => answer(502));
  const result = expect(api("/systems")).rejects.toThrow("Something went wrong");
  await vi.runAllTimersAsync();
  await result;
  expect(fetchMock).toHaveBeenCalledTimes(6);
});

it("never sends something twice", async () => {
  fetchMock.mockResolvedValue(answer(502));
  await expect(postJson("/systems", { name: "Roof" })).rejects.toThrow();
  expect(fetchMock).toHaveBeenCalledTimes(1);
});
