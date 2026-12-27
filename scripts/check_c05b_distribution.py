"""Exercise the independent capacity network and its optional stock bridge."""
from check_c05_distribution import CASES, main

CASES['independent_network'] = '''
from noyau.networks import Network, Link, Demand, NetworkBudgetExceeded
net=Network('r',['a','b'],[Link('x','a','b',3,one_way=True)])
result=net.allocate({'a':5},[Demand('first','b',2),Demand('second','b',2)])
assert dict(result.delivered)=={'first':2,'second':1}
assert result.missing['second']==1
try: net.allocate({'a':5},[Demand('d','b',3)],max_link_checks=0)
except NetworkBudgetExceeded as error: assert error.link_checks==0
else: raise AssertionError('budget must refuse')
loaded=sorted(n for n in sys.modules if n.startswith('noyau.'))
assert loaded==['noyau.networks'],loaded
print(json.dumps({'loaded_modules':loaded,'priority_and_budget':True}))
'''

CASES['network_stock_bridge'] = '''
from noyau.networks import Network, Link
from noyau.network_stocks import Delivery, prepare_delivery
from noyau.stocks import StockBook, StockBin, ResourceKind
net=Network('r',['a','x','b','y'],[Link('ax','a','x',3),Link('by','b','y',4)])
stock=StockBook([ResourceKind('r','unit')],[StockBin('a','r',3,3),StockBin('b','r',4,4),StockBin('x','r',0,3),StockBin('y','r',0,4)])
result=prepare_delivery(net,stock,{'a':'a','b':'b'},[Delivery('x','x',4),Delivery('y','y',4)],source_limits={'a':2,'b':4})
assert [(t.source,t.target,t.quantity) for t in result.plan.transfers]==[('a','x',2),('b','y',4)]
assert result.capacity_missing['x']==1 and result.missing['x']==2
after=stock.commit(result.plan)
assert after.total('r')==stock.total('r')==7
assert result.network is net
loaded=sorted(n for n in sys.modules if n.startswith('noyau.'))
assert loaded==['noyau.network_stocks','noyau.networks','noyau.stocks'],loaded
print(json.dumps({'loaded_modules':loaded,'no_disconnected_transfer':True,'exact_conserved_total':True}))
'''

if __name__ == '__main__':
    main()
