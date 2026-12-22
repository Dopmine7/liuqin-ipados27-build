#!/usr/bin/env python3
"""Build QcaBluetooth (targeting QCA6490 / QCA_WCN6855) for Xiaomi Pad 6 Pro (liuqin, SM8475)."""
import argparse, hashlib, json, os, subprocess, sys
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('component', type=Path)
p.add_argument('output', type=Path)
p.add_argument('--tree', type=Path, required=True)
a = p.parse_args()
component = a.component.resolve()
tree = a.tree.resolve()
out = a.output.resolve()
out.mkdir(parents=True, exist_ok=True)
subprocess.run([sys.executable, component / 'tools/prepare-linux.py'], check=True)
bsd = tree / 'build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/bsd/DEVELOPMENT/kern_exec.o.json'
recipe = json.loads('[' + bsd.read_text().strip().rstrip(',') + ']')[0]
cwd = Path(recipe['directory'])
record = tree / 'build/sheng-source-storage/BootDiagExport.command.json'
if record.is_file():
    base = json.loads(record.read_text())
else:
    # Source storage is off in this profile, so its command record is never
    # written; reuse a kernel C file's own compile command as the template
    # (same normalisation as compile_c in build-liuqin-gop-display-27.py).
    base, args, i = [], recipe['arguments'], 0
    while i < len(args):
        value = args[i]
        if value == recipe['file']:
            base += ['-xc', value]
        elif value in ('-MF', '-MT', '-MJ', '-x'):
            i += 1
        elif value == '-Xclang' and args[i + 1].startswith('-W'):
            i += 1
        elif value.startswith('-W') or (value.startswith('-x') and len(value) > 2):
            pass
        else:
            base.append(value)
        i += 1
front = 'src/qbt_tty.c' if os.environ.get('UNIXNU_XNU_TARGET') == 'macosx' else 'src/qbt_transport.c'
qbt_linux_wcn6855 = out / 'qbt_linux.c'
qbt_linux_wcn6855.write_text((component / 'src/qbt_linux.c').read_text().replace('QCA_WCN7850', 'QCA_WCN6855'))
sources = [component / 'src/qbt_core.c', qbt_linux_wcn6855, component / 'src/qbt_geni.c', component / front, component / 'out/linux/btqca.c']
objects = []
for source in sources:
    obj = out / (source.stem + '.o')
    cc = list(base)
    cc[cc.index('-xc') + 1] = str(source)
    cc[cc.index('-o') + 1] = str(obj)
    if '-MF' in cc:
        cc[cc.index('-MF') + 1] = str(obj.with_suffix('.d'))
    cc += ['-I' + str(d) for d in (component / 'include', component / 'src', component / 'shim', component / 'out/linux')]
    cc += ['-Wno-sign-compare']
    (out / (source.stem + '.command.json')).write_text(json.dumps(cc, indent=2) + '\n')
    result = subprocess.run(cc, cwd=cwd, text=True, capture_output=True)
    (out / (source.stem + '.log')).write_text(result.stdout + result.stderr)
    if result.returncode:
        raise SystemExit(result.stdout + result.stderr)
    objects.append(obj)
(out / 'report.json').write_text(json.dumps(dict(
    built=True, hardware_verified=False,
    source={str(s): hashlib.sha256(s.read_bytes()).hexdigest() for s in sources},
    objects={o.name: hashlib.sha256(o.read_bytes()).hexdigest() for o in objects}
), indent=2) + '\n')
for obj in objects:
    print('OBJ ' + str(obj))
