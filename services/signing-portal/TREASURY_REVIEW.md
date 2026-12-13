# Treasury portal review

This is an optional document review for seven named recipients. Four distinct
Microsoft 365 reviewers complete the portal envelope. The Legal contact has
read access to the document, signatures and audit history. Confirm the
contact is authorised for that data. Legal cannot vote on this review.

The trusted issuer uses the existing EnvelopeStore.create_envelope interface.
Only pass treasury_review for an approved Treasury review. Supply a vetted
list of seven different people, one sign-in address per person, and the
separate Legal contact. Keep the original evidence for both escrows.

    store.create_envelope(
        subject=subject,
        message=message,
        payload=review_document,
        created_by=issuer,
        signers=approved_reviewers,
        treasury_review={"legalName": legal_name, "legalEmail": legal_email},
    )

The review document should identify both escrow references, the source
envelope, the reason for reissue and a reference to the Legal evidence.
Check the existing envelope and approval status before controlled reissue.
Never copy votes or mark someone signed. An outstanding decline blocks the
review. Reconcile the original and replacement IDs in the issuer's register.
Deployment alone changes no existing envelope. The standard web form
continues to create unanimous envelopes. Do not enable the new issuer
option until all readers and writers support this policy.

Check the stored payload digest, seven reviewers, separate Legal contact,
four required votes and audit chain after issue. Verify the fourth vote closes
the review and records only the four actual reviewers. If rollback is needed,
stop new issuance and reconcile any open reviews before reverting the portal.

This feature neither signs nor releases an escrow. The escrow API must
independently verify its own Legal and Treasury requirements on each leg.
It also leaves sovereign quorum projections and amount bands unchanged.
