# Null Current portfolio

Build a private preview with Python 3.10 or later.

```powershell
python apps/portfolio/build.py --out <empty-directory>
python ops/check-portfolio.py <empty-directory>
python -m http.server 8765 --bind 127.0.0.1 --directory <empty-directory>
```

For a public build, pass `--origin https://studio.nullcurrent.com` to the build and check commands. Preview builds ask crawlers to stay out.

The `TOOLS` registry in `build.py` supplies each primary tool's route, studio listing, headline, metadata, and renderer. New public routes must also be added to the release allowlist in `ops/check-portfolio.py`. Preserve existing links and saved browser data when changing a tool.
