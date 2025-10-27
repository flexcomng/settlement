import frappe
from urllib.parse import quote  # if needed

def get_barcode_html(code, height=50, bar_width=2):
    """
    Generate an <img> tag for a Code128 barcode using an external service.
    """
    quoted_code = quote(code)
    url = f"https://barcode.tec-it.com/barcode.ashx?data={quoted_code}&code=Code128"
    return f'<img src="{url}" style="height:{height}px; width:auto;" />'

@frappe.whitelist()
def generate_and_print_labels(docname):
    label_doc = frappe.get_doc("Label Print Job", docname)

    # Determine label type, prefix and settings based on user selection
    sel = (label_doc.label_type or "").strip().lower()
    if sel in ("pallet id", "pallet"):
        prefix = "PLD"
        settings_field = "last_pld_number"
        printable_type = "Pallet ID"
    elif sel in ("number plate", "number id", "number"):
        prefix = "NP"
        settings_field = "last_np_number"
        printable_type = "Number Plate"
    else:
        frappe.throw("Unsupported label type: {0}".format(label_doc.label_type))

    # Retrieve and update the sequence
    settings = frappe.get_doc("Label Settings", "Label Settings")
    last_num = settings.get(settings_field) or 0

    generated = []
    for _ in range(int(label_doc.quantity or 0)):
        last_num += 1
        code = f"{prefix}{str(last_num).zfill(6)}"
        # Use our helper to generate the barcode HTML
        barcode_html = get_barcode_html(code, height=50, bar_width=2)
        generated.append({
            "label_number": code,
            "label_type": printable_type,
            "barcode_html": barcode_html
        })

    settings.set(settings_field, last_num)
    settings.save()

    # Populate the child table "labels" in Label Print Job doc
    if label_doc.meta.has_field("labels"):
        label_doc.set("labels", [])
        for row in generated:
            label_doc.append("labels", row)
        label_doc.save(ignore_permissions=True)

    # Build the print view URL (ensure that the Print Format name matches exactly)
    print_url = (
        f"/printview?doctype=Label Print Job"
        f"&name={label_doc.name}"
        f"&format=Label Sheet"
        f"&no_letterhead=1"
    )
    return {"print_url": frappe.utils.get_url(print_url)}



def get_barcode_html(code, height=50, bar_width=2):
    """
    Generate an <img> tag for a Code128 barcode using an external service.
    Note: This depends on the external URL. For offline usage,
    consider using a library like python-barcode.
    """
    # Encode the code in case it has any special characters
    from urllib.parse import quote
    quoted_code = quote(code)
    # Build the image URL
    url = f"https://barcode.tec-it.com/barcode.ashx?data={quoted_code}&code=Code128"
    # Return an HTML <img> tag with the URL and inline styling
    return f'<img src="{url}" style="height:{height}px; width:auto;" />'
