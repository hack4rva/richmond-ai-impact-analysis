# Documentation map

How the published pages relate. Boxes are site pages; dashed edges are
"read next / supports" relationships rather than strict dependencies.

```mermaid
flowchart TD
  Home["Home<br/>README.md"]
  Main["AI Exposure and<br/>Employment Change"]
  Cap["Transition Capacity"]
  App["Technical Appendix"]
  Meth["Methodology"]
  Data["Data sources"]
  Rob["Robustness protocol"]
  Code["Codebook"]
  Attr["Attribution"]

  Home --> Main
  Home --> Cap
  Home --> App
  Home --> Meth
  Home --> Data
  Home --> Rob
  Home --> Code
  Home --> Attr

  Main --> App
  Cap --> App
  Main --> Rob
  Meth --> Rob
  Meth --> App
  Data --> Attr
  Code --> Attr
```

## Suggested reading order

1. **Home** — findings in brief, how to reproduce, what the work does not claim.
2. **AI Exposure and Employment Change** — the main report.
3. **Transition Capacity** — where displaced workers can and cannot go.
4. **Technical Appendix** — occupation-level tables and reproduction notes.
5. **Methodology**, then **Data sources**, then **Robustness protocol** — for
   anyone extending or challenging the analysis.
6. **Codebook** — column definitions for derived outputs.
7. **Attribution** — third-party terms that travel with reuse.

## Site-only pages

| Page | Role |
|:---|:---|
| [Using this documentation site](contributing.md) | How to preview, navigate, and deploy |
| This map | Orientation for new readers |
