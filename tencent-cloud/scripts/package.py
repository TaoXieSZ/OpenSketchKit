"""Create the portable download with assets, libraries, sources and scripts, or check parity."""
from pathlib import Path
import sys
import zipfile
ROOT=Path(__file__).resolve().parents[1]
TARGET=ROOT/'output/tencent-cloud-handdrawn.zip'
paths=[ROOT/'README.md']
paths+=list((ROOT/'output').rglob('*.excalidraw'))+list((ROOT/'output').rglob('*.excalidrawlib'))+[ROOT/'output/index.html']
paths+=list((ROOT/'assets/all').glob('*.svg'))
paths += [ROOT/'assets/all-contact-sheet.png',ROOT/'assets/all-excalidraw-validation.png',ROOT/'assets/preview.png']
paths+=list((ROOT/'scripts').glob('*.py'))+list((ROOT/'scripts').glob('*.cjs'))
paths += [ROOT/'data'/name for name in ['official-icons.zip','source-catalog.json','build-report.json','render-report.json','verification.json','qa-sample.excalidraw']]
expected={(Path('tencent-cloud')/p.relative_to(ROOT)).as_posix():p for p in sorted(set(paths))}
for doc_name in ('LICENSE','NOTICE.md'):
    repo_doc=ROOT.parent/doc_name
    doc_src=repo_doc if repo_doc.is_file() else ROOT/doc_name
    expected[(Path('tencent-cloud')/doc_name).as_posix()]=doc_src
if '--check' in sys.argv:
    if not TARGET.is_file():
        raise SystemExit('ZIP missing; run python3 tencent-cloud/scripts/package.py')
    with zipfile.ZipFile(TARGET) as z:
        assert z.testzip() is None
        names=set(n for n in z.namelist() if not n.endswith('/'))
        assert names==set(expected),(sorted(names-set(expected))[:10],sorted(set(expected)-names)[:10])
        stale=[name for name,p in expected.items() if z.read(name)!=p.read_bytes()]
        assert not stale,stale[:10]
    print(f'ZIP CHECK PASS: {len(expected)} files byte-identical to worktree')
else:
    with zipfile.ZipFile(TARGET,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,p in expected.items():
            info=zipfile.ZipInfo(name,date_time=(2026,9,22,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=(0o644<<16)
            z.writestr(info,p.read_bytes())
    with zipfile.ZipFile(TARGET) as z:
        assert z.testzip() is None
        assert all(z.read(name)==p.read_bytes() for name,p in expected.items())
        count=len(z.namelist())
    print(f'ZIP PASS: {count} files, {TARGET.stat().st_size/1024**2:.1f} MiB')
