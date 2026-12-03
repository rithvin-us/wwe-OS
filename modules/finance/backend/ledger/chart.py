"""The default chart of accounts for an Indian works contractor.

Plain data, no models: migrations and the seeding service both read it.
Codes are grouped by type (1xxx assets, 2xxx liabilities, 3xxx equity, 4xxx
income, 5xxx expenses). Automatic postings find accounts by these codes, so
every account here is a system account: it can be renamed, never removed.

Customers deduct GST TDS (CGST Act section 51) from some payments; the
deducted tax is a claim on the government until it reaches the electronic
cash ledger, so it is an asset (1310).
"""

from __future__ import annotations

from typing import NamedTuple


class ChartAccount(NamedTuple):
    code: str
    name: str
    account_type: str  # an AccountType value


# Codes automatic postings rely on. Kept as constants so a typo is an
# AttributeError, not a silent wrong account.
CASH = "1100"
BANK = "1200"
TRADE_RECEIVABLES = "1300"
GST_TDS_RECEIVABLE = "1310"
INPUT_CGST = "1400"
INPUT_SGST = "1410"
INPUT_IGST = "1420"
TRADE_PAYABLES = "2100"
OUTPUT_CGST = "2200"
OUTPUT_SGST = "2210"
OUTPUT_IGST = "2220"
AMC_INCOME = "4100"
SALES_INCOME = "4200"
PURCHASES = "5100"
ROUND_OFF = "5990"

DEFAULT_CHART: tuple[ChartAccount, ...] = (
    # Assets
    ChartAccount(CASH, "Cash in hand", "asset"),
    ChartAccount(BANK, "Bank account", "asset"),
    ChartAccount(TRADE_RECEIVABLES, "Trade receivables", "asset"),
    ChartAccount(GST_TDS_RECEIVABLE, "GST TDS receivable (section 51)", "asset"),
    ChartAccount(INPUT_CGST, "Input CGST", "asset"),
    ChartAccount(INPUT_SGST, "Input SGST", "asset"),
    ChartAccount(INPUT_IGST, "Input IGST", "asset"),
    ChartAccount("1500", "Advances to suppliers", "asset"),
    ChartAccount("1600", "Security deposits", "asset"),
    ChartAccount("1700", "Plant and equipment", "asset"),
    ChartAccount("1710", "Accumulated depreciation", "asset"),
    # Liabilities
    ChartAccount(TRADE_PAYABLES, "Trade payables", "liability"),
    ChartAccount(OUTPUT_CGST, "Output CGST", "liability"),
    ChartAccount(OUTPUT_SGST, "Output SGST", "liability"),
    ChartAccount(OUTPUT_IGST, "Output IGST", "liability"),
    ChartAccount("2300", "TDS payable", "liability"),
    ChartAccount("2400", "Salaries payable", "liability"),
    ChartAccount("2410", "PF payable", "liability"),
    ChartAccount("2420", "ESI payable", "liability"),
    ChartAccount("2430", "Professional tax payable", "liability"),
    ChartAccount("2500", "Advances from customers", "liability"),
    ChartAccount("2600", "Loans", "liability"),
    # Equity
    ChartAccount("3100", "Capital", "equity"),
    ChartAccount("3200", "Retained earnings", "equity"),
    ChartAccount("3300", "Drawings", "equity"),
    # Income
    ChartAccount(AMC_INCOME, "AMC service income", "income"),
    ChartAccount(SALES_INCOME, "Sales", "income"),
    ChartAccount("4900", "Other income", "income"),
    # Expenses
    ChartAccount(PURCHASES, "Purchases and materials", "expense"),
    ChartAccount("5200", "Subcontract charges", "expense"),
    ChartAccount("5300", "Salaries and wages", "expense"),
    ChartAccount("5310", "Employer PF contribution", "expense"),
    ChartAccount("5320", "Employer ESI contribution", "expense"),
    ChartAccount("5400", "Rent", "expense"),
    ChartAccount("5500", "Transport and freight", "expense"),
    ChartAccount("5600", "Repairs and maintenance", "expense"),
    ChartAccount("5700", "Office expenses", "expense"),
    ChartAccount("5800", "Bank charges", "expense"),
    ChartAccount("5900", "Depreciation", "expense"),
    ChartAccount(ROUND_OFF, "Round off", "expense"),
)
