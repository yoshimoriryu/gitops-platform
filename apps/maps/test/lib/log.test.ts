import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { log, logActionError, serializeError } from "@/lib/log";

function capture() {
  const lines: string[] = [];
  const spy = vi.spyOn(process.stdout, "write").mockImplementation(((chunk: unknown) => {
    lines.push(String(chunk));
    return true;
  }) as typeof process.stdout.write);
  return { lines, spy };
}

describe("log", () => {
  const prev = process.env.LOG_LEVEL;
  beforeEach(() => {
    process.env.LOG_LEVEL = "debug";
  });
  afterEach(() => {
    process.env.LOG_LEVEL = prev;
    vi.restoreAllMocks();
  });

  it("writes one JSON object per line with the shared field names", () => {
    const { lines } = capture();
    log.info("hello", { k: "v", n: 1 });
    expect(lines).toHaveLength(1);
    const obj = JSON.parse(lines[0]);
    expect(obj).toMatchObject({ level: "info", service: "maps", msg: "hello", k: "v", n: 1 });
    expect(typeof obj.ts).toBe("string");
    expect(obj).not.toHaveProperty("trace_id"); // no active span in tests
    expect(lines[0].endsWith("\n")).toBe(true);
  });

  it("drops lines below LOG_LEVEL", () => {
    process.env.LOG_LEVEL = "warn";
    const { lines } = capture();
    log.info("nope");
    log.debug("nope");
    log.warn("yes");
    expect(lines).toHaveLength(1);
    expect(JSON.parse(lines[0]).level).toBe("warn");
  });

  it("serializes errors with status when present", () => {
    const err = Object.assign(new Error("boom"), { status: 404 });
    expect(serializeError(err)).toMatchObject({ name: "Error", message: "boom", status: 404 });
    expect(serializeError("str")).toEqual({ name: "Error", message: "str" });
  });

  it("logActionError uses warn for 4xx and error otherwise", () => {
    const { lines } = capture();
    logActionError("a", Object.assign(new Error("nope"), { status: 403 }));
    logActionError("b", new Error("kaboom"));
    expect(lines.map((l) => JSON.parse(l).level)).toEqual(["warn", "error"]);
    expect(JSON.parse(lines[1])).toMatchObject({ action: "b", err: { message: "kaboom" } });
  });
});
