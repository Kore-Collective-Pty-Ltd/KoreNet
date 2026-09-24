# KoreNet Ledger Overlay Model - Conceptual Design for FNB Technical Review

This document records a conceptual model for bank-ledger integration, prepared for
technical review. It describes an idea, not a committed specification, and does not
authorize a payment, settlement, credential change, or production activation.

## 1. The base structure

Each KoreNet vault holds two things: a generic table of accounts, links, and pairings
(which bank, which account, how they relate to each other), and a full copy of every
bank's ledger structure - not sharded per bank, every vault holds every bank. A
per-bank mapping defines how KoreNet's generic table data overlays onto that specific
bank's actual ledger schema.

## 2. How a payment works in this model

When funds move, it is not one posting - it is four, split across two ledgers:

1. A debit into KoreNet's own common ledger (the internal record that KoreNet's claim decreased).
2. A debit against wherever the funds are actually held (the real economic event - the
   account that truly loses the money, which may or may not be the same institution as
   the recipient).
3. A credit into KoreNet's local mirror of the bank's ledger (the shadow copy of what
   KoreNet believes the bank's books show).
4. A credit into the structure that represents the bank's own ledger - the thing that,
   when synced, actually moves the credit on the bank's real books.

Two debits, two credits - balanced, but split across ledgers rather than rows of one
ledger. This is the "4-column" idea: not four columns on one line, but four postings
needed to keep multiple mirrored ledgers consistent for one transaction.

## 3. The insight that removes the need for messaging

If KoreNet's local mirror of a bank's ledger were a perfect overlay of the bank's real
ledger - truly isomorphic, always accurate - then posting the credit once, locally,
already is posting it on the bank's real books. There is nothing separate to wait for
confirmation of. The reason banks normally need acknowledgement/confirmation messages
at all is precisely because that overlay is not guaranteed perfect (timing, partial
failures, bank-side events not initiated by KoreNet). A perfect overlay turns a
two-party reconciliation problem into one shared ledger with two views.

## 4. Scaling to many banks

If every bank runs a node holding the same replicated structure, the result is a
network where any two banks can settle directly - the full graph already exists
everywhere, with no need to route through intermediaries. Because every vault already
holds every bank (not a slice), onboarding a new bank does not change the design -
only that bank's specific mapping/overlay is added.

## 5. What has to exist to make this real

The following is required at each bank specifically:

1. Authorization to merge - a peer-level permission between KoreNet and the bank to
   treat the overlay as trusted. This is not a parent/child "subledger" relationship;
   it is two independent ledgers agreeing to converge.
2. A certificate for KoreNet's connecting node, signed by the bank, not by KoreNet -
   since the transport sits on KoreNet's network, the bank is the party that needs the
   ability to independently verify who is connecting.
3. Possibly a client ID and secret - open question whether this adds anything once
   cert-based trust exists, or whether it serves a separate purpose.
4. A trusted topology - an agreed record of which nodes are legitimate participants in
   the network.
5. A two-way ledger sync pipeline - flowing in both directions so drift between the
   overlay and reality is detected and corrected, not just pushed one way.

## 6. Open question for FNB technical review

Does the "perfect overlay" assumption hold well enough in practice for a real bank
relationship, or does the bank's side always require the acknowledgement/confirmation
layer regardless of how accurate the mapping is?

This document records a conceptual model only. No production activation, credential
change, or fund movement is authorized by this document.
