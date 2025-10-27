import frappe
from frappe.utils import flt
from frappe import _

@frappe.whitelist()
def create_refund_journal_entry(branch_expense_name, refund_date, refund_amount):
    # Fetch the Branch Expenses document
    branch_expense = frappe.get_doc('Branch Expenses', branch_expense_name)
    refund_amount = flt(refund_amount)

    # Calculate the new total refunded amount
    total_refunded = flt(branch_expense.refunded_amount) + refund_amount

    # Server-side validations
    if refund_date < str(branch_expense.date):
        frappe.throw(_("Date cannot be before the original expense date."))

    if total_refunded > branch_expense.amount:
        frappe.throw(_("Total refunds cannot exceed the original expense amount."))

    if refund_amount <= 0:
        frappe.throw(_("Amount must be greater than zero."))

    # Create the Journal Entry
    je = frappe.new_doc('Journal Entry')
    je.voucher_type = 'Journal Entry'
    je.posting_date = refund_date
    je.company = branch_expense.company
    je.user_remark = 'Refund for Branch Expenses ' + branch_expense.name
    je.remark = 'Refund for Branch Expenses ' + branch_expense.name

    # Credit Entry - Expense Account
    je.append('accounts', {
        'account': branch_expense.expense_gl,
        'credit_in_account_currency': refund_amount,
        'cost_center': branch_expense.cost_center
    })

    # Debit Entry - Cash Account
    je.append('accounts', {
        'account': 'Cash - PW',  # Ensure this account exists
        'debit_in_account_currency': refund_amount,
        'cost_center': branch_expense.cost_center
    })

    # Save and submit the Journal Entry
    je.insert(ignore_permissions=True)
    je.submit()

    # Update the refunded amount in the Branch Expenses document
    branch_expense.db_set('refunded_amount', total_refunded)

    # Return the Journal Entry name
    return je.name
