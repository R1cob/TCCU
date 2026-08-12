"""
Product/Issue -> Department routing.

Department assignment is deterministic, derived from the CFPB pipeline's predicted 
product_group and issue_group labels via lookup tables below.

Routing order (see get_department()):
  1. If the predicted issue_group is in ISSUE_DEPARTMENT_OVERRIDES, that wins
     regardless of product (e.g. any fraud issue always routes to Fraud
     Prevention, even on a Mortgage account).
  2. Otherwise, PRODUCT_DEPARTMENT_MAP[product_group] decides.
  3. If the product isn't found in the map at all, falls back to
     FALLBACK_DEPARTMENT ("Member Services Tier 1"). """


# 9 consolidated CFPB product categories -> department. 

PRODUCT_DEPARTMENT_MAP = {
    "Credit Reporting": "Member Services Tier 2",
    "Debt Collection": "Collections",
    "Checking or Savings Account": "Deposit Accounts",
    "Credit/Prepaid Card": "Member Services Tier 1",
    "Mortgage": "Mortgage Services",
    "Money Transfer & Online Payments": "Digital Banking",
    "Student Loan": "Consumer Loan Services",
    "Personal/Payday Loan": "Consumer Loan Services",
    "Vehicle Loan": "Auto Loans",
}

FALLBACK_DEPARTMENT = "Member Services Tier 1"

ISSUE_DEPARTMENT_OVERRIDES = {
    "Fraud, Scam or Identity Theft": "Fraud Prevention",
    "Unauthorized Transactions": "Fraud Prevention",
    "Debt Communication & Harassment": "Collections",
    "Threats or Legal Action": "Legal & Regulatory Compliance",
    "Debt Not Owed & Validation": "Collections",
    "Account Management": "Member Services Tier 1",
    "Low Balance": "Member Services Tier 1",
    "Fees & Interest": "Member Services Tier 1",
    "Advertisement and Disclosures": "Marketing",
}

ALL_ISSUE_LABELS = [
    "Account Management",
    "Advertisement and Disclosures",
    "Billing or Transaction Dispute",
    "Credit Monitoring & Report Access",
    "Debt Communication & Harassment",
    "Debt Not Owed & Validation",
    "Fees & Interest",
    "Fraud, Scam or Identity Theft",
    "Hardship",
    "Inaccurate or Improper Reporting",
    "Investigation",
    "Lender Contact",
    "Loan Origination",
    "Loan Servicing",
    "Low Balance",
    "Threats or Legal Action",
    "Unauthorized Transactions",
]

ALL_PRODUCT_LABELS = list(PRODUCT_DEPARTMENT_MAP.keys())

ALL_DEPARTMENTS = sorted(
    set(PRODUCT_DEPARTMENT_MAP.values()) | set(ISSUE_DEPARTMENT_OVERRIDES.values()) | {FALLBACK_DEPARTMENT}
)


def get_department(product_label, issue_label):
    """
    Deterministic department lookup.
    """
    if issue_label in ISSUE_DEPARTMENT_OVERRIDES:
        return ISSUE_DEPARTMENT_OVERRIDES[issue_label]
    return PRODUCT_DEPARTMENT_MAP.get(product_label, FALLBACK_DEPARTMENT)
