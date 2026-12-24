"""Import paired UE .template files via the real WPF UI and compare downloaded JSON."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile

from host_test import ROOT, editor, sync_playwright, tempdir
from orbit_test import settle


def sequence_pairs(projects, destination, compact=False):
    """Rebuild references from the two original segments, never the exported ZIP."""
    sys.path.insert(0, str(ROOT))
    from work.devkit import rose_sequence as rose

    offset, parts = 0, []
    for filename in ('01-base.json', '02-part.json'):
        template = json.loads((projects / filename).read_bytes())
        stop = offset + len(template['entries'])
        parts.append(dict(ids=list(range(offset, stop)), template=template))
        offset = stop
    job = rose.prepare(dict(id='ui-test', parts=parts, fingerprint=rose.STOCK, dreamhouse=True,
                            roseSequence=True, roseCompact=compact))
    route = (json.loads((projects / 'rose-five.json').read_bytes()) if compact else
             json.loads((projects / 'index.json').read_bytes())['rose']['sequence'])
    path = projects / ('RoseFive.zip' if compact else 'RoseFinish.zip')
    if hashlib.sha256(path.read_bytes()).hexdigest() != route['zipSha256']:
        raise ValueError('Sequence archive does not match the workshop recording')
    destination.mkdir()
    files = []
    with zipfile.ZipFile(path) as archive:
        names = sorted(n for n in archive.namelist() if n.endswith('.template'))
        for ix, (name, step, part) in enumerate(zip(names, route['steps'], job['parts'], strict=True), 1):
            prefix = ('Rose5-' if compact else '') + f'{ix:02}-'
            if (name != step['file'] or Path(name).name != name or not name.startswith(prefix)
                    or archive.getinfo(name).file_size > 4 * 1024 * 1024):
                raise ValueError('Unexpected game file in archive')
            data = archive.read(name)
            if hashlib.sha256(data).hexdigest() != step['sha256']:
                raise ValueError(f'{name} differs from the measured game file')
            native = destination / name
            native.write_bytes(data)
            native.with_suffix('.json').write_text(
                json.dumps(part['template'], ensure_ascii=False), encoding='utf-8')
            files.append(native)
    return files


def check_pair(page, native, exact):
    reference = native.with_suffix('.json').read_bytes()
    expected = json.loads(reference)
    page.locator('#open').click()
    page.locator('#skImport').check()
    page.locator('#file').set_input_files(native)
    page.locator('#dialog').wait_for(state='hidden', timeout=45000)
    settle(page, 155)
    page.locator('#export').click()
    with page.expect_download(timeout=30000) as download:
        page.locator('#getJSON').click()
    data = download.value.path().read_bytes()
    if data != page.locator('#json').input_value().encode('utf-8'):
        raise AssertionError(f'{native.name}: text area and download differ')
    if json.loads(data) != expected:
        raise AssertionError(f'{native.name}: exported JSON differs from reference')
    if exact and data != reference:
        raise AssertionError(f'{native.name}: fields match, but JSON bytes differ')
    page.locator('#close').click()
    print(f"{native.stem}: {len(expected['entries'])} entries, "
          f"{'identical bytes' if data == reference else 'identical fields'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', nargs='?', type=Path, default=ROOT / 'outputs/模板锤实测/samples',
                        help='Directory with paired <name>.template and <name>.json files')
    parser.add_argument('--exe', type=Path, default=ROOT / 'outputs/ARK-Architect-V2/ARK Architect.exe')
    parser.add_argument('--exact-bytes', action='store_true', help='Check formatting as well as data')
    parser.add_argument('--rose-sequence', action='store_true',
                        help='Check the nine original segments and the five compact files when installed')
    args = parser.parse_args()
    files = sorted(args.folder.resolve().glob('*.template'))
    if not args.exe.is_file():
        parser.error(f'Desktop executable not found: {args.exe}')
    if not files:
        parser.error(f'No .template files in {args.folder}')
    for file in files:
        if not file.with_suffix('.json').is_file():
            parser.error(f'Missing JSON reference for {file.name}')
    with tempdir() as temp, sync_playwright() as pw, \
            editor(pw, temp, '--empty', exe=args.exe.resolve()) as (_, page, issues):
        page.set_viewport_size({'width': 1520, 'height': 950})
        for native in files:
            check_pair(page, native, args.exact_bytes)
            if issues:
                raise AssertionError(f'{native.name}: WebView errors: {issues}')
        if args.rose_sequence:
            extra = sequence_pairs(args.folder.resolve(), Path(temp) / 'sequence-check')
            if (args.folder/'rose-five.json').is_file():
                extra.extend(sequence_pairs(args.folder.resolve(), Path(temp) / 'compact-check', True))
            for native in extra:
                # These references are generated by Python. Only the original
                # pairs have a literal JSON byte stream saved from the editor.
                check_pair(page, native, False)
                if issues:
                    raise AssertionError(f'{native.name}: WebView errors: {issues}')
            files.extend(extra)
    print(f'PASS: {len(files)} native templates checked in an isolated desktop workspace')


if __name__ == '__main__':
    main()
