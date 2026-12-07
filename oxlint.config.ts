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
    // END kept off

    "@nkzw/no-instanceof": "off",
    eqeqeq: "off",
    "import/consistent-type-specifier-style": "off",
    "import/export": "off",
    "import/no-namespace": "off",
    "no-console": "off",
    "no-empty": "off",
    "no-promise-executor-return": "off",
    "no-useless-assignment": "off",
    "quality/no-array-filter-map": "off",
    "quality/no-chained-type-assertions": "off",
    "quality/no-conditional-empty-object-spread": "off",
    "quality/no-known-value-widening": "off",
    "quality/no-unsafe-dictionary-type": "off",
    "react/button-has-type": "off",
    "react/immutability": "off",
    "react/incompatible-library": "off",
    "react/no-unescaped-entities": "off",
    "react/purity": "off",
    "react/set-state-in-effect": "off",
    "typescript/await-thenable": "off",
    "typescript/consistent-type-imports": "off",
    "typescript/no-duplicate-type-constituents": "off",
    "typescript/no-floating-promises": "off",
    "typescript/no-import-type-side-effects": "off",
    "typescript/no-misused-promises": "off",
    "typescript/no-non-null-assertion": "off",
    "typescript/no-unnecessary-type-assertion": "off",
    "typescript/no-unsafe-argument": "off",
    "typescript/no-unsafe-assignment": "off",
    "typescript/no-unsafe-call": "off",
    "typescript/no-unsafe-member-access": "off",
    "typescript/no-unsafe-return": "off",
    "typescript/no-unsafe-type-assertion": "off",
    "typescript/use-unknown-in-catch-callback-variable": "off",
    "unicorn/catch-error-name": "off",
    "unicorn/consistent-function-scoping": "off",
    "unicorn/no-hex-escape": "off",
    "unicorn/numeric-separators-style": "off",
    "unicorn/prefer-at": "off",
    "unicorn/prefer-node-protocol": "off",
    "unicorn/prefer-number-properties": "off",
    "unicorn/prefer-set-has": "off",
    "unicorn/prefer-string-raw": "off",
    "unicorn/prefer-string-replace-all": "off",
    "unicorn/text-encoding-identifier-case": "off",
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
    // Temporary baseline: the preset re-enables this for TypeScript files.
    {
      files: ["**/*.ts", "**/*.tsx", "**/*.mts", "**/*.cts"],
      rules: { "typescript/no-floating-promises": "off" },
    },
  ],
});
