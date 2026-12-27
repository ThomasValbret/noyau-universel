"""Run named guides' standalone Python examples and check repository doc links."""
from __future__ import annotations
import argparse
import contextlib
import io
import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('documents',nargs='+')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    examples=[]
    for name in args.documents:
        path=(ROOT/name).resolve(strict=True)
        blocks=re.findall(r'^```python\s*\n(.*?)^```\s*$',path.read_text(),re.M|re.S)
        for index,code in enumerate(blocks,1):
            capture=io.StringIO()
            with contextlib.redirect_stdout(capture):
                # Each standalone block has its own language flags. Do not
                # inherit this runner's postponed annotations into the guide.
                exec(compile(code,f'{name}:example-{index}','exec',dont_inherit=True),
                     {'__name__':'__doc_example__'})
            examples.append({'document':name,'example':index,'executed':True,
                             'stdout':capture.getvalue()})
    links=0
    documents=[ROOT/'README.md',*sorted((ROOT/'docs').rglob('*.md'))]
    for path in documents:
        for target in re.findall(r'!?\[[^\]\n]+\]\(([^\s)]+)\)',path.read_text()):
            parsed=urlsplit(target)
            if parsed.scheme or parsed.netloc or not parsed.path:continue
            local=(path.parent/unquote(parsed.path)).resolve()
            if not local.exists():raise SystemExit(f'Broken link: {path.relative_to(ROOT)} -> {target}')
            links+=1
    catalogue=json.loads((ROOT/'catalogue/familles.json').read_text())
    for family in catalogue['families']:
        assert (ROOT/family['document']).is_file(),family['id']
        for name in family.get('implementation',{}).get('paths',[]):
            assert (ROOT/name).exists(),(family['id'],name)
        for name in family.get('implementation',{}).get('contracts',[]):
            assert (ROOT/name).is_file(),(family['id'],name)
    result={'examples':examples,'executed_python_examples':len(examples),
            'relative_link_targets_checked':links,'family_documents_checked':len(catalogue['families']),
            'catalogue_implementation_paths_checked':True,
            'limits':['external links and in-page anchors are not fetched by this script']}
    encoded=json.dumps(result,ensure_ascii=False,indent=2)+'\n'
    if args.output:args.output.write_text(encoded)
    print(encoded,end='')


if __name__=='__main__':main()
