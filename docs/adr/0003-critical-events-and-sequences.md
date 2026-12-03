# ADR-0003: Critical event subscribers and a platform sequences capability

- **Status:** Accepted
- **Date:** 2026-12-03
- **Deciders:** Operator (owner), with Claude Code

## Context

Phase 2 adds a double-entry ledger to `modules/finance`. An issued invoice, a
cancelled invoice or a confirmed purchase bill must post journal entries. Two
gaps in the platform stood in the way.

**Events could not carry a must-succeed write.** `shared.events.publish`
swallowed every subscriber error, so a failed posting would leave an invoice
with no ledger entry and nobody told. Most financial `publish` calls also ran
after the service's `transaction.atomic()` block had committed, so a
subscriber could not join the publisher's write even if its error were
raised.

**Numbering lived in finance.** Invoice numbers came from finance's own
locked counter table (`finance_invoice_sequence`). Delivery challans (assets)
need the same gap-free, locked numbering, and a module may not import
another. Ledger journal entries will need it too.

## Decision

1. **Critical subscribers.** `subscribe(event, handler, critical=True)`
   registers a handler that is part of the publisher's write:
   - critical subscribers run first, then ordinary ones;
   - a critical subscriber's exception propagates to the publisher, so its
     transaction rolls back;
   - `publish` raises `EventOutsideTransactionError` when an event with
     critical subscribers is published outside `transaction.atomic()`. The
     atomic block a test case wraps around each test does not count, so tests
     catch a publisher that forgot its transaction.

   Ordinary subscribers keep their contract: an error is logged and
   swallowed. Inside a transaction each one now runs in a savepoint, so a
   failed query in a subscriber cannot abort the publisher's transaction on
   PostgreSQL.
2. **Financial events are published inside their atomic blocks.** Invoice
   generate, import, correct, cancel and delete, and purchase bill ingest,
   correct, mark paid, unmark paid and delete, now publish inside the
   transaction that saved the change.
3. **`platform/sequences`.** One `Sequence` row per (tenant, key); the owning
   module chooses the key, for example `finance.invoice/2026-27` or
   `assets.dc/2026-27`. `SequenceService` offers `peek`, `reserve` and
   `reconcile`, locks the row with `SELECT ... FOR UPDATE`, and takes a
   `floor` (the highest number already in the caller's register) so the
   register always wins over the counter. Finance's counter rows move into it
   (migration `finance 0005`) and its table is dropped. Delivery challans
   with a blank number now get the next `<serial>/<financial year>` from it.

## Consequences

- A ledger posting can be a critical subscriber: an invoice and its journal
  entry commit together or not at all.
- An ordinary subscriber with an outside effect (a notification) now runs
  before the publisher's transaction commits. If a later step in that
  transaction fails, the effect has already happened. Today every publish is
  the last step of its transaction, so this has not changed behaviour.
- A failing critical subscriber blocks the business action. That is the
  intent, and it means critical subscribers must be few and well tested.
- Every new numbered document uses `SequenceService` instead of a counter
  table of its own.
- `financial_year_for` now lives in `sequences.services`; finance re-exports
  it.

## Alternatives considered

- **Call the ledger directly from the invoice service.** Simple, but the
  ledger is a separate concern and modules must not grow hidden couplings;
  events keep the posting rules in one place.
- **Run ordinary subscribers on commit (`transaction.on_commit`).** Removes
  the side-effect-before-commit risk, but test transactions never commit, so
  every existing subscriber test would need rewriting. Left for when the bus
  moves to a queue.
- **Keep the counter in finance and copy it into assets.** Two copies of the
  same locking rules; rejected.
