"""Reviewable visual materials inferred from IFC types; not sensor calibration."""
from pathlib import Path
import json
from pxr import Usd,UsdGeom,UsdShade,Sdf,Gf

def assign(stage, meta, palette, library=None):
    """Assign visual approximations in the caller's non-source edit layer.

    palette maps material keys to {prim: ...} library references or
    {mdl: ..., subidentifier: ..., inputs: ...} shader definitions.
    Returns an auditable list of inferred bindings. Does not save the stage.
    """
    if stage.GetEditTarget().GetLayer() == stage.GetRootLayer():
        raise ValueError("Select a session or application appearance layer first")
    library = Path(library) if library else None
    cfg = palette
    for key, spec in cfg.items():
        if spec.get('prim') and (not library or not library.is_file()):
            raise ValueError('Library USD required for material references: ' + key)
        if spec.get('mdl') and not Path(spec['mdl']).is_file():
            raise ValueError('MDL file missing for: ' + key)
    assets={};assignments=[]
    def material(key):
        if key in assets:return assets[key]
        spec=cfg[key];mat=UsdShade.Material.Define(stage,'/Workbench/VisualMaterials/'+key)
        if spec.get('prim'):
            mat.GetPrim().GetReferences().AddReference(str(library.resolve()),spec['prim'])
            # IFC tessellation has no authored UVs: use the library shader's projection.
            shader=UsdShade.Shader(stage.GetPrimAtPath(str(mat.GetPath())+'/Shader'))
            if shader:shader.CreateInput('project_uvw',Sdf.ValueTypeNames.Bool).Set(True)
        else:
            shader=UsdShade.Shader.Define(stage,str(mat.GetPath())+'/Shader')
            mdl=Path(spec['mdl']);shader.SetSourceAsset(Sdf.AssetPath(str(mdl.resolve())),'mdl');shader.SetSourceAssetSubIdentifier(spec.get('subidentifier',mdl.stem),'mdl')
            shader.CreateOutput('out',Sdf.ValueTypeNames.Token);mat.CreateSurfaceOutput('mdl').ConnectToSource(shader.ConnectableAPI(),'out')
            for name,value in spec.get('inputs',{}).items():
                typ=Sdf.ValueTypeNames.Color3f if isinstance(value,list) else Sdf.ValueTypeNames.Float
                shader.CreateInput(name,typ).Set(Gf.Vec3f(*value) if isinstance(value,list) else value)
        assets[key]=mat;return mat
    owners={r['usd_prim']:g for g,r in meta['elements'].items() if r.get('usd_prim')}
    def transparent(bound):
        if not bound:return False
        for shader in Usd.PrimRange(bound.GetPrim()):
            for name in ('inputs:opacity','inputs:transmission','inputs:transmission_weight','inputs:glass_transmission'):
                attr=shader.GetAttribute(name)
                value=attr.Get() if attr else None
                if isinstance(value,(float,int)) and ((name=='inputs:opacity' and value<.8) or (name!='inputs:opacity' and value>.2)):return True
        return False
    for guid,row in meta['elements'].items():
        owner=stage.GetPrimAtPath(row['usd_prim']) if row.get('usd_prim') else None
        if not owner:continue
        cls=row['ifc_class']
        text=json.dumps(row.get('materials') or {}).lower()
        default='plaster' if cls in ('IfcWall','IfcWallStandardCase','IfcCovering') else 'concrete'
        if cls=='IfcDoor':default='wood'
        elif cls in ('IfcWindow','IfcCurtainWall','IfcRailing','IfcMember','IfcPlate'):default='metal'
        elif cls in ('IfcFurnishingElement','IfcFurniture'):default='wood'
        if 'steel' in text or 'aluminium' in text or 'aluminum' in text:default='metal'
        elif 'wood' in text or 'timber' in text:default='wood'
        elif 'concrete' in text:default='concrete'
        for prim in Usd.PrimRange(owner):
            if not prim.IsA(UsdGeom.Mesh):continue
            ancestor=prim
            while ancestor and str(ancestor.GetPath()) not in owners:ancestor=ancestor.GetParent()
            if not ancestor or owners.get(str(ancestor.GetPath()))!=guid:continue
            bound=UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial()[0]
            styles=row.get('surface_styles',[])
            style=next((s for s in styles if bound and s['usd_material']==str(bound.GetPath())),{})
            key='glass' if style.get('transparency',0)>.2 or transparent(bound) else default
            # A multi-part window keeps its opaque frame; only source-transparent parts get glass.
            if key not in cfg:raise ValueError('Missing visual material mapping: '+key)
            UsdShade.MaterialBindingAPI.Apply(prim).Bind(material(key),bindingStrength=UsdShade.Tokens.strongerThanDescendants)
            assignments.append(dict(guid=guid,prim=str(prim.GetPath()),material=key,basis='source transparency' if key=='glass' else 'IFC material/type assumption'))
    return dict(enabled=True,assigned_meshes=len(assignments),assignments=assignments,scope='Visual approximation only; no sensor material calibration')
