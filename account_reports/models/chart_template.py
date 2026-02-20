# coding: utf-8
import logging
from odoo import fields, models, _
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class AccountChartTemplate(models.AbstractModel):
    _inherit = 'account.chart.template'

    def ref(self, xmlid, raise_if_not_found=True):
        """
        Override ref method to handle missing external IDs gracefully.
        This prevents errors when stock_account tries to set default properties
        for accounts that don't exist (e.g., cost_of_production).
        """
        try:
            return super().ref(xmlid, raise_if_not_found=raise_if_not_found)
        except ValueError as e:
            if 'External ID not found' in str(e) and not raise_if_not_found:
                # Return None if raise_if_not_found is False
                return None
            # If raise_if_not_found is True, re-raise the exception
            raise

    def _post_load_data(self, template_code, company, template_data):
        """
        Override _post_load_data to handle missing account external IDs gracefully.
        The stock_account module tries to set default properties for accounts that may not exist.
        """
        try:
            super()._post_load_data(template_code, company, template_data)
        except ValueError as e:
            # Handle missing external ID errors (e.g., account.1_cost_of_production)
            if 'External ID not found' in str(e) and 'cost_of_production' in str(e):
                # Log the warning but continue - the account doesn't exist, so we skip setting the property
                _logger.warning(
                    'Skipping default property setting for cost_of_production account as it does not exist: %s',
                    str(e)
                )
            else:
                # Re-raise other ValueError exceptions
                raise

        company = company or self.env.company
        default_misc_journal = self.env['account.journal'].search([
            *self.env['account.journal']._check_company_domain(company),
            ('type', '=', 'general'),
            ('show_on_dashboard', '=', True)
        ], limit=1)
        if not default_misc_journal:
            default_misc_journal = self.env['account.journal'].search([
                *self.env['account.journal']._check_company_domain(company),
                ('type', '=', 'general')
            ], limit=1)
        if not default_misc_journal:
            raise ValidationError(_("No default miscellaneous journal could be found for the active company"))

        company.update({
            'totals_below_sections': company.anglo_saxon_accounting,
            'account_tax_periodicity_journal_id': default_misc_journal,
            'account_tax_periodicity_reminder_day': 7,
        })
        company._get_and_update_tax_closing_moves(fields.Date.today(), include_domestic=True)
