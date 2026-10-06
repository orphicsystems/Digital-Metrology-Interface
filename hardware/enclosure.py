"""Generate the unqualified GaugeLink One SBC prototype enclosure (millimetres).

Board outline/mounting centres: Raspberry Pi Zero 2 W product brief, April 2024,
page 4. Connector openings, tolerances and screw clearances are our prototype
assumptions, not vendor-fit claims. No IP, fire, drop, EMC or thermal rating.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path


def build(output):
    import cadquery as cq
    import trimesh
    root=Path(output);root.mkdir(parents=True,exist_ok=False)
    length,width,height,wall,floor=90.0,52.0,20.0,2.4,2.4
    base=cq.Workplane('XY').box(length,width,height,centered=(True,True,False))
    inner=cq.Workplane('XY').box(length-2*wall,width-2*wall,height,centered=(True,True,False)).translate((0,0,floor))
    base=base.cut(inner)
    # 65 - 2*3.5 = 58 mm x 23 mm mounting centres in the publisher drawing.
    for x in (-29.0,29.0):
        for y in (-11.5,11.5):
            pillar=cq.Workplane('XY').center(x,y).circle(3.5).extrude(7.4)
            bore=cq.Workplane('XY').center(x,y).circle(1.4).extrude(8)
            base=base.union(pillar).cut(bore)
    corners=[(x,y) for x in (-39.0,39.0) for y in (-20.0,20.0)]
    for x,y in corners:
        base=base.union(cq.Workplane('XY').center(x,y).circle(4.0).extrude(height))
        base=base.cut(cq.Workplane('XY').center(x,y).circle(1.25).extrude(height))
    # Broad connector bay, not moulded sockets; verify cable bend radius on bench.
    bay=cq.Workplane('XY').box(66,12,11,centered=(True,True,False)).translate((0,-24,5.5))
    base=base.cut(bay)
    lid=cq.Workplane('XY').box(length,width,2.4,centered=(True,True,False))
    for x,y in corners:lid=lid.cut(cq.Workplane('XY').center(x,y).circle(1.7).extrude(3))
    for x in (-18,-12,-6,0,6,12,18):
        lid=lid.cut(cq.Workplane('XY').center(x,0).rect(2,18).extrude(3))
    clamp=cq.Workplane('XY').box(76,8,4,centered=(True,True,False))
    for x in (-33,33):clamp=clamp.cut(cq.Workplane('XY').center(x,0).circle(1.7).extrude(5))
    # Clamp is a separate bench accessory, not a claimed assembled strain-relief test.
    objects={'base':base,'lid':lid,'cable_keeper':clamp}
    evidence={}
    for name,obj in objects.items():
        shape=obj.val()
        assert shape.isValid() and len(obj.solids().vals())==1 and shape.Volume()>0
        step=root/(name+'.step');stl=root/(name+'.stl')
        cq.exporters.export(obj,str(step));cq.exporters.export(obj,str(stl),tolerance=0.05,angularTolerance=0.1)
        mesh=trimesh.load(stl,force='mesh')
        assert mesh.is_watertight and mesh.volume>0
        bound=shape.BoundingBox()
        evidence[name]={'volume_mm3':shape.Volume(),'bounds_mm':[bound.xlen,bound.ylen,bound.zlen],
            'solid_valid':True,'mesh_watertight':True,'step_sha256':hashlib.sha256(step.read_bytes()).hexdigest(),
            'stl_sha256':hashlib.sha256(stl.read_bytes()).hexdigest()}
    intersection=base.intersect(lid.translate((0,0,height)))
    overlap=sum(s.Volume() for s in intersection.solids().vals())
    assert overlap<1e-6
    evidence.update(schema='gaugelink.enclosure-candidate.v1',units='mm',assembled_lid_overlap_mm3=overlap,
        publisher='https://datasheets.raspberrypi.com/rpizero2/raspberry-pi-zero-2-w-product-brief.pdf',
        publisher_page=4,board_outline_mm=[65,30],board_mount_centres_mm=[58,23],
        clearance_hole_mm=2.8,physical_fit='NOT_TESTED',thermal='NOT_TESTED',electrical='NOT_QUALIFIED',
        rating='NO_IP_DROP_FIRE_OR_EMC_CLAIM',cadquery=cq.__version__)
    (root/'geometry-checks.json').write_text(json.dumps(evidence,indent=2)+'\n')
    return evidence

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output-dir',required=True)
    print(json.dumps(build(parser.parse_args().output_dir),indent=2))
