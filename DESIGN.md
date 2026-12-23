# FLOODplain visual design

The first decision is which road to take between Avra Valley or Picture Rocks and I-10. The existing recommendation, alternate routes and map carry that decision.

## Reference and adaptation

[Uber design analysis in VoltAgent/awesome-design-md](https://github.com/VoltAgent/awesome-design-md/blob/990a5dcc995de6690a4af28ad65c2cad0b2eb475/design-md/uber/DESIGN.md) is a mobility reference for quick location choices. Its neutral controls, compact bold headings and pill actions suit switching areas and comparing routes. FLOODplain retains its logo, system fonts, warm ground, blue actions and semantic map palette. No imported assets or font requests.

## Application rules

- In public/look.css, use #f4f2ec behind white cards, #1a1c1e for ink, #54524c for secondary text and #0f5cc0 for actions. Dark mode uses the existing surface and ink variables. Reserve the risk scale for actual scores and warnings.
- Keep the recommendation first. Use 32px equivalent bold type for its road name and 20px for alternate road names at the default text size. Keep supporting text readable and wrapping.
- On Routes, lead with the 48px Live risk badge and its risk word. Keep the one-hour closure percentage adjacent in supporting type. Display both measures in separate columns with tabular figures and a divider. Keep their units, labels, unavailable states and supporting evidence intact. On narrow phones give the pair its own row.
- Use a 16px card radius, 12px paired readouts and pill actions. Separate lists with thin rules. Use strong ink for the selected area and blue for navigation and route selection.
- Keep map controls on the existing panel and sheet. Preserve the map viewport, zoom, crossing symbols, radar, layer keys and simulator controls. Panel selection is independent of hazard color.
