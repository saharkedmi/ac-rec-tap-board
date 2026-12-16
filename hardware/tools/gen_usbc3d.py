#!/usr/bin/env python3
"""Envelope 3D model of the HRO TYPE-C-31-M-12 USB-C receptacle (KiCad ships no model for it).

Coordinates follow KiCad's footprint USB_C_Receptacle_HRO_TYPE-C-31-M-12 (origin at the
footprint centre, mouth toward +y). Writes <out>/USB_C_HRO_TYPE-C-31-M-12.wrl and .step.
"""
from __future__ import annotations

import sys
from pathlib import Path

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "kicad" / "3d"

# (name, x0, x1, y0, y1, z0, z1, rgb)  footprint mm, y down (front/mouth toward +y)
BOXES = [
    ("shell", -4.47, 4.47, -3.65, 3.7, 0.0, 3.26, (0.78, 0.78, 0.80)),
    ("tongue", -3.3, 3.3, 0.0, 3.6, 1.2, 1.9, (0.10, 0.10, 0.10)),
    ("pins", -3.4, 3.4, -4.6, -3.65, 0.0, 0.25, (0.85, 0.7, 0.2)),
]


def to3d(b):
    n, x0, x1, y0, y1, z0, z1, c = b
    return n, x0, x1, -y1, -y0, z0, z1, c   # flip y for the 3D frame


def write_wrl(path: Path) -> None:
    s = 1 / 2.54  # KiCad VRML unit is 0.1 inch
    out = ["#VRML V2.0 utf8", "# HRO TYPE-C-31-M-12 envelope model - ac-rec-tap-board"]
    for b in map(to3d, BOXES):
        n, x0, x1, y0, y1, z0, z1, c = b
        cx, cy, cz = (x0 + x1) / 2 * s, (y0 + y1) / 2 * s, (z0 + z1) / 2 * s
        out.append(f"Transform {{ translation {cx:.5f} {cy:.5f} {cz:.5f} children [ Shape {{ "
                   f"appearance Appearance {{ material Material {{ diffuseColor {c[0]} {c[1]} {c[2]} specularColor 0.2 0.2 0.2 shininess 0.3 }} }} "
                   f"geometry Box {{ size {(x1 - x0) * s:.5f} {(y1 - y0) * s:.5f} {(z1 - z0) * s:.5f} }} }} ] }}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def write_step(path: Path) -> None:
    """Minimal AP214 STEP: one MANIFOLD_SOLID_BREP per box, coloured."""
    ents: list[str] = []

    def e(txt: str) -> int:
        ents.append(txt)
        return len(ents)

    def pt(x, y, z):
        return e(f"CARTESIAN_POINT('',({x:.4f},{y:.4f},{z:.4f}))")

    def dr(x, y, z):
        return e(f"DIRECTION('',({x:.1f},{y:.1f},{z:.1f}))")

    ctx_len = None
    head = []
    app = e("APPLICATION_CONTEXT('automotive design')")
    e(f"APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,#{app})")
    pc = e(f"PRODUCT_CONTEXT('',#{app},'mechanical')")
    prod = e(f"PRODUCT('USB_C_HRO_TYPE-C-31-M-12','USB_C_HRO_TYPE-C-31-M-12','',(#{pc}))")
    pdfw = e(f"PRODUCT_DEFINITION_FORMATION('','',#{prod})")
    pdc = e(f"PRODUCT_DEFINITION_CONTEXT('part definition',#{app},'design')")
    pd = e(f"PRODUCT_DEFINITION('design','',#{pdfw},#{pdc})")
    pds = e(f"PRODUCT_DEFINITION_SHAPE('','',#{pd})")
    e(f"PRODUCT_RELATED_PRODUCT_CATEGORY('part',$,(#{prod}))")
    lu = e("(LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.))")
    au = e("(NAMED_UNIT(*) PLANE_ANGLE_UNIT() SI_UNIT($,.RADIAN.))")
    su = e("(NAMED_UNIT(*) SI_UNIT($,.STERADIAN.) SOLID_ANGLE_UNIT())")
    unc = e(f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-07),#{lu},'distance_accuracy_value','confusion accuracy')")
    gctx = e(f"(GEOMETRIC_REPRESENTATION_CONTEXT(3) GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT((#{unc})) "
             f"GLOBAL_UNIT_ASSIGNED_CONTEXT((#{lu},#{au},#{su})) REPRESENTATION_CONTEXT('Context #1','3D Context with UNIT and UNCERTAINTY'))")
    o = pt(0, 0, 0)
    zax = dr(0, 0, 1)
    xax = dr(1, 0, 0)
    world = e(f"AXIS2_PLACEMENT_3D('',#{o},#{zax},#{xax})")

    solids = []
    styles = []
    for b in map(to3d, BOXES):
        n, x0, x1, y0, y1, z0, z1, c = b
        P = {}
        for i, x in enumerate((x0, x1)):
            for j, y in enumerate((y0, y1)):
                for k, z in enumerate((z0, z1)):
                    P[(i, j, k)] = e(f"VERTEX_POINT('',#{pt(x, y, z)})")
        coords = {(i, j, k): ((x0, x1)[i], (y0, y1)[j], (z0, z1)[k]) for i in (0, 1) for j in (0, 1) for k in (0, 1)}
        edges = {}

        def edge(a, bb):
            key = tuple(sorted((a, bb)))
            if key not in edges:
                pa, pb = coords[key[0]], coords[key[1]]
                d = [pb[t] - pa[t] for t in range(3)]
                L = max(abs(v) for v in d)
                dd = dr(*(v / L for v in d))
                vec = e(f"VECTOR('',#{dd},{L:.4f})")
                ln = e(f"LINE('',#{pt(*pa)},#{vec})")
                edges[key] = e(f"EDGE_CURVE('',#{P[key[0]]},#{P[key[1]]},#{ln},.T.)")
            return edges[key], key[0] == a

        # faces: (fixed axis, value index, normal sign) with CCW loop seen from outside
        faces = []
        def face(loop, normal, origin, refdir):
            oes = []
            for a, bb in zip(loop, loop[1:] + loop[:1]):
                ec, same = edge(a, bb)
                oes.append(e(f"ORIENTED_EDGE('',*,*,#{ec},{'.T.' if same else '.F.'})"))
            el = e(f"EDGE_LOOP('',({','.join('#%d' % x for x in oes)}))")
            fb = e(f"FACE_OUTER_BOUND('',#{el},.T.)")
            ax = e(f"AXIS2_PLACEMENT_3D('',#{pt(*origin)},#{dr(*normal)},#{dr(*refdir)})")
            pl = e(f"PLANE('',#{ax})")
            faces.append(e(f"ADVANCED_FACE('',(#{fb}),#{pl},.T.)"))

        face([(0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)], (0, 0, -1), (x0, y0, z0), (1, 0, 0))   # bottom
        face([(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)], (0, 0, 1), (x0, y0, z1), (1, 0, 0))    # top
        face([(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)], (0, -1, 0), (x0, y0, z0), (1, 0, 0))   # -y
        face([(0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)], (0, 1, 0), (x0, y1, z0), (1, 0, 0))    # +y
        face([(0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)], (-1, 0, 0), (x0, y0, z0), (0, 1, 0))   # -x
        face([(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)], (1, 0, 0), (x1, y0, z0), (0, 1, 0))    # +x
        sh = e(f"CLOSED_SHELL('',({','.join('#%d' % f for f in faces)}))")
        sol = e(f"MANIFOLD_SOLID_BREP('{n}',#{sh})")
        solids.append(sol)
        col = e(f"COLOUR_RGB('',{c[0]},{c[1]},{c[2]})")
        fsc = e(f"FILL_AREA_STYLE_COLOUR('',#{col})")
        fas = e(f"FILL_AREA_STYLE('',(#{fsc}))")
        ssfa = e(f"SURFACE_STYLE_FILL_AREA(#{fas})")
        sss = e(f"SURFACE_SIDE_STYLE('',(#{ssfa}))")
        ssu = e(f"SURFACE_STYLE_USAGE(.BOTH.,#{sss})")
        psa = e(f"PRESENTATION_STYLE_ASSIGNMENT((#{ssu}))")
        styles.append(e(f"STYLED_ITEM('color',(#{psa}),#{sol})"))

    absr = e(f"ADVANCED_BREP_SHAPE_REPRESENTATION('',(#{world},{','.join('#%d' % s for s in solids)}),#{gctx})")
    e(f"SHAPE_DEFINITION_REPRESENTATION(#{pds},#{absr})")
    e(f"MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',({','.join('#%d' % s for s in styles)}),#{gctx})")

    body = "\n".join(f"#{i}={t};" for i, t in enumerate(ents, 1))
    txt = ("ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('HRO TYPE-C-31-M-12 envelope'),'2;1');\n"
           "FILE_NAME('USB_C_HRO_TYPE-C-31-M-12.step','2026-12-16T00:00:00',(''),(''),'gen_module3d.py','gen_module3d.py','');\n"
           "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));\nENDSEC;\nDATA;\n"
           + body + "\nENDSEC;\nEND-ISO-10303-21;\n")
    path.write_text(txt, encoding="utf-8")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    write_wrl(OUT / "USB_C_HRO_TYPE-C-31-M-12.wrl")
    write_step(OUT / "USB_C_HRO_TYPE-C-31-M-12.step")
    print("ok", OUT)
