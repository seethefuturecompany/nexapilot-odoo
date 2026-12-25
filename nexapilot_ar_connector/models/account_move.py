# -*- coding: utf-8 -*-
import json
import logging
from urllib import error, parse, request

from odoo import _, api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

DEFAULT_API_BASE = "https://hynulduftdkfukmviljj.supabase.co/functions/v1/api"
REQUEST_TIMEOUT = 20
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
    nexapilot_synced_paid = fields.Float(
        string="NexaPilot Synced Paid Amount",
        readonly=True,
        copy=False,
        digits="Account",
        help="Cumulative payment amount already pushed to NexaPilot so partial payments never double-post.",
    )
    nexapilot_promise_date = fields.Date(
        string="Promised Payment Date",
        readonly=True,
        copy=False,
        help="Latest customer payment promise date synced back from NexaPilot.",
    )
    nexapilot_promise_amount = fields.Float(
        string="Promised Amount",
        readonly=True,
        copy=False,
        digits="Account",
    )
    nexapilot_promise_status = fields.Selection(
        selection=[
            ("pending", "Pending"),
            ("rescheduled", "Rescheduled"),
            ("kept", "Kept"),
            ("broken", "Broken"),
        ],
        string="Promise Status",
        readonly=True,
        copy=False,
    )

    @api.model
    def _nexapilot_request(self, path, method="GET", payload=None, query=None, require_auth=True):
        params = self.env["ir.config_parameter"].sudo()
        api_key = (params.get_param("nexapilot.api_key") or "").strip()
        api_base = (params.get_param("nexapilot.api_base") or DEFAULT_API_BASE).strip().rstrip("/")
        if not api_base.startswith("https://"):
            raise UserError(_("NexaPilot API Base URL must start with https://"))
        if require_auth and not api_key:
            raise UserError(
                _("Configure your NexaPilot API Key in Accounting -> Configuration -> Settings first.")
            )
        url = f"{api_base}{path}"
        if query:
            url = f"{url}?{parse.urlencode(query)}"
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if require_auth:
            headers["Authorization"] = f"Bearer {api_key}"
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = request.Request(url, data=data, headers=headers, method=method)
        try:
            with request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")[:300]
            raise UserError(_("NexaPilot API error (%(code)s): %(body)s") % {"code": exc.code, "body": body}) from exc
        except Exception as exc:
            raise UserError(_("Could not reach NexaPilot API: %s") % exc) from exc

    def _ensure_nexapilot_customer(self, partner, remote_customers=None):
        commercial = partner.commercial_partner_id or partner
        if commercial.nexapilot_customer_id:
            return commercial.nexapilot_customer_id

        email = (commercial.email or "").strip().lower()
        name = (commercial.name or "Odoo Customer").strip()[:160]

        if remote_customers is None:
            remote_customers = (self._nexapilot_request("/v1/customers", query={"limit": 1000})).get("data") or []

        cust_id = None
        for rc in remote_customers:
            rc_email = (rc.get("email") or "").strip().lower()
            rc_name = (rc.get("name") or "").strip().lower()
            if email and rc_email == email:
                cust_id = rc.get("id")
                break
            if rc_name == name.lower():
                cust_id = rc.get("id")
                break

        if not cust_id:
            phone = (getattr(commercial, "mobile", False) or commercial.phone or "").strip()[:40] or None
            payload = {
                "name": name,
                "company": (commercial.commercial_company_name or commercial.parent_id.name or "").strip()[:160] or None,
                "email": email[:255] or None,
                "phone": phone,
                "notes": f"Synced from Odoo partner #{commercial.id}",
            }
            res = self._nexapilot_request("/v1/customers", method="POST", payload=payload)
            cust_id = (res.get("data") or {}).get("id")
            if not cust_id:
                raise UserError(_("NexaPilot did not return a customer ID for %s") % commercial.name)
            remote_customers.append({"id": cust_id, "name": name, "email": email})

        commercial.sudo().write({"nexapilot_customer_id": cust_id})
        return cust_id

    def action_sync_to_nexapilot(self):
        invoices = self.filtered(lambda m: m.move_type == "out_invoice" and m.state == "posted")
        if not invoices:
            raise UserError(_("Select at least one posted customer invoice to sync to NexaPilot."))

        remote_customers = (self._nexapilot_request("/v1/customers", query={"limit": 1000})).get("data") or []
        remote_invoices = (self._nexapilot_request("/v1/invoices", query={"limit": 1000})).get("data") or []
        inv_by_number = {
            (ri.get("number") or "").strip().upper(): ri.get("id")
            for ri in remote_invoices
            if ri.get("number") and ri.get("id")
        }

        invoices_synced = 0
        payments_synced = 0
        now = fields.Datetime.now()

        for move in invoices:
            currency = (move.currency_id.name or "USD").upper()
            if currency not in SUPPORTED_CURRENCIES:
                currency = "USD"

            inv_number = (move.name or f"ODOO-{move.id}").strip()[:60]
            inv_id = move.nexapilot_invoice_id or inv_by_number.get(inv_number.upper())

            if not inv_id:
                if move.amount_residual <= 0:
                    continue
                cust_id = move._ensure_nexapilot_customer(move.partner_id, remote_customers)
                issue_date = fields.Date.to_string(move.invoice_date or fields.Date.context_today(move))
                due_date = fields.Date.to_string(
                    move.invoice_date_due or move.invoice_date or fields.Date.context_today(move)
                )
                if due_date < issue_date:
                    due_date = issue_date
                amount = round(float(move.amount_total or 0.0), 2)
                if amount <= 0:
                    continue
                payload = {
                    "customer_id": cust_id,
                    "number": inv_number,
                    "issue_date": issue_date,
                    "due_date": due_date,
                    "amount": amount,
                    "currency": currency,
                    "notes": f"Synced from Odoo invoice {inv_number}",
                }
                res = self._nexapilot_request("/v1/invoices", method="POST", payload=payload)
                inv_id = (res.get("data") or {}).get("id")
                if inv_id:
                    inv_by_number[inv_number.upper()] = inv_id
                    invoices_synced += 1

            if not inv_id:
                continue

            vals = {
                "nexapilot_invoice_id": inv_id,
                "nexapilot_synced_at": now,
            }
            paid_total = round(max(0.0, float(move.amount_total or 0.0) - float(move.amount_residual or 0.0)), 2)
            already_synced = round(float(move.nexapilot_synced_paid or 0.0), 2)
            if move.nexapilot_paid_synced and already_synced == 0.0 and paid_total > 0:
                # Backward compatibility with v1.0.0 fully reconciled records
                already_synced = paid_total
                vals["nexapilot_synced_paid"] = paid_total

            delta = round(paid_total - already_synced, 2)
            if delta > 0.009:
                is_full = move.payment_state in ("paid", "in_payment")
                self._nexapilot_request(
                    "/v1/payments",
                    method="POST",
                    payload={
                        "invoice_id": inv_id,
                        "amount": delta,
                        "paid_at": fields.Date.to_string(fields.Date.context_today(move)),
                        "method": "odoo_reconciled" if is_full else "odoo_sync",
                        "note": (
                            f"Settled in Odoo ({inv_number}) - auto-stop reminders"
                            if is_full
                            else f"Partial payment synced from Odoo ({inv_number})"
                        ),
                    },
                )
                vals["nexapilot_synced_paid"] = paid_total
                if is_full:
                    vals["nexapilot_paid_synced"] = True
                payments_synced += 1

            move.sudo().write(vals)

        promises_updated = self._nexapilot_pull_promises()
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("NexaPilot Sync Complete"),
                "message": _(
                    "Invoices synced: %(inv)s | Payments reconciled: %(pay)s | Promises updated: %(prom)s"
                )
                % {
                    "inv": invoices_synced,
                    "pay": payments_synced,
                    "prom": promises_updated,
                },
                "type": "success",
                "sticky": False,
            },
        }

    @api.model
    def _nexapilot_pull_promises(self):
        resp = self._nexapilot_request("/v1/promises", query={"limit": 1000})
        promises = resp.get("data") or []
        if not promises:
            return 0

        by_invoice = {}
        for pr in promises:
            inv_id = pr.get("invoice_id")
            if inv_id:
                by_invoice[inv_id] = pr
        if not by_invoice:
            return 0

        moves = self.search([("nexapilot_invoice_id", "in", list(by_invoice.keys()))])
        updated = 0
        valid_statuses = {"pending", "rescheduled", "kept", "broken"}
        for move in moves:
            pr = by_invoice.get(move.nexapilot_invoice_id)
            if not pr:
                continue
            p_date = pr.get("promised_date") or False
            p_amount = round(float(pr.get("amount") or 0.0), 2)
            p_status = pr.get("status") if pr.get("status") in valid_statuses else "pending"
            current_date = fields.Date.to_string(move.nexapilot_promise_date) if move.nexapilot_promise_date else False
            changed = (
                current_date != p_date
                or round(float(move.nexapilot_promise_amount or 0.0), 2) != p_amount
                or move.nexapilot_promise_status != p_status
            )
            if changed:
                move.sudo().write({
                    "nexapilot_promise_date": p_date,
                    "nexapilot_promise_amount": p_amount,
                    "nexapilot_promise_status": p_status,
                })
                move.message_post(
                    body=_(
                        "NexaPilot payment promise updated: %(amt).2f promised for %(dt)s (status: %(st)s)."
                    )
                    % {"amt": p_amount, "dt": p_date or "-", "st": p_status}
                )
                updated += 1
        return updated

    @api.model
    def _cron_sync_overdue_to_nexapilot(self):
        params = self.env["ir.config_parameter"].sudo()
        if str(params.get_param("nexapilot.auto_sync") or "").lower() not in ("true", "1", "yes"):
            return False
        today = fields.Date.context_today(self)
        open_moves = self.search([
            ("move_type", "=", "out_invoice"),
            ("state", "=", "posted"),
            ("payment_state", "in", ["not_paid", "partial"]),
            ("invoice_date_due", "<=", today),
        ], limit=150)
        settled_moves = self.search([
            ("move_type", "=", "out_invoice"),
            ("state", "=", "posted"),
            ("payment_state", "in", ["paid", "in_payment"]),
            ("nexapilot_invoice_id", "!=", False),
            ("nexapilot_paid_synced", "=", False),
        ], limit=150)
        target = open_moves | settled_moves
        try:
            if target:
                target.action_sync_to_nexapilot()
            else:
                self._nexapilot_pull_promises()
        except Exception as exc:
            _logger.warning("NexaPilot scheduled AR sync failed: %s", exc)
        return True
