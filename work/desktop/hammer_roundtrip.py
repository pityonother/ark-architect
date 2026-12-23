"""Import paired UE .template files via the real WPF UI and compare downloaded JSON."""
import argparse
import json
from pathlib import Path

from host_test import ROOT, editor, sync_playwright, tempdir
from orbit_test import settle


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
    print(f'PASS: {len(files)} native templates checked in an isolated desktop workspace')


if __name__ == '__main__':
    main()
