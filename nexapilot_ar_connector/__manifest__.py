# -*- coding: utf-8 -*-
{
    "name": "NexaPilot Automated Invoice Reminders (Email, WhatsApp & SMS)",
    "summary": "Sync overdue Odoo customer invoices, partial payments, and customer payment promises with NexaPilot for automated Email, WhatsApp & SMS collections.",
    "description": """
NexaPilot Automated Invoice Reminders & Payment Promise Sync for Odoo
=====================================================================

Automate B2B accounts receivable follow-ups without leaving Odoo Accounting.

What's New in v1.1.0
--------------------
* Two-way Payment Promise Sync: pulls promised payment dates, amounts, and statuses from NexaPilot onto Odoo invoices with chatter notes.
* Delta-only Partial & Full Payment Reconciliation: prevents double-posting when partial payments are followed by final settlement.
* Automatic Customer & Invoice Deduplication via NexaPilot REST API.
* One-click Test Connection, Sync Open Invoices Now, and list-view bulk Sync action.
    """,
    "version": "17.0.1.1.0",
    "category": "Accounting/Accounting",
    "author": "NexaPilot",
    "website": "https://nexapilot.xyz/integrations/odoo",
    "support": "omer@nexapilot.xyz",
    "live_test_url": "https://nexapilot.xyz/demo",
    "license": "LGPL-3",
    "price": 0.00,
    "currency": "EUR",
    "depends": ["account"],
    "data": [
        "data/ir_cron_data.xml",
        "views/res_config_settings_views.xml",
        "views/account_move_views.xml",
    ],
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_overview.png",
        "static/description/screenshot_analytics.png",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
