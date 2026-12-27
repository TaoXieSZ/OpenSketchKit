"""Deterministically package handdraw-tech-icons into skills/output/handdraw-tech-icons.zip."""
import argparse
import io
from pathlib import Path
import zipfile

SKILLS_DIR = Path(__file__).resolve().parents[1]
SOURCE = SKILLS_DIR / 'handdraw-tech-icons'
TARGET = SKILLS_DIR / 'output' / 'handdraw-tech-icons.zip'
FIXED_DATE = (2026, 9, 22, 0, 0, 0)


def build_bytes():
    buf = io.BytesIO()
    files = sorted(
        p for p in SOURCE.rglob('*')
        if p.is_file()
        and '__pycache__' not in p.parts
        and p.suffix != '.pyc'
        and p.name != '.DS_Store'
    )
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for path in files:
            arcname = (Path(SOURCE.name) / path.relative_to(SOURCE)).as_posix()
            info = zipfile.ZipInfo(arcname, date_time=FIXED_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o644 & 0xFFFF) << 16
            z.writestr(info, path.read_bytes())
    return buf.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='不写文件，只检查现有 ZIP 与源目录字节一致')
    args = parser.parse_args()
    data = build_bytes()
    if args.check:
        expected = {}
        with zipfile.ZipFile(io.BytesIO(data)) as ez:
            for name in ez.namelist():
                expected[name] = ez.read(name)
        if not TARGET.is_file():
            raise SystemExit('Skill ZIP 不存在；请运行 python3 skills/scripts/package_skill.py 打包')
        with zipfile.ZipFile(TARGET) as z:
            assert z.testzip() is None, 'Skill ZIP 损坏'
            names = {n for n in z.namelist() if not n.endswith('/')}
            if names != set(expected) or any(z.read(n) != expected[n] for n in names & set(expected)):
                raise SystemExit('Skill ZIP 与源目录内容不一致；请运行 python3 skills/scripts/package_skill.py 重新打包')
        print(f'Skill ZIP check PASS: {TARGET.relative_to(SKILLS_DIR.parent)} ({len(expected)} files content-identical)')
        return
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_bytes(data)
    with zipfile.ZipFile(TARGET) as z:
        assert z.testzip() is None
        count = len(z.namelist())
    print(f'Skill ZIP written: {count} files, {len(data)} bytes')


if __name__ == '__main__':
    main()
