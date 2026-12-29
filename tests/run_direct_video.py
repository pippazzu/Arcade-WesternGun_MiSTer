#!/usr/bin/env python3
"""Check that MiSTer knows where the Direct Video picture is after each OSD change.

    python tests/run_direct_video.py

Builds mister/WesternGun.sv with the real hps_io and arcade_video in Verilator,
changes every OSD setting while the core runs, and compares the place and size
MiSTer holds with the picture at the core's outputs. H sync, which moves the
picture, must be reported once on Direct Video; nothing else may be. Needs
Verilator and g++; MSYS2's in C:/msys64/ucrt64 are found by themselves.
"""
# SPDX-License-Identifier: GPL-3.0-or-later
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MISTER = ROOT / 'mister'
OUT = ROOT / 'tests' / 'build' / 'shell'
UCRT = Path('C:/msys64/ucrt64')
sys.path.insert(0, str(ROOT / 'tests'))
import run_sim  # noqa: E402  (tests/run_sim.py)

# name, direct video, status bit, first value, clocks into the picture, reports wanted
CASES = [
    ('H sync, Standard to Board', 1, 12, 0, 3000, 1),
    ('H sync, Standard to Board', 1, 12, 0, 400000, 1),
    ('H sync, Standard to Board', 1, 12, 0, 950000, 1),
    ('H sync, Board to Standard', 1, 12, 1, 3000, 1),
    ('H sync, Board to Standard', 1, 12, 1, 400000, 1),
    ('H sync, Board to Standard', 1, 12, 1, 950000, 1),
    ('H sync, Standard to Board', 0, 12, 0, 400000, 0),
    ('Playing time', 1, 8, 0, 400000, 0),
    ('Levels', 1, 11, 0, 400000, 0),
    ('Brightness', 1, 13, 0, 400000, 0),
    ('Picture', 1, 15, 0, 400000, 0),
    ('Aspect ratio', 1, 121, 0, 400000, 0),
]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    if UCRT.is_dir():
        env['PATH'] = f"{UCRT / 'bin'};C:/msys64/usr/bin;" + env['PATH']
        env['VERILATOR_ROOT'] = (UCRT / 'share/verilator').as_posix()
        env['TMP'] = env['TEMP'] = env['TMPDIR'] = str(OUT)
    root = Path(env.get('VERILATOR_ROOT') or subprocess.check_output(
        ['verilator', '--getenv', 'VERILATOR_ROOT'], text=True, env=env).strip())
    exe = '.exe' if os.name == 'nt' else ''
    verilator = UCRT / 'bin/verilator_bin.exe' if UCRT.is_dir() else 'verilator'
    gxx = UCRT / 'bin/g++.exe' if UCRT.is_dir() else 'g++'

    def run(*cmd, cwd=ROOT):
        r = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if r.returncode:
            sys.exit(r.stdout[-6000:])

    for old in OUT.glob('Vvl_shell*'):
        old.unlink()
    run_sim.make_roms.write_hex(OUT / run_sim.make_roms.HEX_NAME)
    (OUT / 'build_id.v').write_text('`define BUILD_DATE "000000"\n')
    mixer = run_sim.video_mixer_for_icarus(OUT / 'video_mixer.sv')
    sync = run_sim.extract_module(MISTER / 'sys/sys_top.v', 'sync_fix', OUT / 'sync_fix.v')
    rtl = [*sorted((ROOT / 'rtl').glob('*.v')), ROOT / 'rtl/mister/westerngun_core.v']
    sys_ = [MISTER / 'sys' / f for f in ('hps_io.sv', 'arcade_video.v', 'gamma_corr.sv',
                                         'scandoubler.v', 'hq2x.sv', 'video_freezer.sv')]
    run(verilator, '--cc', '-O3', '--x-assign', 'fast', '--x-initial', 'fast', '--no-timing',
        '--output-split', '4000', '-Wno-fatal', '-Wno-lint', '-Wno-TIMESCALEMOD', '-Wno-style',
        '-Wno-PROCASSWIRE', '-Wno-PINMISSING', '-I' + OUT.as_posix(), '-I' + MISTER.as_posix(),
        '--top-module', 'vl_shell', '-Mdir', OUT.as_posix(),
        *(p.as_posix() for p in [*rtl, ROOT / 'tests/shell/vl_shell.sv', MISTER / 'WesternGun.sv',
                                 *sys_, sync, mixer]))
    inc = root / 'include'
    flags = ['-O3', '-w', '-faligned-new', '-I', OUT, '-I', inc, '-I', inc / 'vltstd']
    parts = [*sorted(OUT.glob('Vvl_shell*.cpp')), ROOT / 'tests/shell/vl_shell.cpp',
             inc / 'verilated.cpp', inc / 'verilated_threads.cpp']

    def build(p):
        run(gxx, *flags, '-c', p, '-o', OUT / (p.stem + '.o'), cwd=OUT)
        return OUT / (p.stem + '.o')

    def play(case):
        r = subprocess.run([str(OUT / f'vl_shell{exe}'), *map(str, case[1:])], cwd=OUT,
                           capture_output=True, text=True)
        print(f"{case[0]}, Direct Video {('off', 'on')[case[1]]}, {case[4]} clocks into a picture\n"
              + r.stdout + r.stderr, end='', flush=True)
        return r.returncode == 0

    with ThreadPoolExecutor(max(2, (os.cpu_count() or 4) // 2)) as pool:
        objs = list(pool.map(build, parts))
        run(gxx, '-static', *objs, '-o', OUT / f'vl_shell{exe}', cwd=OUT)
        good = all(list(pool.map(play, CASES)))
    print('PASS' if good else 'FAIL')
    return 0 if good else 1


if __name__ == '__main__':
    sys.exit(main())
