import frappe
from frappe.utils import flt

def execute(filters=None):
    columns = [
        {"label": "Warehouse", "fieldname": "warehouse", "fieldtype": "Link", "options": "Warehouse", "width": 200},
        {"label": "Current Count Date", "fieldname": "current_date", "fieldtype": "Date", "width": 120},
        {"label": "Previous Count Date", "fieldname": "previous_date", "fieldtype": "Date", "width": 120},
        {"label": "Sales Qty", "fieldname": "sales_qty", "fieldtype": "Float", "width": 100},
        {"label": "Sales Value", "fieldname": "sales_value", "fieldtype": "Currency", "width": 120},
        {"label": "Qty Difference", "fieldname": "qty_diff", "fieldtype": "Float", "width": 120},
        {"label": "Stock Loss %% (Qty)", "fieldname": "loss_qty_pct", "fieldtype": "Percent", "width": 100},
        {"label": "Sales Value of Qty Diff", "fieldname": "qty_diff_val", "fieldtype": "Currency", "width": 140},
        {"label": "Stock Loss %% (Value)", "fieldname": "loss_val_pct", "fieldtype": "Percent", "width": 100},
    ]

    data = []

    # Step 1: Get 2 most recent stock counts per warehouse
    stock_counts = frappe.db.sql("""
        SELECT sri.warehouse, sr.name, sr.posting_date
        FROM `tabStock Reconciliation` sr
        JOIN `tabStock Reconciliation Item` sri ON sri.parent = sr.name
        WHERE sri.warehouse IS NOT NULL
        ORDER BY sri.warehouse, sr.posting_date DESC
    """, as_dict=True)

    warehouse_dates = {}
    for row in stock_counts:
        wh = row.warehouse
        if wh not in warehouse_dates:
            warehouse_dates[wh] = [row]
        elif len(warehouse_dates[wh]) < 2:
            warehouse_dates[wh].append(row)

    for wh, dates in warehouse_dates.items():
        if len(dates) < 2:
            frappe.msgprint(f"Not enough stock counts for {wh}")
            continue

        current = dates[0]
        previous = dates[1]

        # Sales
        sales = frappe.db.sql("""
            SELECT SUM(sii.qty), SUM(sii.amount)
            FROM `tabSales Invoice` si
            JOIN `tabSales Invoice Item` sii ON sii.parent = si.name
            WHERE si.docstatus = 1
              AND sii.warehouse = %s
              AND si.posting_date BETWEEN %s AND %s
        """, (wh, previous.posting_date, current.posting_date), as_list=True)

        sales_qty = flt(sales[0][0]) if sales[0][0] else 0
        sales_val = flt(sales[0][1]) if sales[0][1] else 0

        # Qty diff and value loss
        qty_diff_data = frappe.db.sql("""
            SELECT sri.item_code, sri.quantity_difference,
                   COALESCE(ip.price_list_rate, 0)
            FROM `tabStock Reconciliation Item` sri
            LEFT JOIN `tabItem Price` ip
              ON ip.item_code = sri.item_code AND ip.price_list = 'Standard Selling'
            WHERE sri.parent = %s AND sri.warehouse = %s
        """, (current.name, wh), as_dict=True)

        total_qty_diff = 0
        total_value_loss = 0
        for row in qty_diff_data:
            total_qty_diff += flt(row.quantity_difference)
            total_value_loss += flt(row.quantity_difference) * flt(row.price_list_rate)

        row = {
            "warehouse": wh,
            "current_date": current.posting_date,
            "previous_date": previous.posting_date,
            "sales_qty": sales_qty,
            "sales_value": sales_val,
            "qty_diff": total_qty_diff,
            "loss_qty_pct": round((total_qty_diff / sales_qty * 100), 2) if sales_qty else 0,
            "qty_diff_val": total_value_loss,
            "loss_val_pct": round((total_value_loss / sales_val * 100), 2) if sales_val else 0
        }

        data.append(row)

    return columns, data
