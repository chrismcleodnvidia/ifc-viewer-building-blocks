# IFC-based visual material assignment

The BIM Workbench converted IFC with NVIDIA CAD Converter / HOOPS, retaining the exported appearance. It then offered an optional application-owned material palette. The mapping rules were written manually; assignment to meshes was automated. This improves presentation where source colours or materials are basic. It does not establish the actual construction material of an element.

## Reusable code

[ifc_visual_materials.py](../examples/ifc_visual_materials.py) extracts the Workbench assignment logic without its application configuration or machine-specific paths. It requires Python with OpenUSD (`pxr`); rendering MDL materials requires a compatible renderer such as OVRTX. No Isaac Sim is required. Supply your own accessible material library and MDL dependencies; none are bundled.

| Input | Visual assignment used in the demo |
|---|---|
| Walls and coverings | Plaster |
| Doors and furniture | Wood |
| Windows, curtain walls, railings, members and plates | Metal by default |
| Other classes | Concrete fallback |
| Recognised material descriptions | Steel/aluminium, timber/wood or concrete override class defaults |
| Source surface transparency or recognised shader opacity/transmission | Glass on that mesh, keeping opaque window frames separate |

The palette used existing oak and anodised-metal library materials, clear-glass MDL and OmniPBR plaster/concrete. Library shader references enable `project_uvw` where a child named `Shader` exists, to support the demo's IFC meshes without authored UVs. This is shader-specific, not a universal UV-generation solution.

## Integration example

Use the [published native IFC reader](https://github.com/chrismcleodnvidia/rtx-scan-planning/blob/v0.7.0.5/runtime/native_ifc.py) described in the main README to obtain `meta`, or supply equivalent records:

```python
meta = {'elements': {'example-guid': {
    'usd_prim': '/Asset/Wall',
    'ifc_class': 'IfcWall',
    'materials': {'Name': 'Concrete'},
}}}
```

`usd_prim` must be an actual owner path in the loaded stage. Optional `surface_styles` entries can carry `usd_material` and `transparency`. The native reader currently supplies an empty surface-style list; the helper also inspects recognised inputs on the bound USD material's shaders.

```python
from pxr import Usd
from ifc_visual_materials import assign

stage = Usd.Stage.Open('building.usdc')
stage.SetEditTarget(stage.GetSessionLayer())
palette = {
    key: {'prim': '/Looks/' + key}
    for key in ('wood', 'metal', 'glass', 'plaster', 'concrete')
}
report = assign(stage, meta, palette, library='palette.usda')
# Render the same composed stage through the application's OVStage/OVRTX flow.
# report['assignments'] records IFC identity, mesh path, material and rule basis.
```

The example palette USD must contain those five material prims. Alternatively each palette entry can specify a local `mdl` file, optional `subidentifier` and `inputs` (scalar floats or three-component colours), for example:

```python
palette['plaster'] = {
    'mdl': '/path/to/OmniPBR.mdl',
    'subidentifier': 'OmniPBR',
    'inputs': {'diffuse_color_constant': [0.72, 0.70, 0.65],
               'reflection_roughness_constant': 0.85},
}
```

For a host using a dedicated appearance layer, select that layer as the edit target instead. The helper rejects root-layer authoring and does not save files. The host must keep the appearance layer separate from source layers. Clear/remove its previous material opinions before reapplying to recover original transparency evidence. Do not clear a shared session layer containing unrelated edits.

## What to retain and what to adapt

- Nearest IFC ownership prevents a wall's rule from consuming nested window meshes.
- Bindings are authored per mesh with `strongerThanDescendants`. Review assets using material subsets: this can override their finer assignments.
- The glass check recognises a small set of numeric shader inputs; it does not evaluate arbitrary shader networks, textures or MDL internals. Missing transparency evidence can leave glazing opaque. Validate against the source.
- English material-name matching and class fallbacks are deliberately simple. Customer rules should handle their vocabulary, compound materials and exceptions. Unknown classes currently fall back to concrete; inspect the assignment report before presenting that as meaningful.
- Materials, White and Colour by IFC class are separate appearance modes. White/class colouring remain renderer presentation controls described in the README, not extra physical materials.
- These visual rules are not calibrated LiDAR reflectance/transmission settings. The Workbench kept its RTX LiDAR material configuration separate; a consumer must explicitly decide which layers a sensor workload loads.

## Validation

The original logic was exercised in the Workbench. The extracted helper has a CPU OpenUSD fixture checking nested IFC ownership, glass-versus-frame binding, rejection of root-layer edits and unchanged source-layer contents. Run `python -m unittest discover -s tests -v` with OpenUSD available. This extraction has not had a new OVRTX render validation; test the selected palette and shader version in the target host.
