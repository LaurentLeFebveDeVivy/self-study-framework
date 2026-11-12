import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import tseslint from "typescript-eslint";

const PUSHED = "reviews|card_flags|change_requests|outbox";
const WRITES = "put|add|update|delete|clear|bulkPut|bulkAdd|bulkDelete|bulkUpdate|modify";

export default tseslint.config(
  {
    ignores: [
      "dist",
      "dev-dist",
      ".e2e-dist",
      "playwright-report",
      "test-results",
      "src/api/schema.gen.ts",
    ],
  },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    files: ["src/**/*.{ts,tsx}"],
    plugins: { "react-hooks": reactHooks },
    rules: {
      ...reactHooks.configs.recommended.rules,
      "no-restricted-syntax": [
        "error",
        {
          selector: `CallExpression[callee.object.object.name='db'][callee.object.property.name=/^(${PUSHED})$/][callee.property.name=/^(${WRITES})$/]`,
          message:
            "Pushed tables are written only through db/syncStore.ts, so no change escapes the outbox.",
        },
        {
          selector: `CallExpression[callee.object.object.name='db'][callee.object.property.name='cards'][callee.property.name=/^(${WRITES})$/]`,
          message: "Cards come only from the server, through sync/engine.ts.",
        },
      ],
    },
  },
  {
    files: ["src/db/syncStore.ts", "src/sync/engine.ts", "src/**/*.test.ts", "src/test/**"],
    rules: { "no-restricted-syntax": "off" },
  },
);
