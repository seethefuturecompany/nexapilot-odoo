import json
import logging
from urllib import error, request

from odoo import _, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

DEFAULT_API_BASE = "https://hynulduftdkfukmviljj.supabase.co/functions/v1/api"
SUPPORTED_CURRENCIES = {
    "USD", "EUR", "GBP", "TRY", "INR", "AUD", "CAD", "CHF", "AED",
    "SGD", "JPY", "SEK", "NOK", "DKK", "PLN", "BRL", "MXN",
}


class ResPartner(models.Model):
    _inherit = "res.partner"

    nexapilot_customer_id = fields.Char(
        string="NexaPilot Customer ID",
        readonly=True,
        copy=False,
        index=True,
    )


class AccountMove(models.Model):
    _inherit = "account.move"

    nexapilot_invoice_id = fields.Char(
        string="NexaPilot Invoice ID",
        readonly=True,
        copy=False,
        index=True,
    )
    nexapilot_synced_at = fields.Datetime(
        string="NexaPilot Last Synced",
        readonly=True,
        copy=False,
    )
    nexapilot_paid_synced = fields.Boolean(
        string="NexaPilot Payment Reconciled",
        readonly=True,
        copy=False,
        default=False,
    )

    def _nexapilot_request(self, path, method="GET", payload=None):
        params = self.env["ir.config_parameter"].sudo()
        api_key = (params.get_param("nexapilot.api_key") or "").strip()
        api_base = (params.get_param("nexapilot.api_base") or DEFAULT_API_BASE).rstrip("/")
        if not api_key:
            raise UserError(
                _("Configure your NexaPilot API Key in Accounting -> Configuration -> Settings first.")
            )
        url = f"{api_base}{path}"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = request.Request(url, data=data, headers=headers, method=method)
        try:
            with request.urlopen(req, timeout=20) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")[:300]
            raise UserError(_("NexaPilot API error (%s): %s", exc.code, body)) from exc
        except Exception as exc:
            raise UserError(_("Could not reach NexaPilot API: %s", exc)) from exc

    def _ensure_nexapilot_customer(self, partner):
        if partner.nexapilot_customer_id:
            return partner.nexapilot_customer_id
        payload = {
            "name": (partner.name or "Odoo Customer")[:160],
            "company": (partner.commercial_company_name or partner.parent_id.name or "")[:160] or None,
            "email": (partner.email or "").strip()[:255] or None,
            "phone": (partner.mobile or partner.phone or "").strip()[:40] or None,
            "notes": f"Synced from Odoo partner #{partner.id}",
        }
        res = self._nexapilot_request("/v1/customers", method="POST", payload=payload)
        cust_id = (res.get("data") or {}).get("id")
        if not cust_id:
            raise UserError(_("NexaPilot did not return a customer ID for %s", partner.name))
        partner.sudo().write({"nexapilot_customer_id": cust_id})
        return cust_id

    def action_sync_to_nexapilot(self):
        for move in self:
            if move.move_type != "out_invoice" or move.state != "posted":
                continue
            currency = (move.currency_id.name or "USD").upper()
            if currency not in SUPPORTED_CURRENCIES:
                currency = "USD"

            if not move.nexapilot_invoice_id:
                if move.amount_residual <= 0:
                    continue
                cust_id = self._ensure_nexapilot_customer(move.partner_id)
                issue_date = fields.Date.to_string(move.invoice_date or fields.Date.context_today(move))
                due_date = fields.Date.to_string(move.invoice_date_due or move.invoice_date or fields.Date.context_today(move))
                if due_date < issue_date:
                    due_date = issue_date
                payload = {
                    "customer_id": cust_id,
                    "number": (move.name or f"ODOO-{move.id}")[:60],
                    "issue_date": issue_date,
                    "due_date": due_date,
                    "amount": round(float(move.amount_total), 2),
                    "currency": currency,
                    "notes": f"Synced from Odoo invoice {move.name}",
                }
                res = self._nexapilot_request("/v1/invoices", method="POST", payload=payload)
                inv_id = (res.get("data") or {}).get("id")
                if inv_id:
                    move.sudo().write({
                        "nexapilot_invoice_id": inv_id,
                        "nexapilot_synced_at": fields.Datetime.now(),
                    })
                    paid_so_far = round(float(move.amount_total - move.amount_residual), 2)
                    if paid_so_far > 0:
                        self._nexapilot_request(
                            "/v1/payments",
                            method="POST",
                            payload={
                                "invoice_id": inv_id,
                                "amount": paid_so_far,
                                "method": "odoo_sync",
                                "note": f"Initial partial payment synced from Odoo ({move.name})",
                            },
                        )
            elif move.payment_state in ("paid", "in_payment") and not move.nexapilot_paid_synced:
                self._nexapilot_request(
                    "/v1/payments",
                    method="POST",
                    payload={
                        "invoice_id": move.nexapilot_invoice_id,
                        "amount": round(float(move.amount_total), 2),
                        "method": "odoo_reconciled",
                        "note": f"Settled in Odoo ({move.name}) — auto-stop reminders",
                    },
                )
                move.sudo().write({
                    "nexapilot_paid_synced": True,
                    "nexapilot_synced_at": fields.Datetime.now(),
                })
        return True

    def _cron_sync_overdue_to_nexapilot(self):
        params = self.env["ir.config_parameter"].sudo()
        if params.get_param("nexapilot.auto_sync") != "True":
            return
        today = fields.Date.context_today(self)
        open_moves = self.search([
            ("move_type", "=", "out_invoice"),
            ("state", "=", "posted"),
            ("payment_state", "in", ["not_paid", "partial"]),
            ("invoice_date_due", "<=", today),
            ("nexapilot_invoice_id", "=", False),
        ], limit=100)
        settled_moves = self.search([
            ("move_type", "=", "out_invoice"),
            ("state", "=", "posted"),
            ("payment_state", "in", ["paid", "in_payment"]),
            ("nexapilot_invoice_id", "!=", False),
            ("nexapilot_paid_synced", "=", False),
        ], limit=100)
        for move in (open_moves | settled_moves):
            try:
                move.action_sync_to_nexapilot()
            except Exception as exc:
                _logger.warning("NexaPilot sync failed for invoice %s: %s", move.name, exc)
