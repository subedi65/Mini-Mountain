"""Stable opening mappings also used by the data migration."""

BASE = {
    "100": ("Cash", "Asset"),
    "110": ("Pupil accounts", "Asset"),
    "200": ("Deposits held", "Liability"),
    "400": ("Fees", "Income"),
    "500": ("General expenses", "Expense"),
    "510": ("Salary", "Expense"),
    "520": ("Aid and credits", "Expense"),
}
PAIRS = {
    "Invoice": ("110", "400"),
    "Debit": ("110", "400"),
    "Deposit": ("110", "400"),
    "Payment": ("100", "110"),
    "Refund": ("110", "100"),
    "Expense": ("500", "100"),
    "Salary": ("510", "100"),
    "Deposit received": ("100", "200"),
    "Deposit return": ("200", "100"),
    "Discount": ("520", "110"),
    "Scholarship": ("520", "110"),
    "Credit": ("520", "110"),
}


def pair(row):
    from .models import Account, Voucher

    if row.kind == "Reversal":
        original = row.source.voucher
        return Voucher.objects.create(
            entry=row, debit=original.credit, credit=original.debit
        )
    debit, credit = PAIRS[row.kind]
    codes = dict(
        Account.objects.filter(code__in=[debit, credit]).values_list("code", "id")
    )
    return Voucher.objects.create(
        entry=row,
        debit_id=getattr(row, "expense_id", None) or codes[debit],
        credit_id=codes[credit],
    )


def opening(apps, editor=None):
    Account, Entry, Voucher = [
        apps.get_model("school", name) for name in ("Account", "Entry", "Voucher")
    ]
    codes = {
        code: Account.objects.get_or_create(
            code=code, defaults=dict(name=name, category=category)
        )[0].pk
        for code, (name, category) in BASE.items()
    }
    rows = []
    for row in Entry.objects.filter(voucher=None).select_related("source"):
        debit, credit = PAIRS[row.source.kind if row.kind == "Reversal" else row.kind]
        if row.kind == "Reversal":
            debit, credit = credit, debit
        rows.append(
            Voucher(entry_id=row.pk, debit_id=codes[debit], credit_id=codes[credit])
        )
    Voucher.objects.bulk_create(rows)
