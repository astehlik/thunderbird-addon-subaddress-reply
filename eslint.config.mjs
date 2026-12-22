import js from "@eslint/js";
import globals from "globals";

export default [
    { ignores: ["lib/", "work/"] },
    js.configs.recommended,
    {
        files: ["background.js"],
        languageOptions: {
            sourceType: "script",
            globals: { ...globals.browser, browser: "readonly", emailAddresses: "readonly", messenger: "readonly" },
        },
    },
    {
        files: ["tests/reply.js"],
        languageOptions: {
            sourceType: "script",
            globals: { ChromeUtils: "readonly", Ci: "readonly", Services: "readonly", window: "readonly" },
        },
    },
];
