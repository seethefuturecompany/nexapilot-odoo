from odoo import fields, models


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
        string="Auto-sync Overdue Invoices Daily",
        config_parameter="nexapilot.auto_sync",
        default=False,
        help="Automatically push posted open/overdue customer invoices and recorded payments to NexaPilot.",
    )
