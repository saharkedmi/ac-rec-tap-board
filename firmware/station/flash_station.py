"""Flashing station for the AC REC-tap board v2.

Leave it running and plug boards into USB, several at a time. Every new, blank board is flashed,
started, tested and written to results.csv. Ctrl+C stops it.

  python flash_station.py ac-rec-tap-1.0.0.factory.bin
  python flash_station.py --labels            # make labels.html from the boards that passed

A board passes when: the written flash was verified, the firmware runs with the expected version, the
REC circuit works (Q1 pulls the line, D1 passes it back to GPIO4) and the radio hears a Wi-Fi network.
By eye: the green LED must blink (short flash every 1.5 s, until the board has Wi-Fi). Not covered: the 5 V input on J1 (the board runs from USB here).

Boards that already hold firmware are skipped, so a board from your own home is not overwritten by
accident. To do one on purpose: --reflash AA:BB:CC:DD:EE:FF

Needs: pip install esptool pyserial
"""
import argparse, csv, datetime, html, re, subprocess, sys, tempfile, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / 'results.csv'
FIELDS = ['time', 'mac', 'name', 'result', 'version', 'rec', 'wifi_dbm', 'note']
VID_PID = (0x303A, 0x1001)          # the ESP32-C3's built-in USB Serial/JTAG
MIN_WIFI_DBM = -85                  # the strongest network must be at least this strong
lock = threading.Lock()


def name_of(mac):
    return 'ac-rec-tap-' + mac.replace(':', '').lower()[-6:]


def say(mac, text):
    with lock:
        print(f'{datetime.datetime.now():%H:%M:%S}  {name_of(mac):18} {text}', flush=True)


def boards():
    """{mac: port} of the connected boards."""
    from serial.tools import list_ports
    return {p.serial_number.upper(): p.device for p in list_ports.comports()
            if (p.vid, p.pid) == VID_PID and re.fullmatch(r'([0-9A-F]{2}:){5}[0-9A-F]{2}', (p.serial_number or '').upper())}


def esptool(mac, args, seconds, stub=True):
    """Runs esptool on this board only (a blank board keeps reconnecting, so its port is looked up each time)."""
    port = None
    for _ in range(25):
        port = boards().get(mac)
        if port:
            break
        time.sleep(0.2)
    if not port:
        return False, 'not connected'
    cmd = [sys.executable, '-m', 'esptool', '--chip', 'esp32c3', '--port', port] + ([] if stub else ['--no-stub']) + args
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf8', errors='replace', timeout=seconds)
    except subprocess.TimeoutExpired:
        return False, 'timeout'
    out = r.stdout + r.stderr
    seen = re.search(r'MAC:\s*([0-9a-fA-F:]{17})', out)
    if seen and seen.group(1).upper() != mac:
        return False, 'another board answered on this port'
    return r.returncode == 0, out


def is_blank(mac):
    """True / False, or None when the board could not be read."""
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / 'head.bin'
        for i in range(6):
            # 0x0 = bootloader, 0x10000 = application
            ok = all(esptool(mac, ['--after', 'no-reset', 'read-flash', a, '0x400', str(f) + a], 20, stub=False)[0]
                     for a in ('0x0', '0x10000'))
            if ok:
                return all(set(Path(str(f) + a).read_bytes()) == {0xFF} for a in ('0x0', '0x10000'))
            time.sleep(0.5)
    return None


def write(mac, image):
    out = ''
    for stub in (True, True, False, False):     # some boards refuse the fast loader (stub); without it: ~20 s
        ok, out = esptool(mac, ['write-flash', '--flash-size', '4MB', '0x0', str(image)], 90, stub)
        if ok and 'Hash of data verified' in out:
            return True, ''
        time.sleep(0.5)
    lines = [l.strip() for l in out.splitlines() if 'rror' in l] or [out.strip()[-120:]]
    return False, lines[0][:160]


def read_log(mac, seconds):
    """Restarts the board and returns its log, up to the moment the test results are complete."""
    import serial
    s, data, started, end = None, b'', False, time.time() + seconds
    while time.time() < end:
        try:
            if s is None:
                s = serial.Serial(boards()[mac], 115200, timeout=0.3)
                s.dtr = False
                if not started:
                    s.rts = True
                    time.sleep(0.2)
                    started = True
                s.rts = False
            data += s.read(4096)
        except (KeyError, OSError):             # SerialException is an OSError
            s = None
            time.sleep(0.3)
        r = parse(data.decode('utf8', 'replace'))
        if r['rec'] or r['crash']:
            break
    if s:
        s.close()
    return data.decode('utf8', 'replace')


def parse(log):
    log = re.sub(r'\x1b\[[0-9;]*m', '', log)
    t = re.search(r'FACTORY_TEST rec=(PASS|FAIL) wifi=(-?\d+) version=(\d+\.\d+\.\d+)', log)
    return {'rec': t.group(1) if t else '', 'version': t.group(3) if t else '',
            'wifi_dbm': int(t.group(2)) if t and t.group(2) != '0' else None,
            'crash': bool(re.search(r'Guru Meditation|abort\(\) was called|Brownout', log))}


def verdict(r, version):
    """'' when the board is good, otherwise the reasons."""
    bad = []
    if r['crash']:
        bad.append('firmware crashed')
    if not r['rec']:
        bad.append('no test result from the firmware')
        return '; '.join(bad)
    if r['rec'] == 'FAIL':
        bad.append('REC circuit: check Q1, D1, R1, R2')
    if r['version'] and version and r['version'] != version:
        bad.append(f'version {r["version"]}, expected {version}')
    if r['wifi_dbm'] is None:
        bad.append('no Wi-Fi network heard')
    elif r['wifi_dbm'] < MIN_WIFI_DBM:
        bad.append(f'weak radio ({r["wifi_dbm"]} dBm)')
    return '; '.join(bad)


def record(mac, result, r=None, note=''):
    r = r or {}
    row = dict(time=f'{datetime.datetime.now():%Y-%m-%d %H:%M:%S}', mac=mac, name=name_of(mac), result=result,
               version=r.get('version', ''), rec=r.get('rec', ''), wifi_dbm=r.get('wifi_dbm', ''), note=note)
    with lock:
        new = not RESULTS.exists()
        with RESULTS.open('a', newline='', encoding='utf-8-sig' if new else 'utf8') as f:
            w = csv.DictWriter(f, FIELDS)
            if new:
                w.writeheader()
            w.writerow(row)


def handle(mac, image, version, reflash):
    say(mac, 'connected, checking')
    blank = is_blank(mac)
    if blank is None:
        say(mac, 'FAIL  cannot talk to the board (try another cable, or hold BOOT while plugging in)')
        return record(mac, 'FAIL', note='no communication')
    if not blank and mac not in reflash:
        return say(mac, f'skipped: already has firmware (to overwrite: --reflash {mac})')
    say(mac, 'flashing')
    ok, err = write(mac, image)
    if not ok:
        say(mac, 'FAIL  flashing: ' + err)
        return record(mac, 'FAIL', note='flashing: ' + err)
    say(mac, 'testing')
    r = parse(read_log(mac, 40))
    bad = verdict(r, version)
    record(mac, 'FAIL' if bad else 'PASS', r, bad)
    say(mac, 'FAIL  ' + bad if bad else f'PASS  REC ok, Wi-Fi {r["wifi_dbm"]} dBm. LED blinking? Unplug.')


def passed():
    """The boards whose latest result is PASS."""
    if not RESULTS.exists():
        return []
    with RESULTS.open(encoding='utf-8-sig', newline='') as f:
        last = {row['mac']: row for row in csv.DictReader(f)}
    return [r for r in last.values() if r['result'] == 'PASS']


def labels():
    rows = passed()
    cells = ''.join(f'<div><b>{html.escape(r["name"])}</b><br>1=5V &nbsp; 2=REC &nbsp; 3=GND<br>'
                    f'<small>Wi-Fi: {html.escape(r["name"])} &rarr; 192.168.4.1</small></div>' for r in rows)
    out = HERE / 'labels.html'
    out.write_text('<!doctype html><meta charset="utf-8"><title>Labels</title><style>body{margin:8mm;font:9pt Arial}'
                   'div{display:inline-block;width:55mm;border:1px dashed #999;padding:2mm;margin:1mm}'
                   'small{font-size:7pt}</style>' + cells, encoding='utf8')
    print(f'{len(rows)} labels -> {out}')


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('image', nargs='?', type=Path, help='the .factory.bin file')
    a.add_argument('--reflash', action='append', default=[], metavar='MAC', help='overwrite this board')
    a.add_argument('--labels', action='store_true', help='make labels.html and exit')
    o = a.parse_args()
    if o.labels:
        return labels()
    if not o.image or not o.image.is_file():
        a.error('give the .factory.bin file')
    m = re.search(r'(\d+\.\d+\.\d+)', o.image.name)
    version = m.group(1) if m else ''
    reflash = {x.upper() for x in o.reflash}
    print(f'Image {o.image.name}, version {version or "unknown"}. Plug boards in. Ctrl+C stops.')
    work, gone = {}, {}
    while True:
        now = boards()
        for mac in now:
            gone.pop(mac, None)
            if mac not in work:
                work[mac] = threading.Thread(target=handle, args=(mac, o.image, version, reflash), daemon=True)
                work[mac].start()
        for mac in [m for m in work if m not in now and not work[m].is_alive()]:
            # A board counts as unplugged after 5 s away: restarts drop the USB link for a moment
            if time.time() - gone.setdefault(mac, time.time()) > 5:
                del work[mac], gone[mac]
        time.sleep(0.3)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nstopped')
