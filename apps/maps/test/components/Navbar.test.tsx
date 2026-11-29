import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import Navbar from "@/components/Navbar";
import type { User } from "@/lib/types";

const baseUser: User = {
  id: 1,
  email: "user@example.com",
  name: "Test",
  role: "pm",
  created_at: "2026-01-01T00:00:00Z",
};

describe("Navbar", () => {
  it("renders PM links", () => {
    render(<Navbar user={baseUser} />);
    expect(screen.getByText("My Estimates")).toBeInTheDocument();
    expect(screen.getByText("New Estimate")).toBeInTheDocument();
  });

  it("renders approver links", () => {
    render(<Navbar user={{ ...baseUser, role: "approver" }} />);
    expect(screen.getByText("Inbox")).toBeInTheDocument();
    expect(screen.queryByText("My Estimates")).not.toBeInTheDocument();
  });

  it("renders admin links", () => {
    render(<Navbar user={{ ...baseUser, role: "admin" }} />);
    expect(screen.getByText("Users")).toBeInTheDocument();
  });

  it("displays the user email and sign out button", () => {
    render(<Navbar user={baseUser} />);
    expect(screen.getByText("user@example.com")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /sign out/i })).toBeInTheDocument();
  });
});
