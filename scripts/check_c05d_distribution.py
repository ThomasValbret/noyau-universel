"""Install the C05d wheel offline and exercise its isolated public contracts.

The scenario catalogue extends C05c. Unlike the earlier ZIP-import runner,
this runner installs the wheel into a temporary target, then starts each case
from an empty directory with isolated Python and site initialization disabled.
"""

from __future__ import annotations

import argparse
from email.parser import Parser
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from check_c05c_distribution import CASES as PREVIOUS_CASES
from check_c04_distribution import MOTION_CASES


ROOT = Path(__file__).resolve().parents[1]
CASES = dict(PREVIOUS_CASES)

CASES["independent_transformations"] = '''
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.transformations import BalanceLaw, Recipe, ResourcePort, prepare_transformation, commit_transformation
source=StockBook([ResourceKind('r','count'),ResourceKind('p','count'),ResourceKind('w','count')],
                [StockBin('a','r',9,9),StockBin('b','p',0,9),StockBin('c','w',0,9)])
law=BalanceLaw('declared-count','unit',{'r':1,'p':1,'w':1})
recipe=Recipe('convert/v1',1,[ResourcePort('input','r',3)],
              [ResourcePort('product','p',2),ResourcePort('remainder','w',1)],balances=[law])
plan=prepare_transformation(source,recipe,{'input':'a','product':'b','remainder':'c'},batches=2)
assert plan.accepted and source.bin('a').quantity==9
result=commit_transformation(source,plan)
assert (result.bin('a').quantity,result.bin('b').quantity,result.bin('c').quantity)==(3,4,2)
assert (result.total('r'),result.total('p'),result.total('w'))==(3,4,2)
assert [(row.incoming,row.outgoing) for row in plan.balances]==[(6,6)]
assert result.revision==1 and result.kinds is source.kinds
refused=prepare_transformation(result,recipe,{'input':'a','product':'b','remainder':'c'},batches=2)
assert not refused.accepted and refused.reason=='insufficient_stock' and refused.result is None
loaded=sorted(name for name in sys.modules if name.startswith('noyau.'))
assert loaded==['noyau.stocks','noyau.transformations'],loaded
print(json.dumps({'loaded_modules':loaded,'typed_totals_updated':True,
                  'declared_balance_checked':True,'refusal_preserves_source':True}))
'''

CASES["transformation_boundaries_and_balance"] = '''
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.transformations import BalanceLaw, Recipe, ResourcePort, prepare_transformation, commit_transformation
kinds=[ResourceKind(name,'count') for name in ('r','p','u','w')]
source=StockBook(kinds,[StockBin('a','r',4,4),StockBin('b','p',0,4)])
law=BalanceLaw('declared-count','unit',{'r':1,'p':1,'u':1,'w':1})
recipe=Recipe('open/v1',1,[ResourcePort('input','r',2)],[ResourcePort('product','p',2)],
              imports=[ResourcePort('supply','u',1)],exports=[ResourcePort('release','w',1)],balances=[law])
plan=prepare_transformation(source,recipe,{'input':'a','product':'b'},
                            boundaries={'supply':'external-reservoir','release':'environment'})
assert plan.accepted
result=commit_transformation(source,plan)
assert result.bin('a').quantity==2 and result.bin('b').quantity==2
assert result.total('u')==result.total('w')==0
assert {(row.port,row.boundary,row.resource,row.quantity,row.direction) for row in plan.exchanges}=={
    ('supply','external-reservoir','u',1,'import'),('release','environment','w',1,'export')}
assert [(row.incoming,row.outgoing) for row in plan.balances]==[(3,3)]
try:
    Recipe('bad/v1',1,[ResourcePort('input','r',1)],[ResourcePort('output','p',2)],balances=[law])
except ValueError:
    pass
else:
    raise AssertionError('unbalanced recipe admitted')
loaded=sorted(name for name in sys.modules if name.startswith('noyau.'))
assert loaded==['noyau.stocks','noyau.transformations'],loaded
print(json.dumps({'loaded_modules':loaded,'named_import_and_export':True,
                  'missing_owned_boundary_stock_not_invented':True,'unbalanced_definition_refused':True}))
'''

CASES["reserved_cost_and_effect_publication"] = '''
from noyau.commands import Accept, Reject
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.reservations import Claim, ReservationBook
from noyau.transformations import BalanceLaw, Recipe, ResourcePort
from noyau.reserved_transformations import prepare_reserved_transformation
from noyau.resource_actions import EffectRule, ResourceState
stock=StockBook([ResourceKind('r','count'),ResourceKind('p','count')],
                [StockBin('a','r',10,10),StockBin('b','p',0,10)])
book=ReservationBook(stock)
book=book.commit(book.prepare_reserve('other',[Claim('a',2)]))
acquisition=book.prepare_reserve('job',[Claim('a',6)])
book=book.commit(acquisition)
recipe=Recipe('convert/v1',1,[ResourcePort('input','r',2)],[ResourcePort('product','p',1)],
              balances=[BalanceLaw('declared-count','unit',{'r':1,'p':2})])
cost=prepare_reserved_transformation(book,recipe,{'input':'a','product':'b'},batches=2,
                                      reservation=acquisition.ticket)
assert cost.accepted
state=ResourceState(book,{'completed':0})
def refuse(data,payload,resource_plan):
    data['completed']=99
    return Reject('effect_unavailable',{'attempted':True})
refused=state.prepare(cost,rule=EffectRule('refuse/v1',1,refuse))
assert not refused.accepted and refused.failed_stage=='effect'
assert refused.result is None and refused.resource_plan is None
assert state.data=={'completed':0} and state.resources is book
assert state.resources.stock is stock and book.reserved('a')==8
def finish(data,payload,resource_plan):
    data['completed']+=payload['count']
    return Accept(data,{'used':resource_plan.transformation.debits['a']})
plan=state.prepare(cost,rule=EffectRule('finish/v1',1,finish),payload={'count':2})
result=state.commit(plan)
assert result.data=={'completed':2} and plan.effect_result=={'used':4}
assert result.resources.stock.bin('a').quantity==6 and result.resources.stock.bin('b').quantity==2
assert dict(result.resources.reservations['job'].claims)=={'a':2}
assert dict(result.resources.reservations['other'].claims)=={'a':2}
assert result.resources.reservations['job'].ticket is acquisition.ticket
assert state.commit(plan) is result
try:
    result.commit(plan)
except ValueError as error:
    assert str(error).startswith('stale_action_plan:')
else:
    raise AssertionError('stale action plan admitted')
loaded=sorted(name for name in sys.modules if name.startswith('noyau.'))
assert 'noyau.temporal' not in loaded and 'noyau.networks' not in loaded
assert not any('graphics' in name for name in loaded)
print(json.dumps({'loaded_modules':loaded,'rejected_effect_leaves_cost_unpublished':True,
                  'accepted_cost_claims_and_effect_published_together':True,
                  'stale_action_refused':True}))
'''

CASES["pure_effect_without_resources"] = '''
from noyau.commands import Accept
from noyau.resource_actions import EffectRule, ResourceState
original={'steps':[]}
state=ResourceState(None,original)
original['steps'].append('external-mutation')
assert state.data=={'steps':[]}
def append(data,payload,resource_plan):
    assert resource_plan is None
    data['steps'].append(payload['name'])
    return Accept(data,{'done':True})
rule=EffectRule('append/v1',1,append,parameters={'profile':'abstract'})
payload={'name':'accepted'}
plan=state.prepare(rule=rule,payload=payload)
payload['name']='late-mutation'
result=state.commit(plan)
assert result.resources is None and result.data=={'steps':['accepted']}
copy=result.data
copy['steps'].clear()
assert result.data=={'steps':['accepted']} and state.data=={'steps':[]}
assert result.revision==1 and state.revision==0
loaded=sorted(name for name in sys.modules if name.startswith('noyau.'))
assert 'noyau.transformations' not in loaded and 'noyau.reserved_transformations' not in loaded
assert 'noyau.temporal' not in loaded and 'noyau.networks' not in loaded
assert not any('graphics' in name for name in loaded)
assert 'tkinter' not in sys.modules and 'numpy' not in sys.modules
print(json.dumps({'loaded_modules':loaded,'resources_optional':True,
                  'input_and_result_aliases_detached':True,'conversion_modules_not_loaded':True}))
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--include-motion", action="store_true")
    args = parser.parse_args()
    wheel = args.wheel.resolve(strict=True)
    with zipfile.ZipFile(wheel) as package:
        metadata = [name for name in package.namelist() if name.endswith(".dist-info/METADATA")]
        assert len(metadata) == 1
        info = Parser().parsestr(package.read(metadata[0]).decode("utf-8"))
        assert info["Version"] == args.version
        assert not info.get_all("Requires-Dist")
        readme = (ROOT / "README.md").read_text()
        assert info.get_payload() == readme, "wheel README differs from repository"
        modules = sorted(name for name in package.namelist()
                         if name.startswith("noyau/") and name.endswith(".py"))
        assert {"noyau/transformations.py", "noyau/reserved_transformations.py",
                "noyau/resource_actions.py"} <= set(modules)

    results = []
    with tempfile.TemporaryDirectory(prefix="c05d-installed-") as temporary:
        temporary = Path(temporary)
        target = temporary / "installed"
        installation = subprocess.run(
            [sys.executable, "-m", "pip", "--isolated", "install", "--no-index", "--no-deps",
             "--no-compile", "--disable-pip-version-check", "--target", str(target), str(wheel)],
            cwd=temporary, text=True, capture_output=True)
        if installation.returncode:
            raise SystemExit(f"offline installation failed ({installation.returncode})\n"
                             f"{installation.stdout}\n{installation.stderr}")
        selected = CASES | MOTION_CASES if args.include_motion else CASES
        for number, (name, body) in enumerate(selected.items()):
            working = temporary / f"case-{number:02d}"
            working.mkdir()
            code = (
                "import json,sys\nfrom pathlib import Path\n"
                f"sys.path.insert(0,{str(target)!r})\nimport noyau\n"
                f"assert noyau.__version__=={args.version!r}\n"
                f"assert Path(noyau.__file__).resolve().is_relative_to(Path({str(target)!r}))\n"
                + body
            )
            completed = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", code],
                                       cwd=working, text=True, capture_output=True)
            if completed.returncode:
                raise SystemExit(f"{name} failed ({completed.returncode})\n"
                                 f"{completed.stdout}\n{completed.stderr}")
            results.append({"case": name, "exit_code": 0, "isolated": True, "no_site": True,
                            "installed_target": True, "empty_working_directory": True,
                            **json.loads(completed.stdout.strip().splitlines()[-1])})
    receipt = {
        "wheel": wheel.name, "version": args.version, "size_bytes": wheel.stat().st_size,
        "sha256": hashlib.sha256(wheel.read_bytes()).hexdigest(),
        "runtime_dependencies": [], "module_count": len(modules), "modules": modules,
        "readme_matches_repository": True,
        "build_command": "python3 -m pip wheel . --no-deps --no-build-isolation --no-index --wheel-dir dist",
        "install_command": (
            "python3 -m pip --isolated install --no-index --no-deps --no-compile "
            "--disable-pip-version-check --target <temporary-target> <wheel>"),
        "installation_exit_code": 0,
        "cases": results,
    }
    encoded = json.dumps(receipt, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(encoded)
    print(encoded, end="")


if __name__ == "__main__":
    main()
