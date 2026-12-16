#!/usr/bin/env bash
# Regenerate the whole hardware package: schematic -> ERC -> netlist -> place -> autoroute -> PCB -> DRC -> outputs.
# Usage: tools/build.sh [--no-export]      (KiCad 10 at $KICAD_DIR or the default per-user install)
set -euo pipefail
K="${KICAD_DIR:-$LOCALAPPDATA/Programs/KiCad/10.0}"
CLI="$K/bin/kicad-cli.exe"; PY="$K/bin/python.exe"; SHARE="$K/share/kicad"
cd "$(dirname "$0")/.."
N=ac-rec-tap-board; B=kicad/$N.kicad_pcb; S=kicad/$N.kicad_sch
python -X utf8 tools/gen_schematic.py "$SHARE" kicad
"$CLI" sch erc --severity-all --format json -o kicad/erc.json "$S" >/dev/null
"$CLI" sch export netlist -o kicad/$N.net "$S" >/dev/null
rm -f kicad/routes.json
python -X utf8 tools/gen_usbc3d.py kicad/3d >/dev/null
"$PY" tools/gen_pcb.py "$SHARE" kicad >/dev/null                 # placement only -> geometry.json
python -X utf8 tools/autoroute.py kicad/geometry.json kicad/routes.json
"$PY" tools/gen_pcb.py "$SHARE" kicad                            # placement + routes
"$CLI" pcb drc --severity-all --schematic-parity --refill-zones --save-board --format json -o kicad/drc.json "$B" >/dev/null
python -X utf8 tools/report.py kicad/erc.json kicad/drc.json

[ "${1:-}" = "--no-export" ] && exit 0
rm -rf fab docs/img && mkdir -p fab/gerbers docs/img 3d
"$CLI" sch export pdf -o docs/$N-schematic.pdf "$S" >/dev/null
"$CLI" sch export svg --exclude-drawing-sheet -o docs/img "$S" >/dev/null && mv docs/img/$N.svg docs/img/schematic.svg
"$CLI" pcb export pdf --layers "F.Cu,F.Silkscreen,F.Fab,Edge.Cuts" --mode-single -o docs/$N-assembly-top.pdf "$B" >/dev/null
"$CLI" pcb export gerbers --use-drill-file-origin --layers "F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts" -o fab/gerbers/ "$B" >/dev/null
"$CLI" pcb export drill --drill-origin plot --format excellon --excellon-separate-th --generate-map --map-format gerberx2 -o fab/gerbers/ "$B" >/dev/null
( cd fab/gerbers && python -c "import zipfile,os; z=zipfile.ZipFile('../$N-gerbers.zip','w',zipfile.ZIP_DEFLATED); [z.write(f) for f in sorted(os.listdir('.'))]" )
"$CLI" pcb export pos --use-drill-file-origin --side both --format csv --units mm --exclude-dnp -o fab/$N-pos.csv "$B" >/dev/null
"$CLI" pcb export step --subst-models --include-tracks --include-zones --force -o 3d/$N.step "$B" >/dev/null
R() { "$CLI" pcb render --quality high --background opaque "$@" >/dev/null; }
R --side top --width 1100 --height 2000 --zoom 0.95 -o docs/img/pcb-top.png "$B"
R --side bottom --width 1100 --height 2000 --zoom 0.95 -o docs/img/pcb-bottom.png "$B"
R --perspective --rotate "-50,0,30" --zoom 0.85 --width 1600 --height 1200 -o docs/img/pcb-iso.png "$B"
R --side right --zoom 0.9 --width 1600 --height 700 -o docs/img/pcb-side.png "$B"
python -X utf8 tools/make_bom.py kicad/netlist.json fab/$N-pos.csv fab BOM.md
echo "outputs done"
