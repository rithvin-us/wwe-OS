"use client";

import { useTheme } from "next-themes";
import { useEffect, useId, useState } from "react";

/**
 * Renders a Mermaid diagram written in a page. Charts are authored in this
 * repo, never user input, and Mermaid runs with securityLevel "strict".
 */
export function Mermaid({ chart }: { chart: string }) {
  const id = `mermaid-${useId().replaceAll(/[^a-zA-Z0-9]/g, "")}`;
  const { resolvedTheme } = useTheme();
  const [svg, setSvg] = useState("");

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      const { default: mermaid } = await import("mermaid");
      mermaid.initialize({
        startOnLoad: false,
        securityLevel: "strict",
        theme: resolvedTheme === "dark" ? "dark" : "neutral",
        fontFamily: "inherit",
      });
      const result = await mermaid.render(id, chart.trim());
      if (!cancelled) {
        setSvg(result.svg);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [chart, id, resolvedTheme]);

  return (
    <div
      className="not-prose my-6 flex min-h-24 justify-center overflow-x-auto rounded-lg border bg-fd-card p-4 [&_svg]:h-auto [&_svg]:max-w-full"
      // SVG from Mermaid (strict mode), rendering a chart authored in this repo.
      dangerouslySetInnerHTML={{ __html: svg }}
    />
  );
}
