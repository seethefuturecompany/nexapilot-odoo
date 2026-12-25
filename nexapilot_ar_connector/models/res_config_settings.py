# -*- coding: utf-8 -*-
from odoo import _, fields, models
from odoo.exceptions import UserError


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    nexapilot_api_key = fields.Char(
        string="NexaPilot API Key",
        config_parameter="nexapilot.api_key",
        help="Scoped Bearer API key (np_live_...) generated in NexaPilot Settings -> Developers.",
    )
    nexapilot_api_base = fields.Char(
        string="NexaPilot API Base URL",
        config_parameter="nexapilot.api_base",
        default="https://hynulduftdkfukmviljj.supabase.co/functions/v1/api",
        help="NexaPilot REST API base URL.",
    )
    nexapilot_auto_sync = fields.Boolean(
        string="Auto-sync Overdue Invoices & Promises Daily",
        config_parameter="nexapilot.auto_sync",
        default=False,
        help="Automatically push posted overdue customer invoices, reconcile payments, and pull customer payment promises.",
    )

    def action_nexapilot_test_connection(self):
        self.ensure_one()
        self.execute()
        move_model = self.env["account.move"]
        health = move_model._nexapilot_request("/health", method="GET", require_auth=False)
        if not health.get("ok"):
            raise UserError(_("NexaPilot API health check failed."))
        resp = move_model._nexapilot_request("/v1/customers", method="GET", query={"limit": 1})
        count = len(resp.get("data") or [])
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("NexaPilot Connection Verified"),
                "message": _("Successfully connected to NexaPilot API (sample customers fetched: %s).") % count,
                "type": "success",
                "sticky": False,
            },
        }

    def action_nexapilot_sync_now(self):
        self.ensure_one()
        self.execute()
        moves = self.env["account.move"].search([
            ("move_type", "=", "out_invoice"),
            ("state", "=", "posted"),
            ("payment_state", "in", ["not_paid", "partial"]),
        ], limit=150)
        if moves:
            return moves.action_sync_to_nexapilot()
        promises_updated = self.env["account.move"]._nexapilot_pull_promises()
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("NexaPilot Sync Complete"),
                "message": _("No open customer invoices to push. Payment promises updated: %s.") % promises_updated,
                "type": "success",
                "sticky": False,
            },
        }
