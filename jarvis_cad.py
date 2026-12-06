"""Explicit CAD commands; no AI-generated code execution."""
import re
from pathlib import Path
from tkinter import messagebox, filedialog
from jarvis_desktop import solidworks_app, part_features, new_solid

NUM = r'([0-9]+(?:\.[0-9]+)?)'
SEP = r'\s+(?:by\s+|x\s+)?'

def active():
    doc = solidworks_app().ActiveDoc
    if doc is None: raise ValueError('Open a SolidWorks document first.')
    return doc

def tube(values):
    outer, inner, depth = values
    if not 0 < inner < outer <= 10000 or not 0 < depth <= 10000:
        raise ValueError('Require 0 < inner diameter < outer diameter and positive length, in mm.')
    app = solidworks_app()
    template = app.GetDocumentTemplate(1, '', 0, 0., 0.)
    if not template: raise ValueError('Configure a default part template.')
    doc = app.NewDocument(template, 0, 0., 0.)
    if doc is None: raise ValueError('Could not create part.')
    old = {f.Name for f in part_features(doc) if f.GetTypeName2 == 'ProfileFeature'}
    plane = next((f for f in part_features(doc) if f.GetTypeName2 == 'RefPlane'), None)
    if plane is None or not plane.Select2(False, 0): raise ValueError('No reference plane selected.')
    sketch = doc.SketchManager
    sketch.InsertSketch(True)
    sketch.CreateCircleByRadius(0,0,0,outer/2000)
    sketch.CreateCircleByRadius(0,0,0,inner/2000)
    sketch.InsertSketch(True)
    profiles = [f for f in part_features(doc) if f.GetTypeName2 == 'ProfileFeature' and f.Name not in old]
    if len(profiles)!=1 or not profiles[0].Select2(False,0): raise ValueError('Could not select tube sketch.')
    feature = doc.FeatureManager.FeatureExtrusion2(True,False,False,0,0,depth/1000,0,False,False,False,False,0.,0.,False,False,False,False,True,True,True,0,0.,False)
    if feature is None: raise ValueError('Extrusion failed; inspect the unsaved sketch.')
    doc.ViewZoomtofit2()
    return 'Created an unsaved hollow cylinder.'

def command(text, root, display):
    c = text.lower().strip().rstrip('?.!')
    m = re.fullmatch(r'(?:solidworks |create (?:a )?)?(?:hollow cylinder|tube) '+NUM+SEP+NUM+SEP+NUM+r'(?: mm)?', c)
    if m:
        display(tube(tuple(map(float,m.groups())))); return True
    m = re.fullmatch(r'(?:solidworks |create (?:a )?)?(?:rectangular )?plate '+NUM+SEP+NUM+SEP+NUM+r'(?: mm)?', c)
    if m:
        display(new_solid('box',list(map(float,m.groups())))); return True
    if c in ('create a hollow cylinder','create a rectangular plate','solidworks tube','solidworks plate'):
        display('Enter solidworks tube 40 by 30 by 60 (outer, inner, length) or solidworks plate 80 by 50 by 5 (width, height, thickness).'); return True
    if c in ('check rebuild errors','solidworks rebuild'):
        doc=active()
        if messagebox.askyesno('Rebuild','Rebuild the active document? Save a backup first.',parent=root):
            result=doc.ForceRebuild3(False)
            display('Rebuild reported success.' if result else 'Rebuild reported failure. Inspect the feature tree for errors.')
        return True
    if c in ('inspect current model','solidworks detailed inspect'):
        doc=active(); rows=[f'{f.Name}: {f.GetTypeName2}' for f in part_features(doc)]
        display('Feature tree:\n'+'\n'.join(rows[:100])); return True
    if c in ('export as step','export as stl','solidworks export step','solidworks export stl'):
        doc=active(); ext='.step' if c.endswith('step') else '.stl'
        path=filedialog.asksaveasfilename(parent=root,defaultextension=ext,filetypes=[(ext.upper(),'*'+ext)])
        if path:
            if Path(path).suffix.lower()!=ext: raise ValueError('Choose the requested file extension.')
            if Path(path).exists(): raise ValueError('Choose a new filename to avoid overwriting.')
            if not messagebox.askyesno('Export','Export active model to '+path+'?',parent=root): return True
            result=doc.SaveAs3(path,0,0)
            display('Export file created: '+path if Path(path).is_file() and result==0 else f'Export not confirmed. SolidWorks returned {result}. Check the destination.')
        return True
    if c in ('create an assembly','create assembly','solidworks assembly'):
        app=solidworks_app(); template=app.GetDocumentTemplate(2,'',0,0.,0.)
        if not template: raise ValueError('Configure a default assembly template.')
        doc=app.NewDocument(template,0,0.,0.)
        if doc is None: raise ValueError('Assembly creation failed.')
        display('Created empty unsaved assembly. Insert components and add mates in SolidWorks.'); return True
    return False
