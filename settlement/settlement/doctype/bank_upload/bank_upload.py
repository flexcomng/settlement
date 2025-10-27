# Copyright (c) 2025, Olamide and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document

class BankUpload(Document):
	pass

import frappe
from frappe.model.document import Document
from frappe import _

class BankUpload(Document):
    def validate(self):
        """
        Validate each row in the transactions child table.
        1. Ensure the GL account exists.
        2. (Optionally) Ensure the cost center exists, if provided.
        """
        invalid_gls = []
        invalid_cost_centers = []

        for idx, row in enumerate(self.get("transactions") or [], start=1):
            # Check if GL exists
            if row.gl and not frappe.db.exists("Account", row.gl):
                invalid_gls.append(str(idx))

            # Check if cost center exists (if the field is filled)
            if row.cost_center and not frappe.db.exists("Cost Center", row.cost_center):
                invalid_cost_centers.append(str(idx))

        # Build an error message if any invalid fields are found
        messages = []
        if invalid_gls:
            messages.append(_("Invalid GL account on lines: {0}")
                            .format(", ".join(invalid_gls)))
        if invalid_cost_centers:
            messages.append(_("Invalid Cost Center on lines: {0}")
                            .format(", ".join(invalid_cost_centers)))

        if messages:
            frappe.throw("\n".join(messages))

    def on_submit(self):
        """
        On submit, for each row in the transactions child table:
          - Create a Journal Entry.
          - For negative amounts: Debit child's GL, Credit bank_gl.
          - For positive amounts: Debit bank_gl, Credit child's GL.
          - Submit the Journal Entry.
          - Store the Journal Entry name back into the child row's 'journal_entry' field.
        """
        for row in self.get("transactions") or []:
            # Skip if there's no amount
            if not row.amount:
                continue

            # Create a new Journal Entry
            je = frappe.new_doc("Journal Entry")
            je.journal_entry_type = "Bank Entry"
            je.posting_date = row.date
            je.company = self.company  # You can parameterize this if needed

            if row.amount < 0:
                # Negative amount => Debit child's GL, Credit bank_gl
                amount_abs = abs(row.amount)

                # Debit line
                je.append("accounts", {
                    "account": row.gl,
                    "debit_in_account_currency": amount_abs,
                    "credit_in_account_currency": 0.0,
                    "cost_center": row.cost_center,
                    "user_remark": row.narration
                })

                # Credit line
                je.append("accounts", {
                    "account": self.bank_gl,
                    "debit_in_account_currency": 0.0,
                    "credit_in_account_currency": amount_abs,
                    "cost_center": row.cost_center,
                    "user_remark": row.narration
                })
            else:
                # Positive or zero amount => Debit bank_gl, Credit child's GL
                # (If row.amount == 0, it will just create a 0-value entry; you might choose to skip.)
                je.append("accounts", {
                    "account": self.bank_gl,
                    "debit_in_account_currency": row.amount,
                    "credit_in_account_currency": 0.0,
                    "cost_center": row.cost_center,
                    "user_remark": row.narration
                })

                je.append("accounts", {
                    "account": row.gl,
                    "debit_in_account_currency": 0.0,
                    "credit_in_account_currency": row.amount,
                    "cost_center": row.cost_center,
                    "user_remark": row.narration
                })

            # Insert and submit the new Journal Entry
            je.insert(ignore_permissions=True)
            je.submit()

            # Link this JE back to the child row, so we can track it
            # update_modified=False prevents the main doc from re-saving again
            row.db_set("journal_entry", je.name, update_modified=False)

    def on_cancel(self):
        """
        When Bank Upload is canceled, cancel all linked Journal Entries.
        """
        for row in self.get("transactions") or []:
            if row.journal_entry:
                je_doc = frappe.get_doc("Journal Entry", row.journal_entry)
                if je_doc.docstatus == 1:  # Submitted
                    je_doc.cancel()

    def on_trash(self):
        """
        When Bank Upload is deleted (after it is canceled), delete all linked Journal Entries.
        """
        for row in self.get("transactions") or []:
            if row.journal_entry:
                # Delete the JE from the database
                # This requires that the JE is already canceled (docstatus=2).
                frappe.delete_doc("Journal Entry", row.journal_entry, ignore_permissions=True)

