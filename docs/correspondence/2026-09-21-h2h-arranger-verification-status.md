# Letter — H2H Channel Verification Status and Information Request

> **DRAFT — FOR OWNER REVIEW. NOT SENT.**
> Addressed to the third party who arranged the MultiCash H2H access details.
> To be placed on Kore Collective Pty Ltd letterhead and sent by an authorised
> signatory. Recipient name, entity and address to be completed before issue.

---

[KCPL LETTERHEAD]

21 September 2026

[Recipient name]
[Recipient entity]
[Address]

Sent by: [email / secure channel to be confirmed]

Dear [name],

## Re: ČSOB Slovakia MultiCash host-to-host channel — technical verification status and outstanding information

Thank you for arranging the host-to-host access details for the ČSOB Slovakia
MultiCash channel. We have completed our technical verification of the endpoint
you supplied. This letter sets out what we were able to confirm, what remains
outstanding, and what we need from you before any payment instruction can be
transmitted.

We have **not** transmitted any instruction over this channel, and will not do
so until the points at section 3 are closed.

## 1. What we verified

Using the credentials supplied, we confirmed the following against
`212.89.250.135`:

| Item | Observed |
|---|---|
| SFTP service | Reachable on port 50000 (port 22 closed) |
| FTPS service | Reachable on port 21, Pure-FTPd with TLS |
| Host key | `ssh-ed25519 SHA256:EYKjdqF4TRqItDyKwfAEMiwHa/z37df4J0jzHHjoCMk` |
| Authentication | Password only; public-key authentication not offered |
| Session | Authenticates successfully; directory listing succeeds |

The host key above is now pinned in our connector. Our software will refuse to
connect if it changes, so please notify us in advance of any key rotation on
your side.

## 2. Observations requiring your comment

We understand the channel to be intermediated — that files are submitted to this
endpoint and onward-delivered to ČSOB by you, rather than by us directly. On
that basis we raise three points as questions, not conclusions.

**2.1 Host operation.** The address range is registered as `SK-RAINSIDE16` under
maintainer `DATALOCK-MNT`, with reverse DNS in the form `…-soho3.rainside.sk` —
a Slovak hosting provider's range. Please confirm the host is operated by you or
under your control.

**2.2 Account scope.** The account supplied has an interactive shell and is not
restricted to a dedicated transfer directory; it can read other locations on the
host. A service account carrying payment instructions would normally be confined
to its own drop location and authenticated by key rather than password.

**2.3 Confirmation channel.** No inbound path has been specified for `pain.002`
status reports, `camt.053` account statements, or an equivalent confirmation
issued by you. In an intermediated arrangement this matters more, not less: once
a file leaves our systems we have no independent means of establishing whether it
reached the bank, was accepted, or was executed.

## 3. Information required before transmission

Please provide the following:

1. **Host operation.** Confirmation that `212.89.250.135` is operated by you or
   under your control, and identification of the entity that collects files from
   it and submits them to ČSOB.

2. **Authority to submit.** The agreement, mandate or agency appointment under
   which you are authorised to submit payment instructions to ČSOB on our
   behalf, together with your regulatory status in the jurisdiction from which
   that service is provided.

3. **Bank acceptance.** Evidence that ČSOB accepts MultiCash submissions from
   you — your own customer or channel reference with the bank is sufficient. We
   do not need the bank's onboarding pack if you hold the relationship; we do
   need to know the relationship exists.

4. **File specification.** The exact format, naming convention and target
   directory you require, and the ISO 20022 message version you onward-submit
   (we generate `pain.001.001.09`).

5. **Confirmation channel.** How and when we receive confirmation of receipt,
   acceptance and execution — whether bank-issued `pain.002` and `camt.053`
   passed through to us, or a confirmation you issue yourself, and what that
   confirmation is warranted to mean.

6. **Debtor mandate.** The signed mandate or account authority evidencing our
   right to instruct on the account to be debited.

7. **Beneficiary verification.** We hold the Client Information Sheet for
   Trnavská klinika, s.r.o., account `SK86 7500 0000 0040 3467 1206`. Because
   that document reaches us through the same channel as the instruction, it
   cannot corroborate itself. Please arrange any one of:

   a. a bank-issued account confirmation from ČSOB naming the account holder;
   b. an IBAN / account-name verification result from the bank; or
   c. a nominal test transfer, confirmed as received by the beneficiary, before
      the principal amount is released.

   Option (c) requires nothing from you beyond agreement, and is our preference.

## 4. Credential handling

As the account is password-authenticated and not confined to a dedicated
directory, we are treating the supplied credential as requiring replacement. We
would ask that the channel be re-provisioned with:

- a chrooted account limited to our own transfer directories;
- public-key authentication in place of password authentication;
- a freshly issued credential, the current one being retired.

This is our standard requirement for any channel over which payment
instructions are carried, and is not a comment on your arrangements.

## 5. Position

Our payment controls require, as independent preconditions, that the submission
route be evidenced and authorised, that the debtor mandate be on file, and that
available funds be evidenced by a bank-issued statement. None of the three is
presently satisfied. We are therefore unable to transmit any instruction over
this channel, and no instruction has been prepared or queued for transmission.

None of this goes to the commercial arrangement between us. Intermediated
submission is ordinary market practice. Our controls attach to the evidence
rather than to the route — and an intermediated route evidences itself in the
way set out above. We are ready to complete the integration promptly once the
items at section 3 are received.

Yours sincerely,

<br><br>

**Bryan Wayne Maiden**
Chief Executive Officer
For and on behalf of **Kore Collective Pty Ltd**
Registration number 2020/118214/07

---

## Reviewer notes (remove before sending)

- **Deliberately excluded:** the contents of other tenant directories observed on
  the shared host. Those observations were filenames only, concern third parties
  who are not party to this correspondence, and cannot support any conclusion
  about intent. They belong in an internal compliance file, not in external
  correspondence — including them would disclose third-party information and make
  an allegation we cannot substantiate.
- **Beneficiary now named** at section 3.7, since the CIS was supplied by the
  party we are writing to and disclosure adds no risk. The ask is verification,
  not disclosure.
- **Withdrawn since the previous draft:** the absence of inbound statement files
  is not cited. Those directories were created by us on 2026-09-19 and no party
  undertook to populate them; their emptiness evidences nothing.
- **Removed at owner's instruction:** the offer to deal with ČSOB directly. The
  arrangement is intermediated by design, so section 3.3 asks for evidence that
  the intermediary holds the bank relationship rather than seeking to bypass it.
- **Confirm before sending:** recipient identity and address; delivery channel.
  Signatory confirmed: Bryan Wayne Maiden, Chief Executive Officer.
