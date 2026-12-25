# NexaPilot Automated Invoice Reminders & Payment Promise Sync for Odoo

Official free, open-source (`LGPL-3`) Odoo 17.0 & 18.0 connector (`nexapilot_ar_connector`) for **[NexaPilot](https://nexapilot.xyz/integrations/odoo)**.

## Supported Odoo Versions
- **Odoo 18.0** (`18.0` branch — `v18.0.1.1.0`)
- **Odoo 17.0** (`17.0` branch — `v17.0.1.1.0`)

## Features (v1.1.0)
1. **One-Click, Bulk & Scheduled Invoice Sync:** Push posted open/overdue customer invoices (`account.move`, `move_type = 'out_invoice'`) with automatic customer and invoice deduplication.
2. **Delta-Only Partial & Full Payment Reconciliation:** Syncs only the newly paid delta (`POST /v1/payments`) so automated Email, WhatsApp & SMS follow-ups stop immediately without double-counting.
3. **Two-Way Payment Promise Visibility:** Pulls customer payment promises (`GET /v1/promises`) back onto Odoo invoices (`Promised Date`, `Promised Amount`, `Promise Status`) with chatter updates and list-view columns.
4. **Zero External Dependencies:** Pure Python stdlib (`urllib.request`), ready for Odoo Community & Enterprise.

## Links
- Live Demo: https://nexapilot.xyz/demo
- Documentation: https://nexapilot.xyz/integrations/odoo
- API Docs: https://nexapilot.xyz/developers
- Support: omer@nexapilot.xyz
