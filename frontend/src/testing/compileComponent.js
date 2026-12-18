// Test helper (not a test file): compile a .jsx component with
// Rolldown (shipped with Vite) so node:test can render it to HTML.
import { mkdtempSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

import { rolldown } from "rolldown";

const require = createRequire(import.meta.url);

export const REACT_URL = pathToFileURL(require.resolve("react")).href;

// shared: {specifier: absolute file URL} for modules that must be the
// same instance as the test's own import (e.g. a shared store).
export async function compileComponent(entryPath, shared = {}) {
  return (await compileModule(entryPath, shared)).default;
}

// The whole compiled module, for named exports.
export async function compileModule(entryPath, shared = {}) {
  const externals = {
    react: REACT_URL,
    "react/jsx-runtime": pathToFileURL(require.resolve("react/jsx-runtime")).href,
    ...shared,
  };

  const bundle = await rolldown({
    input: entryPath,
    external: (id) => id in externals,
    transform: { jsx: { runtime: "automatic" } },
    logLevel: "silent",
  });
  // One module even when the component lazy-loads another (React.lazy):
  // the lazy part is bundled in, so tests can render it without a server.
  const { output } = await bundle.generate({ format: "esm", inlineDynamicImports: true });

  let code = output[0].code;
  for (const [specifier, url] of Object.entries(externals)) {
    code = code.replaceAll(`from "${specifier}"`, `from "${url}"`);
  }

  if (/from "(?!file:)/.test(code)) {
    throw new Error("An import was not rewritten");
  }

  const file = join(mkdtempSync(join(tmpdir(), "component-")), "component.mjs");
  writeFileSync(file, code);
  return import(pathToFileURL(file).href);
}

export function renderToHtml(Component, props, ...children) {
  const { createElement } = require("react");
  const { renderToStaticMarkup } = require("react-dom/server");
  return renderToStaticMarkup(createElement(Component, props, ...children));
}
