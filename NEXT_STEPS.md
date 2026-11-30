# Next steps

## Done
- Double-entry ledger, wallets, transfers, idempotency (409 on mismatch), audit log
- Pay bill, till, airtime (internal demo merchants, not real fulfilment)
- Transaction PIN with lockout, mandatory by default
- Daraja sandbox top-up with callback, status query and unique receipt
- Provider interface, Daraja adapter, mock provider, `payment_attempts`
- Pending withdrawals with once-only reversal, and a reconciliation job
- Inbox, receipts, live updates over SSE and Redis
- Fraud scoring (velocity, amount, new recipient, unusual amount, PIN lockout, new session) with an admin review API
- Session id in the access token: instant revocation of removed devices
- Session management (list, revoke one, revoke all) and a peppered PIN hash
- Concurrency tests: simultaneous deposits, withdrawals, transfers, transfer ring
- Ledger integrity in the database: direction CHECK and a deferred balance trigger
- Failure callbacks verified with the provider; placeholder JWT secrets rejected in prod
- Idempotency keys created once per payment intent in the web app
- Production compose: non-root images, migrations as a step, startup guard, pinned lock file
- Refresh tokens in an HttpOnly cookie with rotation and reuse detection; access token in memory only
- Scheduled payment reconciliation with a Redis lock; crash-gap retry for unsent withdrawals
- Tests isolated on `felpesa_test` and Redis DB 15
- Auto-logout on 401, Nairobi time in messages
- Redesign: sidebar, bottom bar, balance card, local icons

## Open, in order
1. **Real payout adapter.** Daraja has no payout lookup here, so real payouts stay in manual review.
4. **Cleanup.** Purge expired and revoked `refresh_tokens` rows; set a retention policy for audit rows.
6. **Push notifications** for closed apps (device tokens, Web Push or FCM).
7. **Fraud engine.** Risk scoring beyond the two current rules.
8. **Production hardening.** TLS in front of nginx (the refresh cookie is Secure), backups, monitoring, resource limits.
9. **Settlement reconciliation** against real provider records, once a provider exists.

14. **Fraud follow-ups:** an admin UI for the flagged list, and a real device fingerprint (the current signal is session age only).

## Before any real money
- Find a licensed payment partner and get written terms (safeguarding, settlement, fees).
- Get advice from a Kenyan payments lawyer on CBK authorisation, AML/KYC and data protection.
- Real airtime, bill and withdrawal fulfilment through provider APIs.
- Until then, Felpesa is a portfolio project.
