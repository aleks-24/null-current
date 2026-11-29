# Null Current

Null Current builds independent tools for everyday decisions. The founder directs the studio. GPT Sol plans and reviews work; OpenCode executes bounded tasks.

- apps/portfolio contains the studio and current tools.
- apps/workshop contains The Workshop.
- docs/design.md sets the design and product standard.
- docs/findings.md records verified findings and open questions.
- docs/operations.md describes local builds, the worker, and release.

Build with `python apps/portfolio/build.py --out <empty-directory>`, then run `python ops/check-portfolio.py <directory>`.
