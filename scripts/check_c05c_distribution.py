"""Exercise optional reservations from the built wheel in isolated processes."""

from check_c05b_distribution import CASES, main


CASES["independent_reservations"] = '''
from noyau.reservations import Claim, ReservationBook
from noyau.stocks import ResourceKind, StockBin, StockBook, Transfer
stock=StockBook([ResourceKind('r','unit')],[StockBin('a','r',10,10),StockBin('b','r',0,10)])
initial=ReservationBook(stock)
reservation=initial.prepare_reserve('job',[Claim('a',6)])
assert initial.available('a')==10 and reservation.result.available('a')==4
book=initial.commit(reservation)
ticket=reservation.ticket
refused=book.prepare_transfers([Transfer('a','b',3),Transfer('a','b',2)])
assert not refused.accepted and refused.reason=='insufficient_available' and refused.failed_at==1
assert refused.result is None and book.stock is stock and book.reserved('a')==6
plan=book.prepare_transfers([Transfer('a','b',4)],reservation=ticket)
result=book.commit(plan)
assert result.stock.bin('a').quantity==6 and result.stock.bin('b').quantity==4
assert result.reserved('a')==2 and result.available('a')==4
released=result.commit(result.prepare_release(ticket))
assert released.stock is result.stock and released.available('a')==6
assert not released.reservations and released.stock.total('r')==10
loaded=sorted(name for name in sys.modules if name.startswith('noyau.'))
assert loaded==['noyau.reservations','noyau.stocks'],loaded
assert 'tkinter' not in sys.modules and 'numpy' not in sys.modules
print(json.dumps({'loaded_modules':loaded,'late_refusal_preserves_entire_source':True,
                  'stock_and_remaining_claims_published_together':True,
                  'release_does_not_refund_transferred_units':True}))
'''

CASES["reservation_ticket_occurrences"] = '''
from noyau.reservations import Claim, ReservationBook
from noyau.stocks import ResourceKind, StockBin, StockBook, Transfer
stock=StockBook([ResourceKind('r','unit')],[StockBin('a','r',5,5),StockBin('b','r',0,5)])
source=ReservationBook(stock)
proposal=source.prepare_reserve('job',[Claim('a',2)])
old=proposal.ticket
active=source.commit(proposal)
assert source.commit(proposal) is active
try:
    active.commit(proposal)
except ValueError as error:
    assert str(error).startswith('stale_plan:')
else:
    raise AssertionError('stale plan was accepted')
released=active.commit(active.prepare_release(old))
next_proposal=released.prepare_reserve('job',[Claim('a',3)])
current=released.commit(next_proposal)
assert next_proposal.ticket.id==old.id and next_proposal.ticket is not old
assert current.prepare_release(old).reason=='stale_reservation'
assert current.prepare_transfers([Transfer('a','b',1)],reservation=old).reason=='stale_reservation'
foreign=ReservationBook(stock).prepare_release(next_proposal.ticket)
assert not foreign.accepted and foreign.reason=='foreign_reservation'
assert current.stock is stock and current.reserved('a')==3
loaded=sorted(name for name in sys.modules if name.startswith('noyau.'))
assert loaded==['noyau.reservations','noyau.stocks'],loaded
print(json.dumps({'loaded_modules':loaded,'same_source_commit_repeats_same_result':True,
                  'stale_plan_refused':True,'reused_id_does_not_revalidate_old_ticket':True,
                  'foreign_lineage_refused':True}))
'''


if __name__ == "__main__":
    main()
