import js from "@eslint/js";
import globals from "globals";

export default [
    { ignores: ["work/"] },
    js.configs.recommended,
    {
        files: ["background.js"],
        languageOptions: {
            sourceType: "module",
            globals: { ...globals.browser, browser: "readonly", messenger: "readonly" },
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
