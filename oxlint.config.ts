import cloudflare from "@cloudflare/oxlint-config";
import { defineConfig } from "oxlint";

export default defineConfig({
  extends: [cloudflare],
  // Kept off: eslint-disable comments here serve the Next.js ESLint pass
  // (`pnpm --filter web lint`), which still runs; Oxlint sees them as unused.
  options: { reportUnusedDisableDirectives: "off" },
  env: cloudflare.env,
  ignorePatterns: [
    ...cloudflare.ignorePatterns,
    "**/node_modules/**",
    "**/dist/**",
    "**/build/**",
    "**/.next/**",
    "**/.venv/**",
    "**/staticfiles/**",
    ".claude/**",
    ".superpowers/**",
    ".backups/**",
    "database/**",
    "platform/**",
    "logs/**",
    "vercel_env/**",
    "**/.hr-migration-data/**",
  ],
  // Temporary baseline: rules that fail on main today. Each is evaluated in
  // its own follow-up commit (enabled with fixes, or kept off with a reason).
  rules: {
    // Carried forward from the old Biome linter; the preset leaves these off.
    "no-array-constructor": "error",
    "typescript/no-namespace": "error",
    "import/no-commonjs": "error",

    // Kept off on purpose (reason beside each rule).
    // The codebase writes T[] throughout (360 sites); Array<T> would be churn
    // with no safety gain.
    "typescript/array-type": "off",
    // Its fix needs ES2025 iterator helpers (.values().filter().map()), which
    // the Capacitor Android WebView may lack; the flagged lists are a few
    // items long.
    "quality/no-array-filter-map": "off",
    // Every flagged check narrows a same-realm class (File uploads,
    // ApiRequestError, Error); instanceof is the right tool here.
    "@nkzw/no-instanceof": "off",
    // packages/ui (shadcn) and apps/mobile import React and Radix primitives
    // as namespaces (import * as React); that is the upstream convention.
    "import/no-namespace": "off",
    // apps/web is already checked by the Next.js ESLint pass (react-hooks/set-
    // state-in-effect), with a justification at each site. The mobile hits are
    // load-on-mount fetches; revisit when mobile moves to TanStack Query.
    // Needs maintainer review.
    "react/set-state-in-effect": "off",
    // Flags Record<string, unknown> at JSON boundaries (45 sites). The fix is
    // typed API models, which belongs with adopting @bop/shared-types in web,
    // not a lint pass. Needs maintainer review.
    "quality/no-unsafe-dictionary-type": "off",
    // Flags annotated literals such as Record<string, string> headers (29
    // sites); fixing them is churn with no behavior gain.
    "quality/no-known-value-widening": "off",
    // About 1,180 hits in total across the no-unsafe-* family, nearly all from
    // untyped JSON (res.json(), djangoFetch) at API boundaries. Enable after
    // the web client adopts typed models (@bop/shared-types or OpenAPI-
    // generated types). Needs maintainer review.
    "typescript/no-unsafe-member-access": "off",
    // About 1,180 hits in total across the no-unsafe-* family, nearly all from
    // untyped JSON (res.json(), djangoFetch) at API boundaries. Enable after
    // the web client adopts typed models (@bop/shared-types or OpenAPI-
    // generated types). Needs maintainer review.
    "typescript/no-unsafe-assignment": "off",
    // About 1,180 hits in total across the no-unsafe-* family, nearly all from
    // untyped JSON (res.json(), djangoFetch) at API boundaries. Enable after
    // the web client adopts typed models (@bop/shared-types or OpenAPI-
    // generated types). Needs maintainer review.
    "typescript/no-unsafe-type-assertion": "off",
    // About 1,180 hits in total across the no-unsafe-* family, nearly all from
    // untyped JSON (res.json(), djangoFetch) at API boundaries. Enable after
    // the web client adopts typed models (@bop/shared-types or OpenAPI-
    // generated types). Needs maintainer review.
    "typescript/no-unsafe-argument": "off",
    // About 1,180 hits in total across the no-unsafe-* family, nearly all from
    // untyped JSON (res.json(), djangoFetch) at API boundaries. Enable after
    // the web client adopts typed models (@bop/shared-types or OpenAPI-
    // generated types). Needs maintainer review.
    "typescript/no-unsafe-call": "off",
    // About 1,180 hits in total across the no-unsafe-* family, nearly all from
    // untyped JSON (res.json(), djangoFetch) at API boundaries. Enable after
    // the web client adopts typed models (@bop/shared-types or OpenAPI-
    // generated types). Needs maintainer review.
    "typescript/no-unsafe-return": "off",
    // END kept off
  },
  overrides: [
    {
      files: ["**/scripts/**/*.js", "**/*.cjs"],
      rules: { "import/no-commonjs": "off" },
    },
    {
      files: ["apps/web/src/components/charts/**"],
      rules: { "typescript/no-explicit-any": "off" },
    },
    // The icon and chart gates re-export CommonJS packages; Oxlint can't see
    // their named exports and reports `export *` as empty.
    {
      files: ["packages/icons/src/index.ts", "packages/charts/src/index.ts"],
      rules: { "import/export": "off" },
    },
    // React Compiler rules: only apps/mobile enables the compiler (app.json
    // reactCompiler); apps/web and packages/ui don't, so these stay off there.
    {
      files: ["apps/web/**", "packages/**"],
      rules: { "react/purity": "off", "react/incompatible-library": "off" },
    },
    // React Native's FormData takes { uri, name, type } file parts, which the
    // DOM typings only accept through `as unknown as Blob`.
    {
      files: ["apps/mobile/src/lib/**"],
      rules: { "quality/no-chained-type-assertions": "off" },
    },
    // Logging is the job here: CLI scripts print progress, and API routes log
    // upstream failures to the server log.
    {
      files: ["scripts/**", "apps/*/scripts/**", "apps/web/src/app/api/**"],
      rules: { "no-console": "off" },
    },
    // React event props may be async; handlers catch their own rejections.
    {
      files: ["**/*.tsx"],
      rules: {
        "typescript/no-misused-promises": ["error", { checksVoidReturn: { attributes: false } }],
      },
    },
  ],
});
