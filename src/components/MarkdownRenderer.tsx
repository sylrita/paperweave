import ReactMarkdown from "react-markdown";
import rehypeKatex from "rehype-katex";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import "katex/dist/katex.min.css";

export interface MarkdownHeading {
  id: string;
  text: string;
  depth: number;
}

interface MarkdownRendererProps {
  markdown: string;
  showNavigation?: boolean;
  navigationLabel?: string;
}

export function slugifyHeading(text: string): string {
  const slug = text
    .toLowerCase()
    .replace(/[^a-z0-9\u4e00-\u9fa5]+/g, "-")
    .replace(/^-+|-+$/g, "");
  return slug || "section";
}

export function extractMarkdownHeadings(markdown: string): MarkdownHeading[] {
  const usedIds = new Map<string, number>();
  return markdown
    .split("\n")
    .map((line) => /^(#{1,3})\s+(.+?)\s*$/.exec(line))
    .filter((match): match is RegExpExecArray => match !== null)
    .map((match) => {
      const text = match[2].replace(/[*_`[\]()]/g, "").trim();
      const baseId = slugifyHeading(text);
      const seen = usedIds.get(baseId) ?? 0;
      usedIds.set(baseId, seen + 1);
      return {
        id: seen === 0 ? baseId : `${baseId}-${seen + 1}`,
        text,
        depth: match[1].length,
      };
    });
}

export function MarkdownRenderer({ markdown, showNavigation = false, navigationLabel = "Sections" }: MarkdownRendererProps) {
  const headings = extractMarkdownHeadings(markdown);
  const headingIds = [...headings];

  function nextHeadingId(fallbackText: string): string {
    return headingIds.shift()?.id ?? slugifyHeading(fallbackText);
  }

  return (
    <div className={showNavigation && headings.length > 0 ? "markdown-layout" : "markdown-layout single"}>
      {showNavigation && headings.length > 0 && (
        <nav className="markdown-nav" aria-label={navigationLabel}>
          <ol>
            {headings.map((heading) => (
              <li key={heading.id} className={`depth-${heading.depth}`}>
                <a href={`#${heading.id}`}>{heading.text}</a>
              </li>
            ))}
          </ol>
        </nav>
      )}
      <article className="markdown-reader">
        <ReactMarkdown
          remarkPlugins={[remarkGfm, remarkMath]}
          rehypePlugins={[rehypeKatex]}
          components={{
            h1({ children }) {
              const text = String(children);
              return <h1 id={nextHeadingId(text)}>{children}</h1>;
            },
            h2({ children }) {
              const text = String(children);
              return <h2 id={nextHeadingId(text)}>{children}</h2>;
            },
            h3({ children }) {
              const text = String(children);
              return <h3 id={nextHeadingId(text)}>{children}</h3>;
            },
            img({ alt, src }) {
              return <img alt={alt ?? ""} src={src ?? ""} loading="lazy" />;
            },
          }}
        >
          {markdown}
        </ReactMarkdown>
      </article>
    </div>
  );
}
