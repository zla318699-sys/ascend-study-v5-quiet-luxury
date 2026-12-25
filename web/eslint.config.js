import js from "@eslint/js";
import hooks from "eslint-plugin-react-hooks";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist", "dev-dist", "src/api/v1.d.ts", "playwright-report", "test-results"] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  hooks.configs.flat.recommended,
  {
    files: ["**/*.{ts,tsx}"],
    rules: {
      "@typescript-eslint/no-unused-vars": ["error", { argsIgnorePattern: "^_", varsIgnorePattern: "^_" }],
      "@typescript-eslint/consistent-type-imports": "error",
      eqeqeq: "error",
      "no-console": ["error", { allow: ["error"] }],
      "no-restricted-globals": [
        "error",
        { name: "confirm", message: "Use the Confirm dialog." },
        "alert",
        { name: "localStorage", message: "Only app/appearance.ts may store anything, and only the look." },
        { name: "sessionStorage", message: "Nothing about a learner is kept in the browser." },
        { name: "indexedDB", message: "Nothing about a learner is kept in the browser." },
      ],
      "no-restricted-properties": [
        "error",
        { object: "window", property: "localStorage", message: "Only app/appearance.ts may store anything, and only the look." },
      ],
    },
  },
  { files: ["src/app/appearance.ts"], rules: { "no-restricted-globals": "off" } },
  { files: ["scripts/**", "design/**", "public/**", "eslint.config.js"], languageOptions: { globals: { console: "readonly", process: "readonly", URL: "readonly", document: "readonly", localStorage: "readonly", matchMedia: "readonly" } } },
);
