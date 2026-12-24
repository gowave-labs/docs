# Gowave docs

Documentation and landing page for [Gowave](https://github.com/aaaSaZaN/gowave), built with [Astro Starlight](https://starlight.astro.build). Russian is the default locale, English lives under `src/content/docs/en/`.

On entry at `/`, the site uses the first supported browser language (Russian or English) and falls back to Russian. A manual language choice takes precedence on future visits. Direct links to articles and `/en/` keep their language.

Use the Bun version in `package.json` and Node.js 22.23.4 or newer. Bun manages dependencies, scripts and tests; Astro runs on Node.js for compatibility with Pagefind's search index builder.

```bash
bun install --frozen-lockfile
bun run dev        # http://localhost:4321/
bun run lint
bun run typecheck
bun run test
bun run build      # static site in dist/, including the search index
bun run check:build # internal links, hero CTAs, install commands, assets and API coverage
bun run preview     # check the built site, including Pagefind search
```

`bun.lock` pins the dependency tree. Direct dependencies use exact versions. Astro and Starlight provide Markdown/MDX, navigation, localization and search. Images are SVGs served through Astro's passthrough image service; no direct Sharp dependency is needed. Astro still lists Sharp as an optional transitive dependency.

The home pages render the static 54-strand SVG frame at build time and progressively enhance it with a WebGL canvas renderer while visible, including during pointer movement. The cycle lasts 16.5 seconds. Below the hero, the landing pages reveal a subtle coordinate grid, ambient glows and full-width flowing wave contours with scroll parallax; on documentation pages and `/api/`, two smaller waves drift along the page edges.

The Web Animations API assembles the feature diagrams as they enter the viewport, while a WebGL glyph shader assembles code blocks across the landing page and docs. Hovering over a card or focusing it with the keyboard replays the diagram assembly. All motion respects the system preference for reduced motion.

[Astro ClientRouter](https://docs.astro.build/en/guides/view-transitions/) handles navigation between Starlight pages. Article changes preserve the header, search and sidebar while replacing the main panel and its table of contents. The standalone API reference uses regular navigation.

Geist and Geist Mono are bundled locally. The closing landing section displays the upcoming Try Gowave sandbox notice. Keep the command in `InstallCommand.astro` in sync with both quick start guides.

The API reference at `/api/` is rendered from `public/api/openapi.json` by local Astro components with a small browser search script. Press Cmd+K or Ctrl+K to focus the endpoint filter. Search for `Admin only` to find operations that reject panel API tokens. Request and response schemas are displayed as expandable JSON.

Run `uv run scripts/sync_openapi.py /path/to/gowave` to regenerate both `public/api/openapi.json` and `public/api/openapi.yaml`, then rebuild the site. The script merges the backend contract with `scripts/openapi-gowave.json`. When authentication changes, check the overrides against the backend router, `contracts.AdminOnly` and the scope registry.

Pushing to `main` publishes the site to GitHub Pages (`.github/workflows/deploy.yml`). In the repository settings set **Pages → Source** to **GitHub Actions**.

## Checking for backend changes

**Check Gowave documentation** compares the docs with `aaaSaZaN/gowave` on `main` daily at 05:17 UTC, on pull requests and on manual runs. The job has read-only access. Run the same check locally with a Gowave checkout.

```bash
uv run --python 3.13 scripts/sync_openapi.py --check ../gowave
```

The check regenerates both OpenAPI downloads in memory and checks the registered routes and public access. It compares CLI names, environment variables, routes outside OpenAPI and permission files with `scripts/backend-review.json`. Installer changes produce warnings. The snapshot records the checkout's HEAD for a comparison link and uses the working tree for the actual checks.

1. Review the reported changes and update the Russian and English articles as needed. For API changes, update the overlay or generator and regenerate both downloads.
2. After reviewing the backend, run `uv run scripts/sync_openapi.py --review ../gowave` to refresh the snapshot. Check its diff, especially any routes excluded from OpenAPI. If no article needs to change, explain why in the PR.
3. Rerun `--check` and commit the reviewed snapshot with the relevant documentation changes. The review command refuses stale downloads or missing documented routes.

The source checks recognize literal Go registrations and the current CLI and environment helpers. They cannot detect every change in handler behavior or defaults. Changes to the tracked permission files trigger review even for a refactor.

## Benchmark data

`src/data/benchmarks.json` (landing bars) and `src/data/benchmark-tables.json` (benchmarks page) are generated from benchmark results by `scripts/benchmark-data.py` (which takes an unpacked GitHub Actions artifact directory) or `scripts/site_data.py`, which also copies the SVG charts into `public/benchmarks/`. Update the text on the benchmarks pages when the numbers change.
