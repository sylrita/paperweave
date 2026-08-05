import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { extractMarkdownHeadings, MarkdownRenderer } from "./MarkdownRenderer";

const markdown = `# Core Idea

This is **important**.

| A | B |
| - | - |
| x | y |

$$E = mc^2$$
`;

describe("MarkdownRenderer", () => {
  it("renders markdown with section navigation", () => {
    render(<MarkdownRenderer markdown={markdown} showNavigation />);

    expect(screen.getByRole("heading", { name: "Core Idea" })).toBeInTheDocument();
    expect(screen.getByText("important")).toBeInTheDocument();
    expect(screen.getByText("x")).toBeInTheDocument();
    expect(screen.getAllByText(/E/).length).toBeGreaterThan(0);

    const nav = screen.getByRole("navigation", { name: "Sections" });
    expect(within(nav).getByRole("link", { name: "Core Idea" })).toHaveAttribute("href", "#core-idea");
  });

  it("extracts stable heading ids", () => {
    expect(extractMarkdownHeadings("# Core Idea\n\n## Method & Results")).toEqual([
      { id: "core-idea", text: "Core Idea", depth: 1 },
      { id: "method-results", text: "Method & Results", depth: 2 },
    ]);
  });
});
