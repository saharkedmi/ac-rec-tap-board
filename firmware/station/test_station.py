"""Checks of the station's decisions, without boards:  python test_station.py"""
import tempfile
from pathlib import Path
import flash_station as fs

GOOD = "\x1b[0;32m[I][factory:001]: FACTORY_TEST rec=PASS wifi=-61 version=1.0.0\x1b[0m\n"
v = lambda log: fs.verdict(fs.parse(log), '1.0.0')
assert v(GOOD) == ''
assert fs.parse(GOOD)['wifi_dbm'] == -61
assert 'REC circuit' in v(GOOD.replace('PASS', 'FAIL'))
assert v('booted') == 'no test result from the firmware'
assert v(GOOD[:60]) == 'no test result from the firmware', 'a half-read line is not a result'
assert 'no Wi-Fi' in v(GOOD.replace('-61', '0'))
assert 'weak radio' in v(GOOD.replace('-61', '-92'))
assert 'expected 1.0.0' in v(GOOD.replace('1.0.0', '0.9.0'))
assert 'crashed' in v(GOOD + 'Guru Meditation Error')
assert fs.name_of('AA:BB:CC:12:34:56') == 'ac-rec-tap-123456'

calls = []
fs.write = lambda mac, image: (calls.append(mac), (True, ''))[1]
fs.read_log = lambda mac, s: GOOD
A, B = 'AA:AA:AA:AA:AA:01', 'AA:AA:AA:AA:AA:02'
with tempfile.TemporaryDirectory() as d:
    fs.HERE, fs.RESULTS = Path(d), Path(d) / 'results.csv'
    fs.is_blank = lambda mac: False
    fs.handle(A, 'x', '1.0.0', set())
    assert calls == [] and not fs.RESULTS.exists(), 'a board with firmware must not be touched'
    fs.handle(A, 'x', '1.0.0', {A})
    fs.is_blank = lambda mac: True
    fs.handle(B, 'x', '1.0.0', set())
    assert calls == [A, B] and [r['mac'] for r in fs.passed()] == [A, B]
    fs.read_log = lambda mac, s: 'booted'
    fs.handle(B, 'x', '1.0.0', set())
    assert [r['mac'] for r in fs.passed()] == [A], 'the latest result counts'
    fs.labels()
    assert 'ac-rec-tap-aaaa01' in (Path(d) / 'labels.html').read_text('utf8')
print('all checks passed')
