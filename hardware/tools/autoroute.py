#!/usr/bin/env python3
"""Small grid autorouter for the 2-layer REC-tap board.

Reads kicad/geometry.json (pads, holes, outline; written by gen_pcb.py) and writes
kicad/routes.json (tracks + vias) that gen_pcb.py applies on its next run.
KiCad's DRC is the judge: this router only has to be conservative.

Method: 0.05 mm grid per copper layer, A* with an octile heuristic, vias as layer
changes. For every net, copper of all other nets is grown by clearance + half the
track width, so any free cell is a legal track centre. Nets are routed as trees
(each pad joins the copper already placed for its net). GND is poured; each GND
SMD pad gets a short stub to a via, and the planes get stitching vias.

Usage: python autoroute.py <geometry.json> <routes.json> [net order...]
"""
from __future__ import annotations

import heapq
import json
import math
import sys

import numpy as np

RES = 0.05
CLR = 0.22            # target clearance (DRC rule is 0.2; small margin for grid rounding)
EDGE = 0.32           # copper to board edge
VIA_D, VIA_DRILL = 0.6, 0.3
HOLE_GAP = 0.5        # hole edge to hole edge
VIA_COST = 30.0       # in grid steps
POWER = {"+5V_IN": 0.4, "+5V_SW": 0.4, "+5V_SYS": 0.4, "VBUS": 0.3, "+3V3": 0.4}
SIGNAL_W = 0.25
ANT_Y = -7.1          # module antenna keep-out (footprint rule area) for y < ANT_Y
MODULE = (-9.8, -7.2, 9.8, 7.2)  # module body: top-layer routing under it costs more

geo = json.load(open(sys.argv[1], encoding="utf-8"))
OUT = sys.argv[2]
BX0, BY0, BX1, BY1, CR = geo["board"]
NJ = int(round((BX1 - BX0) / RES)) + 1
NI = int(round((BY1 - BY0) / RES)) + 1
XS = BX0 + np.arange(NJ) * RES
YS = BY0 + np.arange(NI) * RES
GX, GY = np.meshgrid(XS, YS)
LAYERS = ("F", "B")


def cell(x, y):
    return int(round((y - BY0) / RES)), int(round((x - BX0) / RES))


def pos(i, j):
    return round(BX0 + j * RES, 4), round(BY0 + i * RES, 4)


# ------------------------------------------------------------------ outline distance (rounded rectangle)
def outline_dist():
    dx = np.maximum(np.maximum(BX0 + CR - GX, GX - (BX1 - CR)), 0)
    dy = np.maximum(np.maximum(BY0 + CR - GY, GY - (BY1 - CR)), 0)
    corner = np.hypot(dx, dy)
    # distance from the edge, inside positive
    inner = np.minimum.reduce([GX - BX0, BX1 - GX, GY - BY0, BY1 - GY])
    in_corner = (dx > 0) & (dy > 0)
    return np.where(in_corner, CR - corner, inner)


EDGE_D = outline_dist()

# ------------------------------------------------------------------ copper ownership rasters
nets = sorted({p["net"] for p in geo["pads"] if p["net"]})
NID = {n: k + 1 for k, n in enumerate(nets)}
NAME = {v: k for k, v in NID.items()}
own = {L: np.zeros((NI, NJ), np.int16) for L in LAYERS}       # 0 free, >0 net id, -1 no-net obstacle
smd_any = np.zeros((NI, NJ), bool)                             # SMD copper (no vias in pads)
holes: list[tuple[float, float, float]] = []                   # (x, y, radius) of every drilled hole
pads_by_net: dict[str, list[dict]] = {}


def paint_box(mask_val, L, x0, y0, x1, y1, rnd):
    i0, j0 = cell(x0, y0)
    i1, j1 = cell(x1, y1)
    i0, j0 = max(i0, 0), max(j0, 0)
    i1, j1 = min(i1, NI - 1), min(j1, NJ - 1)
    sub = np.zeros((i1 - i0 + 1, j1 - j0 + 1), bool)
    gx, gy = GX[i0:i1 + 1, j0:j1 + 1], GY[i0:i1 + 1, j0:j1 + 1]
    if rnd:
        cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
        r = min(rx, ry)
        # stadium: distance to the centre segment <= r
        if rx >= ry:
            px = np.clip(gx, cx - (rx - r), cx + (rx - r)); py = cy
        else:
            py = np.clip(gy, cy - (ry - r), cy + (ry - r)); px = cx
        sub = np.hypot(gx - px, gy - py) <= r + 1e-6
    else:
        sub[:] = True
    return (slice(i0, i1 + 1), slice(j0, j1 + 1)), sub


for p in geo["pads"]:
    x0, y0, x1, y1 = p["bbox"]
    if p["drill"]:
        holes.append(((x0 + x1) / 2, (y0 + y1) / 2, p["drill"] / 2))
    if p["npth"]:
        r = p["drill"] / 2 + 0.06  # hole clearance rule is 0.25 mm
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        for L in LAYERS:
            sl, sub = paint_box(-1, L, cx - r, cy - r, cx + r, cy + r, True)
            own[L][sl][sub] = -1
        continue
    v = NID.get(p["net"], -1)
    for L in p["layers"]:
        sl, sub = paint_box(v, L, x0, y0, x1, y1, p["round"])
        own[L][sl][sub] = v
        if not p["drill"]:
            smd_any[sl] |= sub
    if p["net"]:
        pads_by_net.setdefault(p["net"], []).append(p)

# antenna keep-out: nothing at all
for L in LAYERS:
    own[L][GY < ANT_Y] = -1


def disk(r_mm):
    r = r_mm / RES
    n = int(math.ceil(r))
    return [(di, dj) for di in range(-n, n + 1) for dj in range(-n, n + 1) if di * di + dj * dj <= r * r]


_dcache: dict = {}


def dilate(mask, r_mm):
    offs = _dcache.setdefault(round(r_mm, 3), disk(r_mm))
    n = max(max(abs(a), abs(b)) for a, b in offs)
    pad = np.pad(mask, n)
    out = np.zeros_like(mask)
    for di, dj in offs:
        out |= pad[n + di:n + di + NI, n + dj:n + dj + NJ]
    return out


def seg_mask(x0, y0, x1, y1, w):
    """cells whose centre is within w/2 of the segment, as (slice, submask)."""
    r = w / 2
    sl, _ = paint_box(0, "F", min(x0, x1) - r, min(y0, y1) - r, max(x0, x1) + r, max(y0, y1) + r, False)
    gx, gy = GX[sl], GY[sl]
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy
    t = np.clip(((gx - x0) * dx + (gy - y0) * dy) / L2, 0, 1) if L2 > 0 else 0
    d = np.hypot(gx - (x0 + t * dx), gy - (y0 + t * dy))
    return sl, d <= r + 1e-6


tracks: list[list] = []   # [net, w, layer, x0, y0, x1, y1]
vias: list[list] = []     # [net, x, y]


def add_track(net, w, L, a, b):
    if a == b:
        return
    tracks.append([net, w, L, a[0], a[1], b[0], b[1]])
    sl, m = seg_mask(a[0], a[1], b[0], b[1], w)
    own[L][sl][m] = NID[net]


def add_via(net, x, y):
    vias.append([net, x, y])
    holes.append((x, y, VIA_DRILL / 2))
    for L in LAYERS:
        sl, m = paint_box(0, L, x - VIA_D / 2, y - VIA_D / 2, x + VIA_D / 2, y + VIA_D / 2, True)
        own[L][sl][m] = NID[net]


def hole_block():
    """cells where a new via's drill would be too close to an existing hole."""
    m = np.zeros((NI, NJ), bool)
    for (x, y, r) in holes:
        rr = r + HOLE_GAP + VIA_DRILL / 2
        sl, sub = paint_box(0, "F", x - rr, y - rr, x + rr, y + rr, True)
        m[sl] |= sub
    return m


def masks_for(net, w):
    nid = NID[net]
    blocked, via_ok = {}, None
    hb = hole_block()
    edge_track = EDGE_D < EDGE + w / 2
    edge_via = EDGE_D < EDGE + VIA_D / 2
    vok = ~(hb | edge_via | dilate(smd_any, 0.12 + VIA_D / 2))
    for L in LAYERS:
        foreign = (own[L] != 0) & (own[L] != nid)
        blocked[L] = dilate(foreign, CLR + w / 2) | edge_track
        vok &= ~dilate(foreign, CLR + VIA_D / 2)
    return blocked, vok


# ------------------------------------------------------------------ A*
DIRS = [(-1, 0, 1.0), (1, 0, 1.0), (0, -1, 1.0), (0, 1, 1.0),
        (-1, -1, 1.4142), (-1, 1, 1.4142), (1, -1, 1.4142), (1, 1, 1.4142)]
mi0, mj0 = cell(MODULE[0], MODULE[1])
mi1, mj1 = cell(MODULE[2], MODULE[3])


def astar(starts, goal, blocked, vok, prefer=None):
    """starts: list of (L, i, j); goal: dict L -> bool array. Returns cell path."""
    gi = np.argwhere(goal["F"] | goal["B"])
    ti0, tj0 = gi.min(0)
    ti1, tj1 = gi.max(0)

    def h(i, j):
        di = max(ti0 - i, 0, i - ti1)
        dj = max(tj0 - j, 0, j - tj1)
        return max(di, dj) + 0.4142 * min(di, dj)

    openh = []
    best = {}
    came = {}
    for s in starts:
        best[s] = 0.0
        heapq.heappush(openh, (h(s[1], s[2]), 0.0, s))
    bF, bB = blocked["F"], blocked["B"]
    gF, gB = goal["F"], goal["B"]
    n = 0
    while openh:
        f, g, s = heapq.heappop(openh)
        if g > best.get(s, 1e18):
            continue
        L, i, j = s
        if (gF if L == "F" else gB)[i, j]:
            path = [s]
            while s in came:
                s = came[s]
                path.append(s)
            return path[::-1]
        n += 1
        if n > 900000:
            return None
        bl = bF if L == "F" else bB
        for di, dj, c in DIRS:
            ni, nj = i + di, j + dj
            if ni < 0 or nj < 0 or ni >= NI or nj >= NJ or bl[ni, nj]:
                continue
            cc = c
            if L == "F" and mi0 <= ni <= mi1 and mj0 <= nj <= mj1:
                cc *= 3.0
            if prefer and L != prefer:
                cc *= 1.3
            t = (L, ni, nj)
            ng = g + cc
            if ng < best.get(t, 1e18):
                best[t] = ng
                came[t] = s
                heapq.heappush(openh, (ng + h(ni, nj), ng, t))
        if vok[i, j]:
            t = ("B" if L == "F" else "F", i, j)
            if not (bB if t[0] == "B" else bF)[i, j]:
                ng = g + VIA_COST
                if ng < best.get(t, 1e18):
                    best[t] = ng
                    came[t] = s
                    heapq.heappush(openh, (ng + h(i, j), ng, t))
    return None


def emit(net, w, path, start_pt=None):
    """turn a cell path into straight segments + vias."""
    pts = []  # (L, x, y)
    for (L, i, j) in path:
        x, y = pos(i, j)
        pts.append((L, x, y))
    if start_pt:
        pts.insert(0, (pts[0][0], start_pt[0], start_pt[1]))
    # split by layer, compress collinear points
    k = 0
    while k < len(pts) - 1:
        L = pts[k][0]
        run = [pts[k]]
        while k + 1 < len(pts) and pts[k + 1][0] == L:
            k += 1
            run.append(pts[k])
        simp = [run[0]]
        for q in run[1:]:
            if len(simp) >= 2:
                a, b = simp[-2], simp[-1]
                if abs((b[1] - a[1]) * (q[2] - b[2]) - (b[2] - a[2]) * (q[1] - b[1])) < 1e-9:
                    simp[-1] = q
                    continue
            simp.append(q)
        for a, b in zip(simp, simp[1:]):
            add_track(net, w, L, (a[1], a[2]), (b[1], b[2]))
        if k + 1 < len(pts):  # layer change at the same cell
            add_via(net, pts[k][1], pts[k][2])
            k += 1


def pad_cells(p, L):
    x0, y0, x1, y1 = p["bbox"]
    sl, sub = paint_box(0, L, x0, y0, x1, y1, p["round"])
    m = np.zeros((NI, NJ), bool)
    m[sl] = sub
    return m


def route_net(net):
    w = POWER.get(net, SIGNAL_W)
    pads = pads_by_net[net]
    if len(pads) < 2:
        return True
    blocked, vok = masks_for(net, w)
    first = pads[0]
    tree = {L: np.zeros((NI, NJ), bool) for L in LAYERS}
    for L in first["layers"]:
        tree[L] |= pad_cells(first, L)
    done = [first]
    todo = pads[1:]
    ok = True
    while todo:
        # nearest pad to what is connected
        cx = lambda p: ((p["bbox"][0] + p["bbox"][2]) / 2, (p["bbox"][1] + p["bbox"][3]) / 2)
        todo.sort(key=lambda p: min(math.dist(cx(p), cx(d)) for d in done))
        p = todo.pop(0)
        c = cx(p)
        starts = []
        for L in p["layers"]:
            ii, jj = cell(*c)
            if not blocked[L][ii, jj]:
                starts.append((L, ii, jj))
            else:  # any free cell inside the pad
                pc = np.argwhere(pad_cells(p, L) & ~blocked[L])
                if len(pc):
                    k = np.argmin(np.abs(pc[:, 0] - ii) + np.abs(pc[:, 1] - jj))
                    starts.append((L, int(pc[k][0]), int(pc[k][1])))
        goal = {L: tree[L] & ~blocked[L] for L in LAYERS}
        path = astar(starts, goal, blocked, vok, prefer=None) if starts else None
        if not path:
            print(f"  FAIL {net}: {p['ref']}.{p['pad']}")
            ok = False
            continue
        n0 = len(tracks)
        emit(net, w, path, start_pt=c)
        # grow the tree with the new copper (and the newly reached pad)
        for t in tracks[n0:]:
            sl, m = seg_mask(t[3], t[4], t[5], t[6], 0.05)
            tree[t[2]][sl] |= m
        for v in vias[-(len(vias)):]:
            pass
        for L in p["layers"]:
            tree[L] |= pad_cells(p, L)
        for (nn, x, y) in vias:
            if nn == net:
                for L in LAYERS:
                    ii, jj = cell(x, y)
                    tree[L][ii, jj] = True
        done.append(p)
        blocked, vok = masks_for(net, w)  # new vias change hole spacing
    return ok


def stitch_gnd():
    """GND SMD pads on top: short stub to a via (bottom plane); plane stitching."""
    net = "GND"
    w = 0.3
    n_ok = 0
    for p in pads_by_net.get("GND", []):
        if p["drill"] or "F" not in p["layers"] or p["ref"] == "via":
            continue
        if p["ref"] == "U1":
            continue
        blocked, vok = masks_for(net, w)
        c = ((p["bbox"][0] + p["bbox"][2]) / 2, (p["bbox"][1] + p["bbox"][3]) / 2)
        ii, jj = cell(*c)
        goal = {"F": np.zeros((NI, NJ), bool), "B": np.zeros((NI, NJ), bool)}
        # goal: any via-capable cell within 1.6 mm
        near = (np.hypot(GX - c[0], GY - c[1]) < 1.6) & vok & ~blocked["F"]
        goal["F"] = near
        if not near.any():
            print("  no GND via spot for", p["ref"], p["pad"])
            continue
        start = [("F", ii, jj)] if not blocked["F"][ii, jj] else []
        if not start:
            pc = np.argwhere(pad_cells(p, "F") & ~blocked["F"])
            if not len(pc):
                continue
            start = [("F", int(pc[0][0]), int(pc[0][1]))]
        path = astar(start, goal, blocked, np.zeros((NI, NJ), bool))
        if path:
            emit(net, w, path, start_pt=c)
            x, y = pos(path[-1][1], path[-1][2])
            add_via(net, x, y)
            n_ok += 1
    # stitching vias on a 2.5 mm grid where there is room on both layers
    blocked, vok = masks_for(net, 0.6)
    free = vok & ~blocked["F"] & ~blocked["B"]
    n_st = 0
    for y in np.arange(BY0 + 1.5, BY1 - 1.0, 2.5):
        for x in np.arange(BX0 + 1.2, BX1 - 1.0, 2.5):
            ii, jj = cell(x, y)
            if free[ii, jj] and y > ANT_Y + 0.6 and not (-7.5 < x < 7.5 and -5.0 < y < -1.4):
                add_via(net, *pos(ii, jj))
                n_st += 1
                blocked, vok = masks_for(net, 0.6)
                free = vok & ~blocked["F"] & ~blocked["B"]
    print(f"  GND: {n_ok} pad vias, {n_st} stitching vias")


DEFAULT_ORDER = ["USB_DP", "USB_DM", "VBUS", "CC1", "CC2", "EN", "BOOT", "IO8", "RX", "TX", "IO2", "LED", "TXD0", "RXD0",
                 "+3V3", "+5V_SYS", "+5V_IN", "+5V_SW", "VBUS", "REC", "PWR_EN", "CT", "GATE",
                 "CC1", "CC2", "LED_A"]

if __name__ == "__main__":
    order = sys.argv[3:] or DEFAULT_ORDER
    rest = [n for n in nets if n not in order and n != "GND" and not n.startswith("unconnected")]
    fails = []
    for net in order + rest:
        if net not in pads_by_net:
            continue
        ok = route_net(net)
        print(("ok  " if ok else "FAIL"), net)
        if not ok:
            fails.append(net)
    stitch_gnd()
    json.dump({"tracks": tracks, "vias": vias}, open(OUT, "w"), indent=0)
    print("failed:", fails, "| tracks", len(tracks), "vias", len(vias))
