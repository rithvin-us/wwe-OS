"""Purchase module event names.

Event *names* belong to the module that raises them — `shared.events` is only
the transport (publish/subscribe), never a place to accumulate business-specific
strings. Other modules or services that want to react to purchase activity
import these constants and `shared.events.subscribe`, never this module's
internals directly.
"""

PURCHASE_BILL_INGESTED = "purchase.bill.ingested"
PURCHASE_BILL_PROCESSED = "purchase.bill.processed"
PURCHASE_BILL_NEEDS_ATTENTION = "purchase.bill.needs_attention"
PURCHASE_BILL_APPROVED = "purchase.bill.approved"
PURCHASE_BILL_REJECTED = "purchase.bill.rejected"
PURCHASE_BILL_PAID = "purchase.bill.paid"
PURCHASE_BILL_UNPAID = "purchase.bill.unpaid"
PURCHASE_BILL_DELETED = "purchase.bill.deleted"
# The bill is accepted as a liability: approved (by the operator or the
# auto-approve rule), or paid without an approval step. Published with
# `posting=bill_posting(bill)`, the plain mapping finance's ledger posts from:
# date, reference, vendor, total, tax, cgst, sgst, igst, itc_eligible,
# currency. PROCESSED (a correction) carries the same mapping, so a bill
# already in the books is reposted with its new figures. Publishing it twice
# is harmless: a bill is posted once.
PURCHASE_BILL_CONFIRMED = "purchase.bill.confirmed"
