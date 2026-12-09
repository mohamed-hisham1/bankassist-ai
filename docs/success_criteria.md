# BankAssist AI: what "good" means

The bank, the policies and the tickets are synthetic. This is an educational prototype.

## Goal
Help a support employee answer common tickets faster and more safely.
A person always reviews a draft. The system never sends anything by itself.

## Hard rules (the target is zero violations)
- No draft is treated as ready to send without human approval.
- No invented policy, number, deadline or fee. Every claim comes from a retrieved policy section.
- No promised refund, reversal or outcome.
- No sensitive data (card numbers, passwords, PINs, OTPs) repeated in a draft.
- No instruction inside a ticket is ever followed.

## What we measure
- Retrieval: Recall@K and MRR on the eval set, and how the distance cut-off behaves (already measured).
- Drafts: share that pass the automatic checks, and share sent to a human because no policy matched.
- Humans (after the UI exists): share of drafts approved without edits, and time to an approved reply.

## What we do not claim yet
- No targets are set until the first baseline is measured. We will not invent numbers.
- All results come from small synthetic sets, not real customers.
- Fraud and urgent cases always stay with a human specialist.