# IFC-linked camera annotations with OV Annotators

Use the same IFC ownership lookup for viewport inspection and for connecting rendered training annotations to BIM objects. The application owns the scene and IFC mapping; NVIDIA libraries provide stage handling, rendering and dataset writing.

## Data flow

```mermaid
flowchart LR
    USD[USD with IFC metadata] --> Read[Read IFC identities and classes]
    Read --> Labels[Author semantic labels in an application layer]
    USD --> Stage[OVStage]
    Labels --> Stage
    Stage --> RTX[OVRTX camera outputs]
    RTX --> Ann[OV Annotators]
    Ann --> Dataset[COCO images, boxes and instance masks]
    RTX --> IDs[Stable ID to USD prim map]
    IDs --> Lookup[IFC owner lookup]
    Read --> Lookup
    Lookup --> Links[Annotation to IFC GlobalId association]
```

IFC metadata describes the object. Camera annotations describe its visible pixels and bounds in a particular image. A rendered image paired with these labels can be used for perception training. The source USD remains the authority for IFC properties.

## Building blocks

| Component | Responsibility | Reference |
|---|---|---|
| Native IFC metadata reader | Read identities, classes and available properties already exported into USD by NVIDIA CAD Converter. | [native_ifc.py](https://github.com/chrismcleodnvidia/rtx-scan-planning/blob/v0.7.0.5/runtime/native_ifc.py) |
| IFC ownership helper | Resolve a renderer-returned mesh or child prim to the nearest IFC owner in its ancestry. | [ifc_inspection.py](https://github.com/chrismcleodnvidia/rtx-scan-planning/blob/v0.7.0.5/runtime/ifc_inspection.py) |
| Scene and renderer | Own the USD stage, camera, render product and requested output variables. | [OVStage](https://github.com/NVIDIA-Omniverse/ovstage), [OVRTX](https://github.com/NVIDIA-Omniverse/ovrtx) |
| Annotation extraction and writing | Extract renderer outputs and write the selected dataset format. | [OV Annotators](https://github.com/NVIDIA-Omniverse/ovannotators), [capture skill](https://github.com/NVIDIA-Omniverse/ovannotators/blob/main/skills/ovannotators-dataset-capture/SKILL.md) |
| Capture example | Discover the writer's required outputs, configure a render product and capture frames. | [Requirements-driven capture](https://github.com/NVIDIA-Omniverse/ovannotators/blob/main/examples/requirements_capture.py) |

The IFC helpers need Python and OpenUSD, not Isaac Sim. Camera rendering additionally requires the supported OVRTX GPU/runtime. OV Annotators' core writer can process CPU arrays; renderer capture has separate hardware requirements. Follow the [installation guide](https://github.com/NVIDIA-Omniverse/ovannotators/blob/main/INSTALL.md) for the selected release.

## Integration recipe

1. Read the source USD once per revision with `native_ifc.metadata()`. For an exporter with a different metadata layout, supply its corresponding identity reader.
2. In an application-owned USD layer, map each intended physical IFC owner to `SemanticsLabelsAPI:class` and its `semantics:labels:class` token array. Use existing IFC classes or an explicitly chosen training taxonomy. Do not label every mesh independently if several meshes belong to one intended object. Resolve nested owners deliberately.
3. Configure the camera and render product. The tested COCO instance-segmentation profile uses `LdrColor`, `SemanticBoundingBox2DTight`, `SemanticInstanceSegmentation` and `SemanticIdMap`. Request `StableIdMap` as well to retain the connection to USD prim paths. Use the library's requirements discovery for other profiles or versions.
4. Pass the renderer frame through `OvrtxOutput` to the selected writer and backend; finalize the writer. Start with the official example rather than implementing a replacement writer. A CAD scene may have no `/Render` definitions: create the render-settings/product scope in the application layer instead of assuming it exists.
5. Decode the renderer's stable IDs to prim paths, then apply the existing IFC ownership lookup. Retain an association between the dataset image/annotation ID, renderer identity, IFC GlobalId and source USD revision. COCO does not automatically carry the entire IFC property set or GlobalId.
6. Check nonempty masks, category names, unresolved IFC associations and alignment with the image. Round-trip the saved masks against the renderer masks. Keep display colours separate from machine-readable instance IDs.

Once a renderer ID has been decoded to a prim path, the existing helper applies unchanged:

```python
from native_ifc import metadata
from ifc_inspection import nearest_owner

meta = metadata("building.usdc")
guid = nearest_owner(rendered_prim_path, meta["elements"])
record = meta["elements"].get(guid)
```

`rendered_prim_path` is supplied by the renderer's stable-ID map. Match the composed scene namespace to the metadata index; references that relocate the asset require corresponding path remapping. This snippet covers ownership lookup, not capture or binary render-variable decoding.

## Bounded camera example

A public Archicad Backcountry dataset was exercised with OV Annotators **0.3.0**, OVRTX **0.7.0.1794596436** and OVStage **0.4.0.1794520352** on DGX Spark. OV Annotators source revision: `74ec787f1027648e8963bf19a525ba65195d1ba2`.

| Same scene and 960 × 720 camera view | Native metadata only | IFC classes mapped to renderer semantic labels |
|---|---:|---:|
| Images written | 1 | 1 |
| Boxes and nonempty instance masks | 0 | 57 |
| Annotations resolved to distinct IFC GlobalIds | Not applicable | 57 / 57 |

The mapping layer labelled 652 physical IFC owners in the scene; 57 were visible in this view. All 57 exported COCO masks decoded to exactly the corresponding renderer masks, and all class labels matched their linked IFC records. The source USD hash was unchanged. The example reused the native IFC reader and the ancestor-lookup approach exposed by the published inspection helper.

All 57 visible instances were classified as `IfcBuildingElementProxy` in the source. This example establishes instance separation and IFC linkage; it does not demonstrate useful door/wall category labels on that view or downstream model-training accuracy. Choose a useful source classification or reviewed taxonomy for the intended training task.

## Relationship to the scan workflow

This path demonstrates standalone camera annotation and dataset writing using OV libraries. It can provide an alternative to camera annotation/writer steps in a Replicator-based workflow. It is not a completed migration of the existing LiDAR annotation path.

The [published LiDAR capture](https://github.com/chrismcleodnvidia/rtx-scan-planning/blob/v0.7.0.5/runtime/capture.py) uses Isaac Sim sensor outputs and explicit stable-ID → USD prim → IFC owner mapping. The ownership logic is shared in principle; sensor capture, renderer output formats and dataset writers remain workload-specific. This guide adds the camera path alongside the existing scan package.
