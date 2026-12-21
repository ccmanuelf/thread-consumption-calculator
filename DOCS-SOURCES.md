# Docs sources

Where to check a third-party API before relying on it: the version this app pins, the installed code for that version,
and its official docs. Read it when the rule in `CLAUDE.md` applies (a new dependency, a major bump, an API not used
here yet, or an error about a signature or an argument), not on every import.

Order of trust: the manifest or lockfile names the version; the installed declarations, signatures or source for that
version say what the code does; a small throwaway test settles a doubt (never committed, its files deleted after); the
docs say what was intended. Where the docs and the installed code disagree, the installed code wins. No external
indexing service.

## Keeping it in step

A pull request that adds a direct dependency, removes one, or moves one to a new major version (a new minor one, for a
0.x version) updates its row here in the same pull request. `frontend/tests/unit/docs-sources.test.ts` reads this file
and the manifests (`frontend/package.json`, `backend/requirements.in`, `backend/requirements-dev.in`) and fails when:

- a direct dependency has no row under *Dependencies* and none under *Exempt*;
- a row names a package its manifest no longer has, or a manifest it does not read;
- a dependency's major version (minor, for 0.x) differs from its row's *Checked at*, or its version is a range the
  test can't read as one version;
- a row under *Dependencies* has no https docs address, or a row under *Exempt* has no reason;
- a manifest line can't be read, or an `-r` or `-c` line names a file the test does not read;
- a table row does not end with `|`.

When it fails, check the package as *How to check* says, then add or fix its row and set *Checked at* to the version
pinned. A new manifest is added to the test and to the list above in the same pull request. *Toolchains and vendored
code* is not tested: update it by hand when a toolchain pin moves.

Docs addresses come from each package's own metadata at the version in *Checked at*: `homepage` in its `package.json`
on npm, `project_urls` on PyPI (Documentation where it is given, otherwise Homepage). Read on 2026-11-19 from the npm
registry and PyPI (`vite` and `vue-i18n` on 2026-12-21, from the same metadata in their installed packages); the pages themselves were not opened from the session that wrote them.

## Dependencies

| Package | Manifest | Checked at | Docs |
|---|---|---|---|
| `@lucide/vue` | `frontend/package.json` | 1.59.0 | https://lucide.dev |
| `@phosphor-icons/vue` | `frontend/package.json` | 2.2.1 | https://github.com/phosphor-icons/vue#readme |
| `@tabler/icons-vue` | `frontend/package.json` | 3.55.0 | https://tabler.io/icons |
| `@vueuse/core` | `frontend/package.json` | 15.0.0 | https://github.com/vueuse/vueuse#readme |
| `ag-grid-community` | `frontend/package.json` | 36.2.0 | https://www.ag-grid.com/ |
| `ag-grid-vue3` | `frontend/package.json` | 36.2.0 | https://www.ag-grid.com/ |
| `class-variance-authority` | `frontend/package.json` | 0.7.1 | https://github.com/joe-bell/cva#readme |
| `clsx` | `frontend/package.json` | 2.1.1 | https://github.com/lukeed/clsx#readme |
| `echarts` | `frontend/package.json` | 6.1.0 | https://echarts.apache.org |
| `reka-ui` | `frontend/package.json` | 2.11.0 | https://github.com/unovue/reka-ui |
| `tailwind-merge` | `frontend/package.json` | 3.7.0 | https://github.com/dcastil/tailwind-merge |
| `tw-animate-css` | `frontend/package.json` | 1.4.0 | https://github.com/Wombosvideo/tw-animate-css#readme |
| `vue` | `frontend/package.json` | 3.5.44 | https://vuejs.org/ |
| `vue-i18n` | `frontend/package.json` | 11.4.29 | https://github.com/intlify/vue-i18n/tree/master/packages/vue-i18n#readme |
| `vue-sonner` | `frontend/package.json` | 2.0.9 | https://github.com/xiaoluoboding/vue-sonner |
| `@playwright/test` | `frontend/package.json` | 1.64.1 | https://playwright.dev |
| `@tailwindcss/vite` | `frontend/package.json` | 4.3.3 | https://tailwindcss.com |
| `@types/node` | `frontend/package.json` | 26.6.5 | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/node |
| `@vitejs/plugin-vue` | `frontend/package.json` | 6.0.10 | https://github.com/vitejs/vite-plugin-vue/tree/main/packages/plugin-vue#readme |
| `jsdom` | `frontend/package.json` | 30.1.3 | https://github.com/jsdom/jsdom#readme |
| `tailwindcss` | `frontend/package.json` | 4.3.3 | https://tailwindcss.com |
| `typescript` | `frontend/package.json` | 6.0.3 | https://www.typescriptlang.org/ |
| `vite` | `frontend/package.json` | 8.3.8 | https://vite.dev |
| `vitest` | `frontend/package.json` | 5.0.5 | https://vitest.dev |
| `vue-tsc` | `frontend/package.json` | 3.3.13 | https://github.com/vuejs/language-tools#readme |
| `fastapi` | `backend/requirements.in` | 0.162.0 | https://fastapi.tiangolo.com/ |
| `uvicorn` | `backend/requirements.in` | 0.54.0 | https://uvicorn.dev/ |
| `sqlalchemy` | `backend/requirements.in` | 2.1.9 | https://docs.sqlalchemy.org/ |
| `openpyxl` | `backend/requirements.in` | 3.1.5 | https://openpyxl.readthedocs.io/ |
| `fpdf2` | `backend/requirements.in` | 2.9.0 | https://py-pdf.github.io/fpdf2/ |
| `pytest` | `backend/requirements-dev.in` | 9.1.1 | https://docs.pytest.org/en/latest/ |

## Exempt

| Package | Manifest | Reason |
|---|---|---|
| `@fontsource/archivo` | `frontend/package.json` | A font, imported as CSS; it has no API to call. |
| `@fontsource/source-sans-3` | `frontend/package.json` | A font, imported as CSS; it has no API to call. |

## Toolchains and vendored code

| Piece | Pinned in | Docs |
|---|---|---|
| Node.js | `frontend/package.json` › `engines` | https://nodejs.org/api/ (the page has a version picker) |
| npm | comes with Node.js | https://docs.npmjs.com/ |
| Python | `backend/.python-version` | https://docs.python.org/3.13/library (the address the installed `pydoc` gives) |
| uv | `README.md` › *Install* | https://docs.astral.sh/uv |
| shadcn-vue | not a dependency: its components are copied into `frontend/src/components/ui/`, its CSS into `frontend/src/vendor/` (version in that folder's README) | https://github.com/unovue/shadcn-vue#readme |

## How to check

Run each from the folder named. Put any throwaway test outside the repository, or delete it before committing.

Frontend (`frontend/`, after `npm ci`):

```sh
npm ls <pkg> --depth=0                                    # the installed version
node -p "require('./node_modules/<pkg>/package.json').version"
node -p "const j = require('./node_modules/<pkg>/package.json'); j.types ?? j.typings"  # its type declarations
npm view <pkg>@<version> homepage                         # its docs, for a new row (from the registry)
grep -n "<name>" node_modules/<pkg>/<types path>          # the declared signature
```

The exact version is also in `package-lock.json`. A package with neither `types` nor `typings` may declare its types
under `exports`, or ship none (then read its source in `node_modules/<pkg>/`).

Backend (`backend/`, after the install in `README.md`):

```sh
uv pip show --python .venv/bin/python <pkg>               # the installed version
.venv/bin/python -c "import inspect, <module>; print(list(inspect.signature(<module>.<name>).parameters))"
.venv/bin/python -c "import inspect, <module>; print(inspect.getsourcefile(<module>.<name>))"
```

The exact version is also in `requirements.txt` or `requirements-dev.txt`. For a new row, the docs address is on the
package's PyPI page, under its project links.

Docs, last: fetch the address in the table (WebFetch), or search for that package's docs at that version (WebSearch).
A cloud session may be refused some docs hosts; the installed code still settles the question.
