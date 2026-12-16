#!/usr/bin/env python3
"""Generate the AC REC-tap board (v2, ESP32-C3-WROOM-02) schematic (KiCad 10) from the stock KiCad libraries.

The schematic is produced from this script so the design is reviewable as code and
reproducible. Run:   python gen_schematic.py <kicad-share-dir> <out-dir>
Writes <out-dir>/ac-rec-tap-board.kicad_sch and <out-dir>/ac-rec-tap-board.kicad_sym (project lib).
"""
from __future__ import annotations

import json
import re
import sys
import uuid
from pathlib import Path

KICAD = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"C:/Program Files/KiCad/10.0/share/kicad")
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parents[1] / "kicad"
PROJECT = "ac-rec-tap-board"
ROOT_UUID = str(uuid.uuid5(uuid.NAMESPACE_URL, "ac-rec-tap-board/root"))


def uid(tag: str) -> str:
    """Deterministic UUIDs so regenerating gives a stable diff."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "ac-rec-tap-board/" + tag))


# ----------------------------------------------------------------- s-expression helpers
def sexpr_block(text: str, start: int) -> str:
    depth = 0
    in_str = False
    i = start
    while i < len(text):
        c = text[i]
        if in_str:
            if c == "\\":
                i += 2
                continue
            if c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
        i += 1
    raise ValueError("unbalanced")


_libcache: dict[str, str] = {}


def lib_text(lib: str) -> str:
    if lib not in _libcache:
        _libcache[lib] = (KICAD / "symbols" / f"{lib}.kicad_sym").read_text(encoding="utf-8")
    return _libcache[lib]


def find_symbol(lib: str, name: str) -> str:
    t = lib_text(lib)
    m = re.search(r'\n\t\(symbol "' + re.escape(name) + r'"\n', t)
    if not m:
        raise KeyError(f"{lib}:{name}")
    return sexpr_block(t, m.start() + 2)


def resolve(lib: str, name: str) -> str:
    """Return a flat symbol definition (handles `extends`)."""
    s = find_symbol(lib, name)
    m = re.search(r'\(extends "([^"]+)"\)', s)
    if not m:
        return s
    parent = resolve(lib, m.group(1))

    def prop_blocks(sym: str) -> dict[str, tuple[int, str]]:
        out = {}
        for mm in re.finditer(r'\(property "([^"]+)"', sym):
            out.setdefault(mm.group(1), (mm.start(), sexpr_block(sym, mm.start())))
        return out

    out = parent
    for k, (_, blk) in prop_blocks(s).items():   # child's properties win, whole block
        pb = prop_blocks(out)
        if k in pb:
            out = out.replace(pb[k][1], blk, 1)
        else:
            last = max(pos + len(b_) for pos, b_ in pb.values())
            out = out[:last] + "\n\t\t" + blk + out[last:]
    pname = m.group(1)
    out = out.replace(f'(symbol "{pname}"', f'(symbol "{name}"', 1)
    out = re.sub(r'\(symbol "' + re.escape(pname) + r'_(\d+)_(\d+)"', lambda mm: f'(symbol "{name}_{mm.group(1)}_{mm.group(2)}"', out)
    return out


def pins_of(sym: str) -> dict[str, tuple[float, float, int, str]]:
    """pin number -> (x, y, angle, name) in symbol coordinates (y up)."""
    res = {}
    for m in re.finditer(r'\(pin \w+ \w+\s*\(at ([-\d.]+) ([-\d.]+) (\d+)\).*?\(name "([^"]*)".*?\(number "([^"]*)"', sym, re.S):
        x, y, a, nm, num = float(m.group(1)), float(m.group(2)), int(m.group(3)), m.group(4), m.group(5)
        res[num] = (x, y, a, nm)
    return res


# ----------------------------------------------------------------- custom symbols (project lib)
def tps22918_symbol() -> str:
    s = resolve("Power_Management", "TPS22917DBV")
    s = s.replace('(symbol "TPS22917DBV', '(symbol "TPS22918DBV')
    s = re.sub(r'\(property "Value" "[^"]*"', '(property "Value" "TPS22918DBV"', s, count=1)
    s = re.sub(r'\(property "Datasheet" "[^"]*"', '(property "Datasheet" "https://www.ti.com/lit/ds/symlink/tps22918.pdf"', s, count=1)
    s = re.sub(r'\(property "Description" "[^"]*"', '(property "Description" "5.5V 2A 52mOhm load switch, adjustable rise time (CT) and quick output discharge (QOD), SOT-23-6"', s, count=1)
    return s


exec(open(Path(__file__).with_name("design_v2.py"), encoding="utf-8").read())


def lib_id_split(lib_id: str) -> tuple[str, str]:
    return tuple(lib_id.split(":", 1))  # type: ignore[return-value]


def build() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    custom = {"TPS22918DBV": tps22918_symbol()}
    # project symbol library
    (OUT / f"{PROJECT}.kicad_sym").write_text(
        '(kicad_symbol_lib\n\t(version 20251024)\n\t(generator "gen_schematic.py")\n\t(generator_version "10.0")\n\t'
        + "\n\t".join(custom.values()) + "\n)\n", encoding="utf-8")

    lib_defs: dict[str, str] = {}
    pinmaps: dict[str, dict] = {}
    for p in PARTS:
        lid = p[1]
        if lid in lib_defs:
            continue
        lib, name = lib_id_split(lid)
        s = custom[name] if lib == PROJECT else resolve(lib, name)
        pinmaps[lid] = pins_of(s)
        lib_defs[lid] = s.replace(f'(symbol "{name}"', f'(symbol "{lid}"', 1)

    items: list[str] = []
    for ref, lid, value, fp, x, y, rot, nets, extra in PARTS:
        su = uid("sym/" + ref)
        import math as _m
        _pins = pinmaps[lid]
        _rot = [(px * _m.cos(_m.radians(rot)) - py * _m.sin(_m.radians(rot)), px * _m.sin(_m.radians(rot)) + py * _m.cos(_m.radians(rot))) for px, py, _, _ in _pins.values()]
        if ref in FIELDS:
            rdx, rdy, vdx, vdy, jst = FIELDS[ref]
        elif len(_pins) == 2 and abs(_rot[0][0] - _rot[1][0]) < 0.1:      # vertical 2-pin part
            rdx, rdy, vdx, vdy, jst = 3.81, -1.27, 3.81, 1.27, "left"
        elif len(_pins) == 2:                                               # horizontal 2-pin part
            rdx, rdy, vdx, vdy, jst = 0, -3.18, 0, 3.18, None
        else:
            rdx, rdy, vdx, vdy, jst = 0, -6.35, 0, 6.35, None
        _j = f" (justify {jst})" if jst else ""
        props = [
            f'(property "Reference" "{ref}" (at {x + rdx} {y + rdy} {rot % 180}) (effects (font (size 1.27 1.27)){_j}))',
            f'(property "Value" "{value}" (at {x + vdx} {y + vdy} {rot % 180}) (effects (font (size 1.27 1.27)){_j}))',
            f'(property "Footprint" "{fp}" (at {x} {y} 0) (effects (font (size 1.27 1.27)) (hide yes)))',
            f'(property "Datasheet" "" (at {x} {y} 0) (effects (font (size 1.27 1.27)) (hide yes)))',
        ]
        for k, v in extra.items():
            props.append(f'(property "{k}" {json.dumps(v)} (at {x} {y} 0) (effects (font (size 1.27 1.27)) (hide yes)))')
        pins = pinmaps[lid]
        pin_uuid = "\n".join(f'(pin "{n}" (uuid "{uid(f"pin/{ref}/{n}")}"))' for n in pins)
        is_power = ref.startswith("#")
        items.append(f'''(symbol (lib_id "{lid}") (at {x} {y} {rot}) (unit 1) (exclude_from_sim no) (in_bom {"no" if is_power or ref.startswith(("TP", "H")) else "yes"}) (on_board {"no" if is_power else "yes"}) (dnp {"yes" if extra.get("DNP") else "no"})
		(uuid "{su}")
		{" ".join(props)}
		{pin_uuid}
		(instances (project "{PROJECT}" (path "/{ROOT_UUID}" (reference "{ref}") (unit 1))))
	)''')
        # wire stub + label on every connected pin
        _done = set()
        for num, net in nets.items():
            px, py, ang, _ = pins[num]
            if (px, py) in _done:
                continue
            _done.add((px, py))
            # rotate symbol coords (y up) by rot, then flip to schematic (y down)
            import math
            r = math.radians(rot)
            rx = px * math.cos(r) - py * math.sin(r)
            ry = px * math.sin(r) + py * math.cos(r)
            ax, ay = x + rx, y - ry
            a = (ang + rot) % 360
            # outward direction from the pin end (opposite to the pin's direction into the body)
            dx, dy = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}[a]
            ex, ey = round(ax + dx * 2.54, 2), round(ay + dy * 2.54, 2)
            ax, ay = round(ax, 2), round(ay, 2)
            items.append(f'(wire (pts (xy {ax} {ay}) (xy {ex} {ey})) (stroke (width 0) (type default)) (uuid "{uid(f"w/{ref}/{num}")}"))')
            lang = {(-1, 0): 180, (1, 0): 0, (0, 1): 270, (0, -1): 90}[(dx, dy)]
            just = "right" if lang == 180 else "left"
            items.append(f'(global_label "{net}" (shape passive) (at {ex} {ey} {lang}) (fields_autoplaced yes) (effects (font (size 1.27 1.27)) (justify {just})) (uuid "{uid(f"l/{ref}/{num}")}") '
                         f'(property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {ex} {ey} 0) (effects (font (size 1.27 1.27)) (hide yes))))')
        # no-connect flags on unused U1 pins
        if ref in NC_PINS:
            _used = {pins[n][:2] for n in nets}
            for num, (px, py, ang, _) in pins.items():
                if num not in nets and (px, py) not in _used:
                    items.append(f'(no_connect (at {round(x + px, 2)} {round(y - py, 2)}) (uuid "{uid(f"nc/{ref}/{num}")}"))')

    for i, (x, y, txt) in enumerate(NOTES):
        items.append(f'(text {json.dumps(txt)} (exclude_from_sim no) (at {x} {y} 0) (effects (font (size 1.27 1.27)) (justify left bottom)) (uuid "{uid(f"note/{i}")}"))')

    sch = f'''(kicad_sch
	(version 20250610)
	(generator "gen_schematic.py")
	(generator_version "10.0")
	(uuid "{ROOT_UUID}")
	(paper "A3")
	(title_block
		(title "AC REC-tap board v2 (ESP32-C3-WROOM-02)")
		(date "2026-12-16")
		(rev "2.0")
		(company "ac-rec-tap-board")
		(comment 1 "Sniff the AC remote and inject frames on the IR receiver's demodulated REC line")
		(comment 2 "MIT license")
	)
	(lib_symbols
		{chr(10).join(lib_defs.values())}
	)
	{chr(10).join(items)}
	(sheet_instances (path "/" (page "1")))
	(embedded_fonts no)
)
'''
    (OUT / f"{PROJECT}.kicad_sch").write_text(sch, encoding="utf-8")
    # net list for the PCB generator
    nets = {p[0]: {"fp": p[3], "value": p[2], "nets": p[7], "uuid": uid("sym/" + p[0]), "fields": p[8]}
            for p in PARTS if not p[0].startswith("#")}
    (OUT / "netlist.json").write_text(json.dumps(nets, indent=1), encoding="utf-8")
    libs = sorted({p[1].split(":")[0] for p in PARTS} - {PROJECT})
    fplibs = sorted({p[3].split(":")[0] for p in PARTS if p[3]} - {PROJECT})
    sym = ['(sym_lib_table', '  (version 7)', f'  (lib (name "{PROJECT}")(type "KiCad")(uri "${{KIPRJMOD}}/{PROJECT}.kicad_sym")(options "")(descr "Project symbols"))']
    sym += [f'  (lib (name "{l}")(type "KiCad")(uri "${{KICAD10_SYMBOL_DIR}}/{l}.kicad_sym")(options "")(descr ""))' for l in libs]
    fp = ['(fp_lib_table', '  (version 7)', f'  (lib (name "{PROJECT}")(type "KiCad")(uri "${{KIPRJMOD}}/{PROJECT}.pretty")(options "")(descr "Project footprints"))']
    fp += [f'  (lib (name "{l}")(type "KiCad")(uri "${{KICAD10_FOOTPRINT_DIR}}/{l}.pretty")(options "")(descr ""))' for l in fplibs]
    (OUT / "sym-lib-table").write_text("\n".join(sym + [")"]) + "\n", encoding="utf-8")
    (OUT / "fp-lib-table").write_text("\n".join(fp + [")"]) + "\n", encoding="utf-8")
    print("ok", OUT)


if __name__ == "__main__":
    build()
