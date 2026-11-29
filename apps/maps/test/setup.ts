import "@testing-library/jest-dom/vitest";
import { vi } from "vitest";

// Mock next/navigation hooks used by client components.
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
}));

// Keep structured log lines out of test output unless a test opts in.
process.env.LOG_LEVEL ??= "silent";
