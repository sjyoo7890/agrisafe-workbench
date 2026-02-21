import { render, screen } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import StatusBadge from "../StatusBadge";

describe("StatusBadge", () => {
  it("renders completed status", () => {
    render(<StatusBadge status="completed" />);
    expect(screen.getByText(/completed/i)).toBeInTheDocument();
  });

  it("renders running status", () => {
    render(<StatusBadge status="running" />);
    expect(screen.getByText(/running/i)).toBeInTheDocument();
  });

  it("renders failed status", () => {
    render(<StatusBadge status="failed" />);
    expect(screen.getByText(/failed/i)).toBeInTheDocument();
  });

  it("renders with small size", () => {
    const { container } = render(<StatusBadge status="ready" size="small" />);
    expect(container.firstChild).toBeInTheDocument();
  });

  it("renders unknown status gracefully", () => {
    render(<StatusBadge status="unknown_status" />);
    expect(screen.getByText(/unknown_status/i)).toBeInTheDocument();
  });
});
