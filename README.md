# NexaPilot Odoo Connector (`nexapilot_ar_connector`)

Official free, LGPL-3 Odoo connector for **[NexaPilot](https://nexapilot.xyz)** — automated B2B overdue invoice follow-ups over **Email, WhatsApp Business Cloud API, and SMS**, with human-approved drafts, payment-promise tracking, partial payment tracking, and branded customer portals.

## Features

- Syncs posted open/overdue Odoo customer invoices (`out_invoice`) and customer contact records to NexaPilot via the REST API.
- Reconciles partial and full payments automatically so active follow-up reminders stop the moment an invoice is settled in Odoo.
- Includes both an on-demand **Sync to NexaPilot** button on posted customer invoices and an optional daily scheduled action (`ir.cron`).
- Supports 17 ISO currencies (`USD`, `EUR`, `GBP`, `TRY`, `INR`, `AUD`, `CAD`, `CHF`, `AED`, `SGD`, `JPY`, `SEK`, `NOK`, `DKK`, `PLN`, `BRL`, `MXN`).
- Built for both individual businesses and **Odoo implementation partners / accounting firms** reselling automated AR recovery ([White-Label & Agency Licenses](https://nexapilot.xyz/white-label)).

## Installation (Odoo 17 / 18)

1. Copy `nexapilot_ar_connector/` into your Odoo `addons` path (or link this repository directly in Odoo Apps Store / Odoo.sh).
2. Update the Apps list and install **NexaPilot Automated Invoice Reminders**.
3. Go to **Accounting → Configuration → Settings → NexaPilot** and enter your Bearer API key (`np_live_...`) from **NexaPilot Settings → Developers** (`https://nexapilot.xyz/developers`).
4. Click **Sync to NexaPilot** on any posted invoice or enable **Auto-sync Overdue Invoices Daily**.

## Links

- Interactive Demo (No Signup): https://nexapilot.xyz/demo
- API & Developer Docs: https://nexapilot.xyz/developers
- White-Label & Partner Program (40% recurring / Agency setups): https://nexapilot.xyz/partners · https://nexapilot.xyz/white-label
- MCP Server for AI Agents: https://github.com/seethefuturecompany/nexapilot-mcp

## License

LGPL-3.0
