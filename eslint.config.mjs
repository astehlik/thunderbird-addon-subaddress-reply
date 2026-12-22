import js from "@eslint/js";
import globals from "globals";

export default [
    { ignores: ["work/"] },
    js.configs.recommended,
    {
        files: ["*.js"],
        languageOptions: {
            sourceType: "module",
            globals: { ...globals.browser, browser: "readonly", messenger: "readonly" },
        },
    },
    {
        files: ["tests/*.js"],
        languageOptions: {
            sourceType: "script",
            globals: {
                ChromeUtils: "readonly",
                Cc: "readonly",
                Ci: "readonly",
                Services: "readonly",
                WebExtensionPolicy: "readonly",
                window: "readonly",
            },
        },
        rules: { "no-unused-vars": ["error", { vars: "local" }] },
    },
];
