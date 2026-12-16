#!/usr/bin/env python3
"""Build the AC REC-tap board (v2) PCB with KiCad's own pcbnew API.

Run with KiCad's bundled Python:
    "<KiCad>/bin/python.exe" gen_pcb.py <kicad-share-dir> <project-dir>

Reads netlist.json and the exported .net (written by gen_schematic.py / kicad-cli),
places every part (place_v2.py), routes it (routes.py), pours GND on both layers
and saves ac-rec-tap-board.kicad_pcb.

Board coordinates (mm): origin = centre of the ESP32-C3-WROOM-02 footprint,
+x right, +y away from the antenna (the antenna end is the top edge, y < 0).
All parts are on the top side; the test pads are on the bottom.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pcbnew as pn

SHARE = Path(sys.argv[1])
PRJ = Path(sys.argv[2])
FP = SHARE / "footprints"
NAME = "ac-rec-tap-board"
ORG = (100.0, 100.0)  # place the design away from the sheet corner


def V(x: float, y: float) -> pn.VECTOR2I:
    return pn.VECTOR2I(pn.FromMM(ORG[0] + x), pn.FromMM(ORG[1] + y))


def mm(v: int) -> float:
    return pn.ToMM(v)


exec(open(Path(__file__).with_name("place_v2.py"), encoding="utf-8").read())


def load_fp(fpid: str) -> pn.FOOTPRINT:
    lib, name = fpid.split(":")
    path = PRJ / f"{NAME}.pretty" if lib == NAME else FP / f"{lib}.pretty"
    fp = pn.PCB_IO_KICAD_SEXPR().FootprintLoad(str(path), name)
    if fp is None:
        raise RuntimeError(fpid)
    fp.SetFPID(pn.LIB_ID(lib, name))
    return fp


def build() -> None:
    parts = json.loads((PRJ / "netlist.json").read_text(encoding="utf-8"))



    board = pn.CreateEmptyBoard()
    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(2)
    ds.m_TrackMinWidth = pn.FromMM(0.15)
    ds.m_MinClearance = pn.FromMM(0.15)
    ds.m_ViasMinSize = pn.FromMM(0.5)
    ds.m_MinThroughDrill = pn.FromMM(0.3)
    ds.m_HoleToHoleMin = pn.FromMM(0.5)
    ds.m_CopperEdgeClearance = pn.FromMM(0.3)
    ds.SetBoardThickness(pn.FromMM(1.6))
    ds.SetAuxOrigin(V(BX0, BY1))   # drill/place origin = bottom-left board corner
    ds.SetGridOrigin(V(BX0, BY1))
    nc = ds.m_NetSettings.GetDefaultNetclass()
    nc.SetClearance(pn.FromMM(0.2))
    nc.SetTrackWidth(pn.FromMM(0.25))
    nc.SetViaDiameter(pn.FromMM(0.6))
    nc.SetViaDrill(pn.FromMM(0.3))

    # project footprint: Espressif module without the 0.2 mm thermal vias (JLC standard
    # drill is 0.3 mm); THERMAL_VIAS adds 0.3 mm vias at the same spots on the board
    lib = PRJ / f"{NAME}.pretty"
    lib.mkdir(exist_ok=True)
    io = pn.PCB_IO_KICAD_SEXPR()
    m = io.FootprintLoad(str(FP / "RF_Module.pretty"), "ESP32-C3-WROOM-02")
    for pd in list(m.Pads()):
        if pd.GetAttribute() == pn.PAD_ATTRIB_PTH:
            m.Delete(pd)
    m.SetFPID(pn.LIB_ID(NAME, "ESP32-C3-WROOM-02_JLC"))
    m.SetLibDescription(m.GetLibDescription() + " (thermal vias removed; the board adds 0.3 mm vias)")
    io.FootprintSave(str(lib), m)

    tb = board.GetTitleBlock()
    tb.SetTitle("AC REC-tap board v2 (ESP32-C3-WROOM-02)")
    tb.SetRevision("2.0")
    tb.SetDate("2026-12-16")
    tb.SetCompany("ac-rec-tap-board")

    # nets
    import re as _re
    netlist = (PRJ / f"{NAME}.net").read_text(encoding="utf-8")
    padnet = {}
    for blk in netlist.split("\n\t\t(net\n")[1:]:
        name = _re.search(r'\(name "((?:[^"\\]|\\.)*)"\)', blk).group(1)
        for r_, p_ in _re.findall(r'\(ref "([^"]+)"\)\s*\(pin "([^"]+)"\)', blk):
            padnet[(r_, p_)] = name
    netnames = sorted(set(padnet.values()))
    nets = {}
    for n in netnames:
        ni = pn.NETINFO_ITEM(board, n)
        board.Add(ni)
        nets[n] = ni

    # outline with rounded corners
    def edge_line(x0, y0, x1, y1):
        s = pn.PCB_SHAPE(board, pn.SHAPE_T_SEGMENT)
        s.SetLayer(pn.Edge_Cuts); s.SetWidth(pn.FromMM(0.1))
        s.SetStart(V(x0, y0)); s.SetEnd(V(x1, y1)); board.Add(s)

    def edge_arc(cx, cy, a0):
        import math
        s = pn.PCB_SHAPE(board, pn.SHAPE_T_ARC)
        s.SetLayer(pn.Edge_Cuts); s.SetWidth(pn.FromMM(0.1))
        pt = lambda a: V(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
        s.SetArcGeometry(pt(a0), pt(a0 + 45), pt(a0 + 90))
        board.Add(s)

    r = CORNER
    edge_line(BX0 + r, BY0, BX1 - r, BY0); edge_line(BX1, BY0 + r, BX1, BY1 - r)
    edge_line(BX1 - r, BY1, BX0 + r, BY1); edge_line(BX0, BY1 - r, BX0, BY0 + r)
    edge_arc(BX1 - r, BY0 + r, 270); edge_arc(BX1 - r, BY1 - r, 0)
    edge_arc(BX0 + r, BY1 - r, 90); edge_arc(BX0 + r, BY0 + r, 180)

    fps = {}
    for ref, p in parts.items():
        fp = load_fp(p["fp"])
        fp.SetReference(ref)
        fp.SetValue(p["value"])
        fp.SetPath(pn.KIID_PATH("/" + p["uuid"]))
        for k, v in p["fields"].items():
            fp.SetField(k, v)
            f = fp.GetField(k) if hasattr(fp, "GetField") else fp.GetFieldByName(k)
            f.SetVisible(False)
            f.SetLayer(pn.F_Fab)
        if p["fields"].get("DNP"):
            fp.SetDNP(True)
        if ref == "J2":  # solid zone connection for the narrow USB GND pads
            for pd in fp.Pads():
                pd.SetLocalZoneConnection(pn.ZONE_CONNECTION_FULL)
            fp.Models().clear()  # KiCad ships no model for this part: use the project's envelope model
            m3 = pn.FP_3DMODEL()
            m3.m_Filename = "${KIPRJMOD}/3d/USB_C_HRO_TYPE-C-31-M-12.step"
            fp.Models().push_back(m3)
        board.Add(fp)
        x, y, rot, side = PLACE[ref]
        fp.SetPosition(V(x, y))
        if side == "B":
            fp.Flip(fp.GetPosition(), pn.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(rot)
        for pad in fp.Pads():
            n = padnet.get((ref, pad.GetNumber()))
            if n:
                pad.SetNet(nets[n])
        # tidy silk reference: small, outside the module area where possible
        # reference designators live on the Fab layer (assembly drawing): the module
        # covers the top side and the parts sit too close for readable silk labels
        fp.Reference().SetLayer(pn.B_Fab if side == "B" else pn.F_Fab)
        fp.Reference().SetTextSize(pn.VECTOR2I(pn.FromMM(0.6), pn.FromMM(0.6)))
        fp.Reference().SetTextThickness(pn.FromMM(0.1))
        fp.Reference().SetPosition(fp.GetPosition())
        fp.Value().SetVisible(False)
        fps[ref] = fp

    def pad(ref: str, num: str) -> tuple[float, float]:
        for pd in fps[ref].Pads():
            if pd.GetNumber() == num:
                p = pd.GetPosition()
                return (round(mm(p.x) - ORG[0], 4), round(mm(p.y) - ORG[1], 4))
        raise KeyError(ref + "." + num)

    # dump pad positions for routing work
    dump = {f"{r}.{pd.GetNumber()}": (pad(r, pd.GetNumber()), pd.GetNetname()) for r, f in fps.items() for pd in f.Pads()}
    (PRJ / "pads.json").write_text(json.dumps(dump, indent=0), encoding="utf-8")
    # geometry for the autorouter: every copper pad and hole, in board mm
    geo = []
    for r, f in fps.items():
        for pd in f.Pads():
            lays = pd.GetLayerSet()
            on = [n for n, L in (("F", pn.F_Cu), ("B", pn.B_Cu)) if lays.Contains(L)]
            if not on and pd.GetAttribute() != pn.PAD_ATTRIB_NPTH:
                continue
            bb = pd.GetBoundingBox()
            dr = pd.GetDrillSize()
            geo.append({"ref": r, "pad": pd.GetNumber(), "net": pd.GetNetname(), "layers": on,
                        "bbox": [mm(bb.GetLeft()) - ORG[0], mm(bb.GetTop()) - ORG[1], mm(bb.GetRight()) - ORG[0], mm(bb.GetBottom()) - ORG[1]],
                        "round": pd.GetShape(pn.F_Cu) in (pn.PAD_SHAPE_CIRCLE, pn.PAD_SHAPE_OVAL),
                        "drill": mm(max(dr.x, dr.y)), "npth": pd.GetAttribute() == pn.PAD_ATTRIB_NPTH})
    for (x, y) in THERMAL_VIAS:
        geo.append({"ref": "via", "pad": "", "net": "GND", "layers": ["F", "B"], "bbox": [x - 0.3, y - 0.3, x + 0.3, y + 0.3],
                    "round": True, "drill": 0.3, "npth": False})
    (PRJ / "geometry.json").write_text(json.dumps({"board": [BX0, BY0, BX1, BY1, CORNER], "pads": geo}, indent=0), encoding="utf-8")

    # ---------------------------------------------------------------- routing
    def track(pts, net, w=0.25, layer=pn.F_Cu):
        pts = [pad(*p.split(".")) if isinstance(p, str) else p for p in pts]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            t = pn.PCB_TRACK(board)
            t.SetStart(V(x0, y0)); t.SetEnd(V(x1, y1))
            t.SetWidth(pn.FromMM(w)); t.SetLayer(layer); t.SetNet(nets[net])
            board.Add(t)

    def via(x, y, net):
        v = pn.PCB_VIA(board)
        v.SetPosition(V(x, y)); v.SetDrill(pn.FromMM(0.3)); v.SetWidth(pn.F_Cu, pn.FromMM(0.6))
        v.SetFrontTentingMode(pn.TENTING_MODE_TENTED); v.SetBackTentingMode(pn.TENTING_MODE_TENTED)
        v.SetNet(nets[net]); board.Add(v)

    for (x, y) in THERMAL_VIAS:
        via(x, y, "GND")
    auto = PRJ / "routes.json"
    if auto.exists():
        rj = json.loads(auto.read_text(encoding="utf-8"))
        for net, w, layer, x0, y0, x1, y1 in rj["tracks"]:
            track([(x0, y0), (x1, y1)], net, w, pn.F_Cu if layer == "F" else pn.B_Cu)
        for net, x, y in rj["vias"]:
            via(x, y, net)
    for route in ROUTES:
        kind = route[0]
        if kind == "t":
            _, net, w, layer, pts = route
            track(pts, net, w, pn.F_Cu if layer == "F" else pn.B_Cu)
        elif kind == "v":
            _, net, x, y = route
            via(x, y, net)

    # ---------------------------------------------------------------- GND pours (both layers)
    for layer in (pn.F_Cu, pn.B_Cu):
        z = pn.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(nets["GND"])
        z.SetLocalClearance(pn.FromMM(0.25))
        z.SetMinThickness(pn.FromMM(0.2))
        z.SetPadConnection(pn.ZONE_CONNECTION_FULL)
        z.SetThermalReliefGap(pn.FromMM(0.25))
        z.SetThermalReliefSpokeWidth(pn.FromMM(0.35))
        ol = z.Outline()
        ol.NewOutline()
        for (x, y) in [(BX0, BY0), (BX1, BY0), (BX1, BY1), (BX0, BY1)]:
            ol.Append(V(x, y))
        z.SetAssignedPriority(0)
        board.Add(z)

    # silkscreen texts (bottom: name, pinout, revision)
    def text(s, x, y, size=0.8, layer=pn.B_SilkS, mirror=True, bold=False, angle=0):
        t = pn.PCB_TEXT(board)
        t.SetTextAngleDegrees(angle)
        t.SetText(s); t.SetPosition(V(x, y)); t.SetLayer(layer)
        t.SetTextSize(pn.VECTOR2I(pn.FromMM(size), pn.FromMM(size)))
        t.SetTextThickness(pn.FromMM(size * 0.15 if not bold else size * 0.2))
        t.SetMirrored(mirror)
        board.Add(t)

    exec(SILK)

    filler = pn.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    out = PRJ / f"{NAME}.kicad_pcb"
    board.Save(str(out))
    print("saved", out)



# ("t", net, width, layer, [points])  points are "REF.PAD" or (x, y)
# ("v", net, x, y)
ROUTES: list = []
ROUTES_FILE = Path(__file__).with_name("routes.py")
if ROUTES_FILE.exists():
    exec(ROUTES_FILE.read_text(encoding="utf-8"))

if __name__ == "__main__":
    build()
