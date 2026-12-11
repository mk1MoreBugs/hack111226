import coreWebVitals from "eslint-config-next/core-web-vitals";
import typescriptConfig from "eslint-config-next/typescript";

const configs = [...coreWebVitals, ...typescriptConfig];

export default [
  ...configs,
  {
    ignores: ["node_modules/**", ".next/**"],
  },
];
