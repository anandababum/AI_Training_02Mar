#!/usr/bin/env python3
"""
Modular Banking Demo Flow - Complete API Coverage
===================================================

This script demonstrates ALL working APIs across all Temenos Modular Banking services:
- Party Service: Create and query parties/customers
- Deposits Service: Current accounts, savings accounts, payments, fund blocks, overdrafts, term deposits
- Holdings Service: Account details, transactions, party arrangements
- Transact/Lending Service: Consumer loans, personal loans, loan details, schedules, customer arrangements
- Product Designer (EPD): List products, list product types, get product by ID

Environment: modivju (northeurope Azure) - 202601-release

IMPORTANT DATE HANDLING:
  - SYSTEM_DATE (2025-03-14) = T24 business date. Use for ALL APIs.
  - Payments will not be executed by the system if a different date is used.
"""

import requests
import json
import random
from datetime import datetime, timedelta
import time
import uuid

# =============================================================================
# DEMO CONFIGURATION - ALL WORKING APIs
# =============================================================================
# Toggle each API on/off. All enabled APIs are VERIFIED WORKING.

USE_EXISTING_ACCOUNTS = False      # Set to False for fresh data (recommended)

# --- Party Service (3 APIs) ---
CREATE_PARTY = True                # 1. POST /party/parties
GET_PARTY = True                   # 2. GET  /party/parties/{partyId}
GET_PARTY_ARRANGEMENTS = True      # 3. GET  /holdings/parties/{partyId}/arrangements

# --- Deposits Service: Account Lifecycle (5 APIs) ---
CREATE_CURRENT_ACCOUNT = True      # 4. POST /holdings/accounts/currentAccounts
CREATE_SAVINGS_ACCOUNT = True      # 5. POST /holdings/accounts/savingsAccounts
GET_ACCOUNT_DETAILS = True         # 6. GET  /holdings/accounts/{accountId}
GET_ACCOUNT_DETAILS_HOLDINGS = True # 7. GET  /holdings/accounts/{companyAccountId}/accountDetails (Holdings)
GET_ACCOUNT_BALANCES = True        # 8. GET  /holdings/accounts/{accountId}/balances

# --- Deposits Service: Payments (5 APIs) ---
FUND_ACCOUNT = True                # 9.  POST /order/payments/creditAccount (initial funding)
CREDIT_DEBIT = True                # 10. POST creditAccount  # 11. POST debitAccount
INTERNAL_TRANSFER = True           # 12. POST /order/payments/internalTransfer
RESERVE_FUNDS = True               # 13. POST /order/payments/reserveFunds (FIXED on modivju: 201 Created)
FUNDING_API = True                 # 14. POST /order/payments/funding

# --- Deposits Service: Fund Blocks (4 APIs) ---
CREATE_FUND_BLOCK = True           # 15. POST   /holdings/fundBlocks
GET_BLOCKED_FUNDS = True           # 16. GET    /holdings/accounts/{id}/blockedFunds
UPDATE_FUND_BLOCK = True           # 17. PUT    /holdings/fundBlocks/{ref}
DELETE_FUND_BLOCK = False          # 18. DELETE /holdings/fundBlocks/{ref} (broken on modivju: schema error)

# --- Deposits Service: Overdrafts (3 APIs) ---
CREATE_OVERDRAFT = True            # 19. POST   /holdings/accounts/overdraftLimits
CHANGE_OVERDRAFT = True            # 20. PUT    /holdings/accounts/{id}/overdraftLimits
DELETE_OVERDRAFT = True            # 21. DELETE /holdings/accounts/{id}/overdraftLimits

# --- Deposits Service: Balances & Statements (2 APIs) ---
GET_STATEMENT = True               # 22. GET /holdings/accounts/{accountId}/statement

# --- Deposits Service: Term Deposits (10 APIs) ---
CREATE_TERM_DEPOSIT = True         # 23. POST /holdings/deposits/termDeposits
GET_TD_DETAILS = True              # 24. GET  /holdings/deposits/{tdId}
GET_TD_DETAILS_HOLDINGS = True     # 25. GET  /holdings/accounts/{companyTdId}/accountDetails (Holdings)
GET_TD_BALANCE = True              # 26. GET  /holdings/deposits/{tdId}/balances
GET_TD_STATEMENT = True            # 27. GET  /holdings/deposits/{tdId}/statement
GET_TD_BLOCKED_FUNDS = True        # 28. GET  /holdings/deposits/{tdId}/blockedFunds
GET_PARTY_DEPOSITS = True          # 29. GET  /holdings/parties/{partyId}/deposits
GET_TD_TRANSACTIONS = True         # 30. GET  /holdings/accounts/{companyTdId}/transactions (Holdings)
GET_TD_PARTY_RELATION = True       # 31. GET  /holdings/parties/{partyId}/deposits/relation
TD_UNBLOCK_RESTRICTION = True      # 32. DELETE /holdings/deposits/{tdId}/restrictions

# --- Transact/Lending Service (5 APIs) ---
CREATE_CONSUMER_LOAN = True        # 33. POST /holdings/loans/consumerLoans (v6.5.0)
CREATE_PERSONAL_LOAN = True        # 34. POST /holdings/loans/personalLoans (v6.5.0)
GET_LOAN_DETAILS = True            # 35. GET  /holdings/loans/{arrangementId} (v8.0.0)
GET_LOAN_SCHEDULES = True          # 36. GET  /holdings/loans/{arrangementId}/schedules (v8.0.0)
GET_CUSTOMER_ARRANGEMENTS = True   # 37. GET  /holdings/customers/{customerId}/arrangements (v7.0.0)

# --- Product Designer Service (3 APIs) ---
LIST_PRODUCTS = True               # 38. GET /products
LIST_PRODUCT_TYPES = True          # 39. GET /products/productTypes
GET_PRODUCT = True                 # 40. GET /references/products/{productId}

# --- Holdings Service: Queries ---
QUERY_TRANSACTIONS = True          # GET /holdings/accounts/{companyAccountId}/transactions

# Pre-existing test data (fallback if USE_EXISTING_ACCOUNTS=True)
EXISTING_PARTY_ID = "2603564376"
EXISTING_ACCOUNT_ID = "1013715196"
EXISTING_SECOND_ACCOUNT_ID = "1013715207"

OUTPUT_FILE = "demooutput.txt"

# =============================================================================
# ENVIRONMENT CONFIGURATION
# =============================================================================
# Date handling - CRITICAL for correct API behavior
SYSTEM_DATE = "2025-03-14"  # T24 business date - use for ALL APIs

DEPOSITS_BASE_URL = "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0"
HOLDINGS_BASE_URL = "http://modivju0551.northeurope.cloudapp.azure.com/ms-holdings-api/api/v1.0.0"
PARTY_BASE_URL = "http://modivju0551.northeurope.cloudapp.azure.com/ms-party-api/api/v5.0.0"
TRANSACT_LENDING_V650_URL = "http://transact-modivju.northeurope.cloudapp.azure.com/irf-provider-container/api/v6.5.0"
TRANSACT_LENDING_V700_URL = "http://transact-modivju.northeurope.cloudapp.azure.com/irf-provider-container/api/v7.0.0"
TRANSACT_LENDING_V800_URL = "http://transact-modivju.northeurope.cloudapp.azure.com/irf-provider-container/api/v8.0.0"
EPD_BASE_URL = "http://modivju0551.northeurope.cloudapp.azure.com/ms-enterprise-product-design-api/api/v1.0.0"

COMPANY_ID = "GB0010001"

# =============================================================================
# CONSTRUCTED API ENDPOINTS
# =============================================================================
# Party Service
CREATE_PARTY_API = f"{PARTY_BASE_URL}/party/parties"
GET_PARTY_API = f"{PARTY_BASE_URL}/party/parties"

# Deposits Service - Account Lifecycle
CURRENT_ACCOUNT_API = f"{DEPOSITS_BASE_URL}/holdings/accounts/currentAccounts"
SAVINGS_ACCOUNT_API = f"{DEPOSITS_BASE_URL}/holdings/accounts/savingsAccounts"
GET_ACCOUNT_API = f"{DEPOSITS_BASE_URL}/holdings/accounts"

# Deposits Service - Payments
CREDIT_ACCOUNT_API = f"{DEPOSITS_BASE_URL}/order/payments/creditAccount"
DEBIT_ACCOUNT_API = f"{DEPOSITS_BASE_URL}/order/payments/debitAccount"
INTERNAL_TRANSFER_API = f"{DEPOSITS_BASE_URL}/order/payments/internalTransfer"
RESERVE_FUNDS_API = f"{DEPOSITS_BASE_URL}/order/payments/reserveFunds"
FUNDING_ENDPOINT = f"{DEPOSITS_BASE_URL}/order/payments/funding"

# Deposits Service - Fund Blocks & Overdrafts
FUND_BLOCKS_API = f"{DEPOSITS_BASE_URL}/holdings/fundBlocks"
OVERDRAFT_LIMITS_API = f"{DEPOSITS_BASE_URL}/holdings/accounts/overdraftLimits"

# Deposits Service - Term Deposits
TERM_DEPOSITS_API = f"{DEPOSITS_BASE_URL}/holdings/deposits/termDeposits"
GET_TD_API = f"{DEPOSITS_BASE_URL}/holdings/deposits"

# Transact/Lending Service
CONSUMER_LOAN_API = f"{TRANSACT_LENDING_V650_URL}/holdings/loans/consumerLoans"
PERSONAL_LOAN_API = f"{TRANSACT_LENDING_V650_URL}/holdings/loans/personalLoans"
GET_LOAN_API = f"{TRANSACT_LENDING_V800_URL}/holdings/loans"
GET_CUSTOMER_ARR_API = f"{TRANSACT_LENDING_V700_URL}/holdings/customers"

# Holdings Service
HOLDINGS_ACCOUNTS_API = f"{HOLDINGS_BASE_URL}/holdings/accounts"
HOLDINGS_PARTIES_API = f"{HOLDINGS_BASE_URL}/holdings/parties"

# Product Designer Service (EPD)
LIST_PRODUCTS_API = f"{EPD_BASE_URL}/products"
LIST_PRODUCT_TYPES_API = f"{EPD_BASE_URL}/products/productTypes"
GET_PRODUCT_API = f"{EPD_BASE_URL}/references/products"
DEFAULT_PRODUCT_ID = "ShortTermAutoRolloverDeposit"

# =============================================================================
# SAMPLE DATA
# =============================================================================
FALLBACK_PARTY_ID = "189993"
first_names = ["Alice", "Bob", "Charlie", "David", "Eve", "Fiona", "George",
               "Hannah", "Ian", "Julia", "John", "Sarah", "Michael", "Emma"]
last_names = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia",
              "Miller", "Davis", "Rodriguez", "Martinez"]

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def log_output(message):
    """Log message to both console and output file"""
    print(message)
    with open(OUTPUT_FILE, "a", encoding="utf-8") as f:
        f.write(message + "\n")

def make_api_call(url, method="GET", payload=None, description="API Call", timeout=30):
    """Generic API call function with error handling"""
    log_output(f"\n{'='*60}")
    log_output(f"API CALL: {description}")
    log_output(f"{'='*60}")
    log_output(f"URL: {url}")
    log_output(f"Method: {method}")

    if payload:
        log_output(f"Payload:\n{json.dumps(payload, indent=2)}")

    try:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}

        if method.upper() == "GET":
            response = requests.get(url, headers=headers, timeout=timeout)
        elif method.upper() == "POST":
            response = requests.post(url, headers=headers, json=payload, timeout=timeout)
        elif method.upper() == "PUT":
            response = requests.put(url, headers=headers, json=payload, timeout=timeout)
        elif method.upper() == "DELETE":
            if payload:
                response = requests.delete(url, headers=headers, json=payload, timeout=timeout)
            else:
                response = requests.delete(url, headers=headers, timeout=timeout)
        else:
            log_output(f"ERROR: Unsupported HTTP method: {method}")
            return None

        log_output(f"\nResponse Status: {response.status_code}")

        if response.text:
            try:
                response_json = response.json()
                log_output(f"Response Body:\n{json.dumps(response_json, indent=2)}")
                if 200 <= response.status_code < 300:
                    log_output("\n*** SUCCESS ***")
                    return response_json
                else:
                    log_output("\n*** FAILED ***")
                    return {"error": True, "status_code": response.status_code, "response": response_json}
            except json.JSONDecodeError:
                log_output(f"Response Body (Raw): {response.text[:500]}")
                if 200 <= response.status_code < 300:
                    return {"raw_response": response.text}
                else:
                    return {"error": True, "status_code": response.status_code}
        else:
            if 200 <= response.status_code < 300:
                log_output("\n*** SUCCESS (No response body) ***")
                return {"status": "success"}
            else:
                log_output("\n*** FAILED (No response body) ***")
                return {"error": True, "status_code": response.status_code}

    except requests.exceptions.Timeout:
        log_output(f"\n*** TIMEOUT: Request exceeded {timeout} seconds ***")
        return {"error": True, "timeout": True}
    except requests.exceptions.ConnectionError as e:
        log_output(f"\n*** CONNECTION ERROR: {str(e)} ***")
        return {"error": True, "connection_error": True}
    except Exception as e:
        log_output(f"\n*** EXCEPTION: {str(e)} ***")
        return {"error": True, "exception": str(e)}

# =============================================================================
# PARTY SERVICE OPERATIONS
# =============================================================================

def create_party():
    """Create a new party/customer via Party Service"""
    log_output("\n" + "#"*70)
    log_output("# PARTY SERVICE: Create New Party/Customer")
    log_output("#"*70)

    first_name = random.choice(first_names)
    last_name = random.choice(last_names)
    unique_id = uuid.uuid4().hex[:6].upper()

    payload = {
        "dateOfBirth": "1985-06-15",
        "cityOfBirth": "New York",
        "countryOfBirth": "US",
        "gender": "Male",
        "maritalStatus": "Married",
        "defaultLanguage": "English",
        "noOfDependents": 2,
        "partyType": "Individual",
        "partyStatus": "Prospect",
        "title": "Mr",
        "firstName": f"Demo{unique_id}",
        "middleName": "Test",
        "lastName": f"{last_name}{uuid.uuid4().hex[:6].upper()}",
        "nickName": "Demo",
        "nationalities": [{"country": "US"}],
        "citizenships": [{"countryOfCitizenship": "US", "endDate": "2030-12-31"}],
        "residences": [{"type": "Residence", "country": "US", "status": "Owner", "statutoryRequirementMet": True}],
        "partyIdentifiers": [{
            "type": "Passport",
            "status": "New",
            "issuingAuthority": "US State Department",
            "identifierNumber": f"P{uuid.uuid4().hex[:8].upper()}",
            "issuedDate": "2020-01-15",
            "expiryDate": "2030-01-15",
            "issuingCountry": "US",
            "primary": True
        }],
        "addresses": [{
            "communicationNature": "Physical",
            "communicationType": "MailingAddress",
            "addressType": "Home",
            "primary": "true",
            "countryCode": "US",
            "addressFreeFormat": [{"addressLine": "123 Main Street, New York, NY 10001"}],
            "town": "New York",
            "countrySubdivision": "New York",
            "postalOrZipCode": "10001"
        }]
    }

    response = make_api_call(CREATE_PARTY_API, "POST", payload, "Create Party/Customer")

    if response and not response.get("error"):
        party_id = response.get("id") or response.get("partyId") or response.get("customerId")
        if party_id:
            log_output(f"\n>>> Party created with ID: {party_id}")
            return {"party_id": party_id, "name": f"Demo{unique_id} {last_name}"}
    log_output(">>> Failed to create party")
    return None

def get_party_details(party_id):
    """Get party details via Party Service"""
    log_output("\n" + "#"*70)
    log_output(f"# PARTY SERVICE: Get Party Details ({party_id})")
    log_output("#"*70)

    url = f"{GET_PARTY_API}/{party_id}"
    return make_api_call(url, "GET", None, f"Get Party Details ({party_id})")

# =============================================================================
# DEPOSITS SERVICE: ACCOUNT LIFECYCLE
# =============================================================================

def create_current_account(party_id, account_name=None):
    """Create a current account via Deposits Service"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Create Current Account for Party {party_id}")
    log_output("#"*70)

    if not account_name:
        account_name = f"Current Account {uuid.uuid4().hex[:6].upper()}"

    payload = {
        "parties": [{"partyId": str(party_id), "partyRole": "OWNER"}],
        "accountName": account_name,
        "openingDate": SYSTEM_DATE,
        "productId": "CurrentAccount",
        "currency": "USD",
        "quotationReference": f"QUOT{int(time.time()*1000)}"
    }

    response = make_api_call(CURRENT_ACCOUNT_API, "POST", payload, "Create Current Account")

    if response and not response.get("error"):
        account_id = response.get("accountReference") or response.get("accountId")
        if account_id:
            log_output(f"\n>>> Current Account created: {account_id}")
            return {"account_id": account_id}
    return None

def create_savings_account(party_id, account_name=None):
    """Create a savings account via Deposits Service"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Create Savings Account for Party {party_id}")
    log_output("#"*70)

    if not account_name:
        account_name = f"Savings Account {uuid.uuid4().hex[:6].upper()}"

    payload = {
        "parties": [{"partyId": str(party_id), "partyRole": "OWNER"}],
        "accountName": account_name,
        "openingDate": SYSTEM_DATE,
        "productId": "SavingsAccount",
        "currency": "USD",
        "quotationReference": f"QUOT{int(time.time()*1000)}"
    }

    response = make_api_call(SAVINGS_ACCOUNT_API, "POST", payload, "Create Savings Account")

    if response and not response.get("error"):
        account_id = response.get("accountReference") or response.get("accountId")
        if account_id:
            log_output(f"\n>>> Savings Account created: {account_id}")
            return {"account_id": account_id}
    return None

def get_account_details(account_id):
    """Get account details via Deposits Service"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Get Account Details ({account_id})")
    log_output("#"*70)

    url = f"{GET_ACCOUNT_API}/{account_id}"
    return make_api_call(url, "GET", None, f"Get Account Details ({account_id})")

def get_account_details_holdings(account_id):
    """Get rich account details via Holdings Service"""
    log_output("\n" + "#"*70)
    log_output(f"# HOLDINGS SERVICE: Get Account Details ({account_id})")
    log_output("#"*70)

    company_account_id = f"{COMPANY_ID}-{account_id}"
    url = f"{HOLDINGS_ACCOUNTS_API}/{company_account_id}/accountDetails?alternatekey=accountId&alternatename=ACCOUNT"
    return make_api_call(url, "GET", None, f"Get Account Details - Holdings ({account_id})")

def get_account_balances(account_id):
    """Get account balances via Deposits Service"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Get Account Balances ({account_id})")
    log_output("#"*70)

    url = f"{GET_ACCOUNT_API}/{account_id}/balances"
    return make_api_call(url, "GET", None, f"Get Account Balances ({account_id})")

def get_account_statement(account_id):
    """Get account statement via Deposits Service"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Get Account Statement ({account_id})")
    log_output("#"*70)

    url = f"{GET_ACCOUNT_API}/{account_id}/statement"
    return make_api_call(url, "GET", None, f"Get Account Statement ({account_id})")

# =============================================================================
# DEPOSITS SERVICE: PAYMENT OPERATIONS
# =============================================================================

def credit_account(account_id, amount, description="Demo Credit Transaction"):
    """Credit (deposit) funds into an account"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Credit Account {account_id} with ${amount}")
    log_output("#"*70)

    payload = {
        "paymentTransactionReference": f"CREDIT{uuid.uuid4().hex[:6].upper()}",
        "paymentValueDate": SYSTEM_DATE,
        "creditAccount": str(account_id),
        "creditCurrency": "USD",
        "paymentAmount": amount,
        "paymentDescription": description
    }

    response = make_api_call(CREDIT_ACCOUNT_API, "POST", payload, f"Credit Account ${amount}")
    if response and not response.get("error"):
        log_output(f"\n>>> Account {account_id} credited with ${amount}")
    return response

def debit_account(account_id, amount, description="ATM Withdrawal"):
    """Debit (withdraw) funds from an account"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Debit Account {account_id} with ${amount}")
    log_output("#"*70)

    payload = {
        "paymentTransactionReference": f"DEBIT{uuid.uuid4().hex[:6].upper()}",
        "paymentValueDate": SYSTEM_DATE,
        "debitAccount": str(account_id),
        "debitCurrency": "USD",
        "paymentAmount": amount,
        "paymentDescription": description
    }

    response = make_api_call(DEBIT_ACCOUNT_API, "POST", payload, f"Debit Account ${amount}")
    if response and not response.get("error"):
        log_output(f"\n>>> Account {account_id} debited with ${amount}")
    return response

def internal_transfer(from_account, to_account, amount, description="Savings Transfer"):
    """Transfer funds between two accounts"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Internal Transfer ${amount} from {from_account} to {to_account}")
    log_output("#"*70)

    payload = {
        "paymentTransactionReference": f"TXN{uuid.uuid4().hex[:6].upper()}",
        "paymentValueDate": SYSTEM_DATE,
        "debitAccount": str(from_account),
        "creditAccount": str(to_account),
        "debitCurrency": "USD",
        "paymentAmount": amount,
        "paymentDescription": description
    }

    response = make_api_call(INTERNAL_TRANSFER_API, "POST", payload, f"Internal Transfer ${amount}")
    if response and not response.get("error"):
        log_output(f"\n>>> Transferred ${amount} from {from_account} to {to_account}")
    return response

def reserve_funds(account_id, amount, description="Reserved for pending transaction"):
    """Reserve/lock funds for a pending transaction"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Reserve ${amount} in Account {account_id}")
    log_output("#"*70)

    payload = {
        "paymentValueDate": SYSTEM_DATE,
        "debitAccount": str(account_id),
        "debitCurrency": "USD",
        "paymentAmount": amount,
        "paymentDescription": description,
        "narrative": "Fund reservation for demo",
        "paymentReservationReference": f"RES{uuid.uuid4().hex[:6].upper()}"
    }

    response = make_api_call(RESERVE_FUNDS_API, "POST", payload, f"Reserve Funds ${amount}")
    if response and not response.get("error"):
        log_output(f"\n>>> Reserved ${amount} in account {account_id}")
    return response

def fund_account(account_id, amount, narrative="Account funding"):
    """Fund an account via the funding endpoint"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Fund Account {account_id} with ${amount}")
    log_output("#"*70)

    payload = {
        "accountId": str(account_id),
        "paymentTransactionReference": f"FUND{uuid.uuid4().hex[:6].upper()}",
        "effectiveDate": SYSTEM_DATE,
        "fundingAmount": str(amount),  # modivju requires string
        "currency": "USD",
        "narrative": narrative
    }

    response = make_api_call(FUNDING_ENDPOINT, "POST", payload, f"Fund Account ${amount}")
    if response and not response.get("error"):
        log_output(f"\n>>> Account {account_id} funded with ${amount}")
    return response

# =============================================================================
# DEPOSITS SERVICE: FUND BLOCK OPERATIONS
# =============================================================================

def create_fund_block(account_id, amount):
    """Create a fund block on an account"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Create Fund Block ${amount} on Account {account_id}")
    log_output("#"*70)

    block_ref = f"BLOCK{uuid.uuid4().hex[:6].upper()}"
    payload = {
        "accountId": str(account_id),
        "blockedAmount": amount,
        "blockRemarks": "Blocked for security",
        "startDate": SYSTEM_DATE,
        "endDate": "2025-04-14",
        "blockingReference": block_ref
    }

    response = make_api_call(FUND_BLOCKS_API, "POST", payload, f"Create Fund Block ${amount}")
    if response and not response.get("error"):
        log_output(f"\n>>> Fund block created: {block_ref}")
        return {"block_ref": block_ref}
    return None

def get_blocked_funds(account_id):
    """Get blocked funds for an account"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Get Blocked Funds for Account {account_id}")
    log_output("#"*70)

    url = f"{GET_ACCOUNT_API}/{account_id}/blockedFunds"
    return make_api_call(url, "GET", None, "Get Blocked Funds")

def update_fund_block(account_id, block_ref, new_amount):
    """Update an existing fund block"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Update Fund Block {block_ref} to ${new_amount}")
    log_output("#"*70)

    payload = {
        "accountId": str(account_id),
        "blockedAmount": new_amount,
        "endDate": "2025-05-14",
        "blockRemarks": "Increased block amount"
    }

    url = f"{FUND_BLOCKS_API}/{block_ref}"
    response = make_api_call(url, "PUT", payload, f"Update Fund Block to ${new_amount}")
    if response and not response.get("error"):
        log_output(f"\n>>> Fund block {block_ref} updated to ${new_amount}")
    return response

def delete_fund_block(block_ref):
    """Delete a fund block"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Delete Fund Block {block_ref}")
    log_output("#"*70)

    url = f"{FUND_BLOCKS_API}/{block_ref}"
    response = make_api_call(url, "DELETE", None, f"Delete Fund Block {block_ref}")
    if response and not response.get("error"):
        log_output(f"\n>>> Fund block {block_ref} deleted")
    return response

# =============================================================================
# DEPOSITS SERVICE: OVERDRAFT OPERATIONS
# =============================================================================

def create_overdraft_limit(account_id, limit_amount=8000):
    """Create overdraft limit for an account"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Create Overdraft Limit ${limit_amount} for Account {account_id}")
    log_output("#"*70)

    payload = {
        "accountId": str(account_id),
        "overdraftLimitAmount": limit_amount,
        "overdraftAvailable": True,
        "effectiveDate": SYSTEM_DATE,
        "narrative": "Overdraft limit setup"
    }

    response = make_api_call(OVERDRAFT_LIMITS_API, "POST", payload, f"Create Overdraft Limit ${limit_amount}")
    if response and not response.get("error"):
        log_output(f"\n>>> Overdraft limit ${limit_amount} created for account {account_id}")
    return response

def change_overdraft_limit(account_id, new_limit_amount):
    """Change overdraft limit for an account"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Change Overdraft Limit to ${new_limit_amount}")
    log_output("#"*70)

    payload = {
        "accountId": str(account_id),
        "overdraftLimitAmount": new_limit_amount,
        "overdraftAvailable": True,
        "effectiveDate": SYSTEM_DATE,
        "narrative": "Overdraft limit updated"
    }

    url = f"{GET_ACCOUNT_API}/{account_id}/overdraftLimits"
    response = make_api_call(url, "PUT", payload, f"Change Overdraft Limit to ${new_limit_amount}")
    if response and not response.get("error"):
        log_output(f"\n>>> Overdraft limit changed to ${new_limit_amount}")
    return response

def delete_overdraft_limit(account_id):
    """Delete overdraft limit from an account"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Delete Overdraft Limit for Account {account_id}")
    log_output("#"*70)

    url = f"{GET_ACCOUNT_API}/{account_id}/overdraftLimits"
    payload = {"accountId": str(account_id)}
    response = make_api_call(url, "DELETE", payload, "Delete Overdraft Limit")
    if response and not response.get("error"):
        log_output(f"\n>>> Overdraft limit deleted for account {account_id}")
    return response

# =============================================================================
# DEPOSITS SERVICE: TERM DEPOSIT OPERATIONS
# =============================================================================

def create_term_deposit(party_id, funding_account_id):
    """Create a term deposit"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Create Term Deposit for Party {party_id}")
    log_output("#"*70)

    payload = {
        "parties": [{"partyId": str(party_id), "partyRole": "OWNER"}],
        "accountName": f"Term Deposit {uuid.uuid4().hex[:6].upper()}",
        "productId": "ShortTermAutoRolloverDeposit",
        "openingDate": SYSTEM_DATE,
        "currency": "USD",
        "quotationReference": f"QUOT{int(time.time()*1000)}",
        "depositAmount": "15000",  # modivju requires string
        "depositTerm": "1Y",
        "interestPayoutOption": "Settle at Scheduled Frequency",
        "interestPayoutFrequency": "Monthly",
        "fundingAccount": str(funding_account_id),
        "payoutAccount": str(funding_account_id)
    }

    response = make_api_call(TERM_DEPOSITS_API, "POST", payload, "Create Term Deposit")

    if response and not response.get("error"):
        td_id = response.get("accountReference") or response.get("termDepositId") or response.get("accountId")
        if td_id:
            log_output(f"\n>>> Term Deposit created: {td_id}")
            return {"td_id": td_id}
    return None

def get_td_details(td_id):
    """Get term deposit details"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Get Term Deposit Details ({td_id})")
    log_output("#"*70)

    url = f"{GET_TD_API}/{td_id}"
    return make_api_call(url, "GET", None, f"Get TD Details ({td_id})")

def get_td_details_holdings(td_id):
    """Get term deposit details via Holdings"""
    log_output("\n" + "#"*70)
    log_output(f"# HOLDINGS SERVICE: Get Term Deposit Details ({td_id})")
    log_output("#"*70)

    company_td_id = f"{COMPANY_ID}-{td_id}"
    url = f"{HOLDINGS_ACCOUNTS_API}/{company_td_id}/accountDetails?alternatekey=accountId&alternatename=ACCOUNT"
    return make_api_call(url, "GET", None, f"Get TD Details - Holdings ({td_id})")

def get_td_balance(td_id):
    """Get term deposit balance"""
    url = f"{GET_TD_API}/{td_id}/balances"
    return make_api_call(url, "GET", None, f"Get TD Balance ({td_id})")

def get_td_statement(td_id):
    """Get term deposit statement"""
    url = f"{GET_TD_API}/{td_id}/statement"
    return make_api_call(url, "GET", None, f"Get TD Statement ({td_id})")

def get_td_blocked_funds(td_id):
    """Get term deposit blocked funds"""
    url = f"{GET_TD_API}/{td_id}/blockedFunds"
    return make_api_call(url, "GET", None, f"Get TD Blocked Funds ({td_id})")

def get_party_deposits(party_id):
    """Get all deposits for a party"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Get Party Deposits for {party_id}")
    log_output("#"*70)

    url = f"{DEPOSITS_BASE_URL}/holdings/parties/{party_id}/deposits"
    return make_api_call(url, "GET", None, f"Get Party Deposits ({party_id})")

def get_td_transactions(td_id):
    """Get term deposit transactions via Holdings"""
    company_td_id = f"{COMPANY_ID}-{td_id}"
    url = f"{HOLDINGS_ACCOUNTS_API}/{company_td_id}/transactions"
    return make_api_call(url, "GET", None, f"Get TD Transactions ({td_id})")

def get_td_party_relation(party_id):
    """Get TD accounts related to a party"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Get TD Party Relation for {party_id}")
    log_output("#"*70)

    url = f"{DEPOSITS_BASE_URL}/holdings/parties/{party_id}/deposits/relation"
    return make_api_call(url, "GET", None, f"Get TD Party Relation ({party_id})")

def td_unblock_restriction(td_id):
    """Unblock a restriction on a term deposit"""
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Unblock Restriction on TD {td_id}")
    log_output("#"*70)

    payload = {
        "accountId": str(td_id),
        "unblockRestrictions": [{
            "restrictionCode": "1",
            "unblockingCode": "CUSTOMER.REQUEST",
            "unblockingReason": "Customer requested restriction removal",
            "endDate": "2025-04-30"
        }]
    }

    url = f"{GET_TD_API}/{td_id}/restrictions"
    return make_api_call(url, "DELETE", payload, f"Unblock TD Restriction ({td_id})")

# =============================================================================
# TRANSACT/LENDING SERVICE OPERATIONS
# =============================================================================

def create_consumer_loan(party_id, settlement_account_id, amount=5000, term="1Y"):
    """Create a consumer loan with disbursement to a deposits account"""
    log_output("\n" + "#"*70)
    log_output(f"# TRANSACT/LENDING: Create Consumer Loan")
    log_output(f"# Party: {party_id}, Amount: ${amount}, Term: {term}")
    log_output(f"# Disbursement Account: {settlement_account_id}")
    log_output("#"*70)

    settlement_account = f"deposits|{COMPANY_ID}|{settlement_account_id}"

    payload = {
        "header": {
            "override": {
                "overrideDetails": [
                    {"code": "O-12005", "id": "DM.CONFIRM.DOC", "type": "Warning", "responseCode": "RECEIVED"},
                    {"code": "O-11236", "id": "AA.SET.CUS.DIFF.FROM.ARR.CUS", "type": "Override", "responseCode": "YES"},
                    {"code": "O-13755", "id": "AA.CHG.ZERO.FOR.CURR.ACT", "type": "Override", "responseCode": "YES"},
                    {"code": "O-10942", "id": "ACCT.UNAUTH.OD", "type": "Override", "responseCode": "YES"}
                ]
            }
        },
        "body": {
            "partyIds": [{"partyId": str(party_id), "partyRole": "OWNER"}],
            "productId": "CONSUMER.LOAN",
            "currency": "USD",
            "commitment": [{"amount": str(amount), "term": term}],
            "settlement": [{
                "payout": [{"payoutSettlement": "YES", "property": [{"payoutAccount": settlement_account}]}],
                "assocSettlement": [
                    {"payinSettlement": "YES", "reference": [{"payinAccount": settlement_account}]},
                    {"payinSettlement": "YES", "reference": [{"payinAccount": settlement_account}]}
                ]
            }],
            "penaltyint": [{"interest": [{"fixedRate": "2"}]}]
        }
    }

    response = make_api_call(CONSUMER_LOAN_API, "POST", payload, "Create Consumer Loan", timeout=90)

    if response and not response.get("error"):
        loan_id = (response.get("id") or response.get("arrangementId") or
                   response.get("body", {}).get("arrangementActivity", {}).get("arrangementId") or
                   response.get("header", {}).get("aaaId"))
        if loan_id:
            log_output(f"\n>>> Consumer Loan created: {loan_id}")
            return {"loan_id": loan_id}
    return None

def create_personal_loan(party_id, settlement_account_id, amount=3000, term="1Y"):
    """Create a personal loan with disbursement to a deposits account"""
    log_output("\n" + "#"*70)
    log_output(f"# TRANSACT/LENDING: Create Personal Loan")
    log_output(f"# Party: {party_id}, Amount: ${amount}, Term: {term}")
    log_output(f"# Disbursement Account: {settlement_account_id}")
    log_output("#"*70)

    settlement_account = f"deposits|{COMPANY_ID}|{settlement_account_id}"

    payload = {
        "header": {
            "override": {
                "overrideDetails": [
                    {"code": "O-12005", "id": "DM.CONFIRM.DOC", "type": "Warning", "responseCode": "RECEIVED"},
                    {"code": "O-11236", "id": "AA.SET.CUS.DIFF.FROM.ARR.CUS", "type": "Override", "responseCode": "YES"},
                    {"code": "O-13755", "id": "AA.CHG.ZERO.FOR.CURR.ACT", "type": "Override", "responseCode": "YES"},
                    {"code": "O-10942", "id": "ACCT.UNAUTH.OD", "type": "Override", "responseCode": "YES"}
                ]
            }
        },
        "body": {
            "partyIds": [{"partyId": str(party_id), "partyRole": "OWNER"}],
            "productId": "PERSONAL.LOAN",
            "currency": "USD",
            "commitment": [{"amount": str(amount), "term": term}],
            "schedule": [{"payment": [{}, {"paymentFrequency": "e0Y e1M e0W e0D e0F"}]}],
            "settlement": [{
                "payout": [{"payoutSettlement": "YES", "property": [{"payoutAccount": settlement_account}]}],
                "assocSettlement": [
                    {"payinSettlement": "YES", "reference": [{"payinAccount": settlement_account}]},
                    {"payinSettlement": "YES", "reference": [{"payinAccount": settlement_account}]}
                ]
            }],
            "penaltyint": [{"interest": [{"fixedRate": "2"}]}]
        }
    }

    response = make_api_call(PERSONAL_LOAN_API, "POST", payload, "Create Personal Loan", timeout=90)

    if response and not response.get("error"):
        loan_id = (response.get("id") or response.get("arrangementId") or
                   response.get("body", {}).get("arrangementActivity", {}).get("arrangementId") or
                   response.get("header", {}).get("aaaId"))
        if loan_id:
            log_output(f"\n>>> Personal Loan created: {loan_id}")
            return {"loan_id": loan_id}
    return None

def get_loan_details(arrangement_id):
    """Get loan details via Transact/Lending v8"""
    log_output("\n" + "#"*70)
    log_output(f"# TRANSACT/LENDING: Get Loan Details ({arrangement_id})")
    log_output("#"*70)

    url = f"{GET_LOAN_API}/{arrangement_id}"
    return make_api_call(url, "GET", None, f"Get Loan Details ({arrangement_id})")

def get_loan_schedules(arrangement_id):
    """Get loan payment schedules via Transact/Lending v8"""
    log_output("\n" + "#"*70)
    log_output(f"# TRANSACT/LENDING: Get Loan Schedules ({arrangement_id})")
    log_output("#"*70)

    url = f"{GET_LOAN_API}/{arrangement_id}/schedules"
    return make_api_call(url, "GET", None, f"Get Loan Schedules ({arrangement_id})")

def get_customer_arrangements(customer_id):
    """Get all arrangements for a customer via Transact v7"""
    log_output("\n" + "#"*70)
    log_output(f"# TRANSACT/LENDING: Get Customer Arrangements ({customer_id})")
    log_output("#"*70)

    url = f"{GET_CUSTOMER_ARR_API}/{customer_id}/arrangements"
    return make_api_call(url, "GET", None, f"Get Customer Arrangements ({customer_id})")

# =============================================================================
# PRODUCT DESIGNER SERVICE (EPD)
# =============================================================================

def list_products():
    """List all products via Product Designer (EPD)"""
    log_output("\n" + "#"*70)
    log_output("# PRODUCT DESIGNER: List All Products")
    log_output("#"*70)

    response = make_api_call(LIST_PRODUCTS_API, "GET", None, "List All Products (EPD)")
    if response and not response.get("error"):
        if isinstance(response, list):
            log_output(f"\n>>> Retrieved {len(response)} products")
        elif "body" in response:
            items = response["body"] if isinstance(response["body"], list) else [response["body"]]
            log_output(f"\n>>> Retrieved {len(items)} products")
    return response

def list_product_types():
    """List all product types via Product Designer (EPD)"""
    log_output("\n" + "#"*70)
    log_output("# PRODUCT DESIGNER: List Product Types")
    log_output("#"*70)

    response = make_api_call(LIST_PRODUCT_TYPES_API, "GET", None, "List Product Types (EPD)")
    if response and not response.get("error"):
        if isinstance(response, list):
            log_output(f"\n>>> Retrieved {len(response)} product types")
        elif "body" in response:
            items = response["body"] if isinstance(response["body"], list) else [response["body"]]
            log_output(f"\n>>> Retrieved {len(items)} product types")
    return response

def get_product(product_id):
    """Get product details by ID via Product Designer (EPD)"""
    log_output("\n" + "#"*70)
    log_output(f"# PRODUCT DESIGNER: Get Product ({product_id})")
    log_output("#"*70)

    url = f"{GET_PRODUCT_API}/{product_id}"
    response = make_api_call(url, "GET", None, f"Get Product Details ({product_id})")
    if response and not response.get("error"):
        log_output(f"\n>>> Successfully retrieved product: {product_id}")
    return response

# =============================================================================
# HOLDINGS SERVICE: QUERY OPERATIONS
# =============================================================================

def query_account_transactions(account_id):
    """Query account transactions via Holdings Service"""
    log_output("\n" + "#"*70)
    log_output(f"# HOLDINGS SERVICE: Query Transactions for Account {account_id}")
    log_output("#"*70)

    holdings_account_id = f"{COMPANY_ID}-{account_id}"
    url = f"{HOLDINGS_ACCOUNTS_API}/{holdings_account_id}/transactions"

    response = make_api_call(url, "GET", None, "Query Account Transactions")
    if response and not response.get("error") and "items" in response:
        log_output(f"\n>>> Retrieved {len(response['items'])} transactions")
    return response

def query_party_arrangements(party_id):
    """Query all arrangements for a party via Holdings Service"""
    log_output("\n" + "#"*70)
    log_output(f"# HOLDINGS SERVICE: Query Party Arrangements for {party_id}")
    log_output("#"*70)

    url = f"{HOLDINGS_PARTIES_API}/{party_id}/arrangements"

    response = make_api_call(url, "GET", None, "Query Party Arrangements")
    if response and not response.get("error") and "arrangements" in response:
        arrangements = response["arrangements"]
        log_output(f"\n>>> Retrieved {len(arrangements)} arrangements")
        accounts = sum(1 for a in arrangements if a.get("productLine") == "ACCOUNTS")
        deposits = sum(1 for a in arrangements if a.get("productLine") == "DEPOSITS")
        loans = sum(1 for a in arrangements if a.get("productLine") == "LENDING" or "LOAN" in a.get("productGroup", "").upper())
        log_output(f"    - Current/Savings Accounts: {accounts}")
        log_output(f"    - Term Deposits: {deposits}")
        log_output(f"    - Loans: {loans}")
        for arr in arrangements:
            log_output(f"    - {arr.get('arrangementId')}: {arr.get('productGroup')} [{arr.get('arrangementStatus')}]")
    return response

# =============================================================================
# MAIN DEMO FLOW
# =============================================================================

def main():
    """Main demo flow - exercises ALL working APIs"""

    # Initialize output file
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("=" * 80 + "\n")
        f.write("MODULAR BANKING DEMO FLOW - COMPLETE API COVERAGE\n")
        f.write("Environment: modivju (northeurope Azure) - 202601-release\n")
        f.write(f"SYSTEM_DATE (T24 business): {SYSTEM_DATE}\n")
        f.write(f"Date used for all APIs: {SYSTEM_DATE}\n")
        f.write("=" * 80 + "\n\n")
        f.write(f"Execution Started: {datetime.now().isoformat()}\n")
        f.write(f"Company ID: {COMPANY_ID}\n")
        f.write("=" * 80 + "\n\n")

    log_output("=" * 80)
    log_output("STARTING MODULAR BANKING DEMO FLOW - COMPLETE API COVERAGE")
    log_output(f"SYSTEM_DATE: {SYSTEM_DATE} (used for all APIs)")
    log_output("=" * 80)

    # Track created entities
    party_id = None
    party_name = None
    account_id = None
    savings_account_id = None
    second_account_id = None
    fund_block_ref = None
    term_deposit_id = None
    consumer_loan_id = None
    personal_loan_id = None
    step = 1

    # =========================================================================
    # STEP 1: Party Service - Create Party
    # =========================================================================
    if USE_EXISTING_ACCOUNTS:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: USING EXISTING DATA\n{'*'*80}")
        party_id = EXISTING_PARTY_ID
        account_id = EXISTING_ACCOUNT_ID
        second_account_id = EXISTING_SECOND_ACCOUNT_ID
        party_name = "Existing Test Party"
        log_output(f"    Party: {party_id}, Account: {account_id}, Second: {second_account_id}")
        step += 1
    elif CREATE_PARTY:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: PARTY SERVICE - Create Party\n{'*'*80}")
        result = create_party()
        if result:
            party_id = result["party_id"]
            party_name = result.get("name", "Unknown")
        else:
            party_id = FALLBACK_PARTY_ID
            party_name = "Fallback Party"
        step += 1
        time.sleep(2)
    else:
        party_id = FALLBACK_PARTY_ID
        party_name = "Default Party"

    # Get party details
    if GET_PARTY and party_id and not USE_EXISTING_ACCOUNTS:
        get_party_details(party_id)
        time.sleep(1)

    # =========================================================================
    # STEP 2: Deposits Service - Create Current Account
    # =========================================================================
    if CREATE_CURRENT_ACCOUNT and party_id and not USE_EXISTING_ACCOUNTS:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Create Current Account\n{'*'*80}")
        result = create_current_account(party_id, f"{party_name}'s Current Account")
        if result:
            account_id = result["account_id"]
        step += 1
        time.sleep(2)

    # =========================================================================
    # STEP 3: Deposits Service - Create Savings Account
    # =========================================================================
    if CREATE_SAVINGS_ACCOUNT and party_id and not USE_EXISTING_ACCOUNTS:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Create Savings Account\n{'*'*80}")
        result = create_savings_account(party_id, f"{party_name}'s Savings Account")
        if result:
            savings_account_id = result["account_id"]
        step += 1
        time.sleep(2)

    # =========================================================================
    # STEP 4: Deposits Service - Fund Account (Credit)
    # =========================================================================
    if FUND_ACCOUNT and account_id:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Fund Account (Credit)\n{'*'*80}")
        credit_account(account_id, 50000, "Initial Deposit")
        step += 1
        time.sleep(2)

    # =========================================================================
    # STEP 5: Deposits Service - Funding API
    # =========================================================================
    if FUNDING_API and account_id:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Funding API\n{'*'*80}")
        fund_account(account_id, 15000, "Account funding")
        step += 1
        time.sleep(2)

    # =========================================================================
    # STEP 6: Deposits Service - Get Account Details
    # =========================================================================
    if GET_ACCOUNT_DETAILS and account_id:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Get Account Details\n{'*'*80}")
        get_account_details(account_id)
        step += 1
        time.sleep(1)

    # =========================================================================
    # STEP 7: Holdings Service - Get Account Details (Rich)
    # =========================================================================
    if GET_ACCOUNT_DETAILS_HOLDINGS and account_id:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: HOLDINGS SERVICE - Get Account Details\n{'*'*80}")
        get_account_details_holdings(account_id)
        step += 1
        time.sleep(1)

    # =========================================================================
    # STEP 8: Deposits Service - Get Account Balances
    # =========================================================================
    if GET_ACCOUNT_BALANCES and account_id:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Get Account Balances\n{'*'*80}")
        get_account_balances(account_id)
        step += 1
        time.sleep(1)

    # =========================================================================
    # STEP 9: Deposits Service - Get Account Statement
    # =========================================================================
    if GET_STATEMENT and account_id:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Get Account Statement\n{'*'*80}")
        get_account_statement(account_id)
        step += 1
        time.sleep(1)

    # =========================================================================
    # STEP 10: Create Second Account (for transfers)
    # =========================================================================
    if not USE_EXISTING_ACCOUNTS and party_id:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Create Second Current Account\n{'*'*80}")
        result = create_current_account(party_id, f"{party_name}'s Second Account")
        if result:
            second_account_id = result["account_id"]
        step += 1
        time.sleep(2)

    # =========================================================================
    # STEP 11: Deposits Service - Payment Operations
    # =========================================================================
    if CREDIT_DEBIT and account_id:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Payment Operations\n{'*'*80}")
        credit_account(account_id, 5000, "Salary Deposit")
        time.sleep(1)
        debit_account(account_id, 500, "ATM Withdrawal")
        time.sleep(1)
        credit_account(account_id, 1000, "Bonus Payment")
        step += 1
        time.sleep(2)

    # =========================================================================
    # STEP 12: Deposits Service - Internal Transfer
    # =========================================================================
    if INTERNAL_TRANSFER and account_id and second_account_id:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Internal Transfer\n{'*'*80}")
        internal_transfer(account_id, second_account_id, 2000, "Savings Transfer")
        step += 1
        time.sleep(2)

    # =========================================================================
    # STEP 13: Deposits Service - Reserve Funds
    # =========================================================================
    if RESERVE_FUNDS and account_id:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Reserve Funds\n{'*'*80}")
        reserve_funds(account_id, 500, "Reserved for pending transaction")
        step += 1
        time.sleep(2)

    # =========================================================================
    # STEP 14: Deposits Service - Fund Block Operations
    # =========================================================================
    if CREATE_FUND_BLOCK and account_id:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Fund Block Operations\n{'*'*80}")
        block_result = create_fund_block(account_id, 5000)
        if block_result:
            fund_block_ref = block_result["block_ref"]
            time.sleep(2)
            if GET_BLOCKED_FUNDS:
                get_blocked_funds(account_id)
                time.sleep(2)
            if UPDATE_FUND_BLOCK and fund_block_ref:
                update_fund_block(account_id, fund_block_ref, 7500)
                time.sleep(2)
            if GET_BLOCKED_FUNDS:
                get_blocked_funds(account_id)
                time.sleep(2)
            if DELETE_FUND_BLOCK and fund_block_ref:
                delete_fund_block(fund_block_ref)
        step += 1
        time.sleep(2)

    # =========================================================================
    # STEP 15: Deposits Service - Overdraft Operations
    # =========================================================================
    if CREATE_OVERDRAFT and account_id:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Overdraft Operations\n{'*'*80}")
        create_overdraft_limit(account_id, 8000)
        time.sleep(2)
        if CHANGE_OVERDRAFT:
            change_overdraft_limit(account_id, 12000)
            time.sleep(2)
        if DELETE_OVERDRAFT:
            delete_overdraft_limit(account_id)
        step += 1
        time.sleep(2)

    # =========================================================================
    # STEP 16: Deposits Service - Term Deposit Operations
    # =========================================================================
    if CREATE_TERM_DEPOSIT and party_id and account_id:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Term Deposit Operations\n{'*'*80}")
        td_result = create_term_deposit(party_id, account_id)
        if td_result:
            term_deposit_id = td_result["td_id"]
            time.sleep(2)

            if GET_TD_DETAILS:
                get_td_details(term_deposit_id)
                time.sleep(1)
            if GET_TD_DETAILS_HOLDINGS:
                get_td_details_holdings(term_deposit_id)
                time.sleep(1)
            if GET_TD_BALANCE:
                get_td_balance(term_deposit_id)
                time.sleep(1)
            if GET_TD_STATEMENT:
                get_td_statement(term_deposit_id)
                time.sleep(1)
            if GET_TD_BLOCKED_FUNDS:
                get_td_blocked_funds(term_deposit_id)
                time.sleep(1)
            if GET_TD_TRANSACTIONS:
                get_td_transactions(term_deposit_id)
                time.sleep(1)
            if GET_PARTY_DEPOSITS:
                get_party_deposits(party_id)
                time.sleep(1)
            if GET_TD_PARTY_RELATION:
                get_td_party_relation(party_id)
                time.sleep(1)
            if TD_UNBLOCK_RESTRICTION:
                td_unblock_restriction(term_deposit_id)
        step += 1
        time.sleep(2)

    # =========================================================================
    # STEP 17: Transact/Lending - Create Consumer Loan
    # =========================================================================
    if CREATE_CONSUMER_LOAN and party_id and account_id:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: TRANSACT/LENDING - Create Consumer Loan\n{'*'*80}")
        log_output(f"Settlement: deposits|{COMPANY_ID}|{account_id}")
        result = create_consumer_loan(party_id, account_id, 5000, "1Y")
        if result:
            consumer_loan_id = result["loan_id"]
        step += 1
        time.sleep(3)

    # =========================================================================
    # STEP 18: Transact/Lending - Create Personal Loan
    # =========================================================================
    if CREATE_PERSONAL_LOAN and party_id and account_id:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: TRANSACT/LENDING - Create Personal Loan\n{'*'*80}")
        log_output(f"Settlement: deposits|{COMPANY_ID}|{account_id}")
        result = create_personal_loan(party_id, account_id, 3000, "1Y")
        if result:
            personal_loan_id = result["loan_id"]
        step += 1
        time.sleep(3)

    # =========================================================================
    # STEP 19: Transact/Lending - Query Loan Details & Schedules
    # =========================================================================
    if (GET_LOAN_DETAILS or GET_LOAN_SCHEDULES) and consumer_loan_id:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: TRANSACT/LENDING - Query Loan Details\n{'*'*80}")
        if GET_LOAN_DETAILS:
            get_loan_details(consumer_loan_id)
            time.sleep(1)
        if GET_LOAN_SCHEDULES:
            get_loan_schedules(consumer_loan_id)
            time.sleep(1)
        if personal_loan_id:
            if GET_LOAN_DETAILS:
                get_loan_details(personal_loan_id)
                time.sleep(1)
            if GET_LOAN_SCHEDULES:
                get_loan_schedules(personal_loan_id)
        step += 1
        time.sleep(2)

    # =========================================================================
    # STEP 20: Holdings Service - Query Transactions
    # =========================================================================
    if QUERY_TRANSACTIONS and account_id:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: HOLDINGS SERVICE - Query Transactions\n{'*'*80}")
        query_account_transactions(account_id)
        step += 1
        time.sleep(2)

    # =========================================================================
    # STEP 21: Holdings Service - Query Party Arrangements
    # =========================================================================
    if GET_PARTY_ARRANGEMENTS and party_id:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: HOLDINGS SERVICE - Query Party Arrangements\n{'*'*80}")
        query_party_arrangements(party_id)
        step += 1
        time.sleep(1)

    # =========================================================================
    # STEP 22: Transact/Lending - Query Customer Arrangements
    # =========================================================================
    if GET_CUSTOMER_ARRANGEMENTS and party_id:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: TRANSACT/LENDING - Query Customer Arrangements\n{'*'*80}")
        get_customer_arrangements(party_id)
        step += 1

    # =========================================================================
    # STEP 23: Product Designer - List Products
    # =========================================================================
    if LIST_PRODUCTS:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: PRODUCT DESIGNER - List All Products\n{'*'*80}")
        list_products()
        step += 1
        time.sleep(1)

    # =========================================================================
    # STEP 24: Product Designer - List Product Types
    # =========================================================================
    if LIST_PRODUCT_TYPES:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: PRODUCT DESIGNER - List Product Types\n{'*'*80}")
        list_product_types()
        step += 1
        time.sleep(1)

    # =========================================================================
    # STEP 25: Product Designer - Get Product By ID
    # =========================================================================
    if GET_PRODUCT:
        log_output(f"\n\n{'*'*80}\n* STEP {step}: PRODUCT DESIGNER - Get Product ({DEFAULT_PRODUCT_ID})\n{'*'*80}")
        get_product(DEFAULT_PRODUCT_ID)
        step += 1
        time.sleep(1)

    # =========================================================================
    # FINAL SUMMARY
    # =========================================================================
    log_output("\n\n" + "=" * 80)
    log_output("DEMO FLOW COMPLETED - ALL WORKING APIS EXERCISED")
    log_output("=" * 80)
    log_output(f"Execution Finished: {datetime.now().isoformat()}")

    log_output("\n--- CREATED ENTITIES SUMMARY ---")
    log_output(f"Party ID: {party_id}")
    if party_name:
        log_output(f"Party Name: {party_name}")
    if account_id:
        log_output(f"\nCurrent Account: {account_id}")
        log_output(f"  Holdings Ref: {COMPANY_ID}-{account_id}")
        log_output(f"  Settlement Key: deposits|{COMPANY_ID}|{account_id}")
    if savings_account_id:
        log_output(f"Savings Account: {savings_account_id}")
    if second_account_id:
        log_output(f"Second Account: {second_account_id}")
    if term_deposit_id:
        log_output(f"Term Deposit: {term_deposit_id}")
    if consumer_loan_id:
        log_output(f"Consumer Loan: {consumer_loan_id}")
    if personal_loan_id:
        log_output(f"Personal Loan: {personal_loan_id}")

    log_output("\n--- SERVICES TESTED ---")
    log_output("Party Service: Create Party, Get Party Details, Get Party Arrangements")
    log_output("Deposits Service: Current Account, Savings Account, Credit, Debit, Transfer,")
    log_output("  Reserve Funds, Funding, Fund Blocks (CRUD), Overdrafts (CRUD),")
    log_output("  Account Balances, Account Statement, Term Deposits (lifecycle + query)")
    log_output("Holdings Service: Account Details, Transactions, Party Arrangements")
    log_output("Transact/Lending: Consumer Loan, Personal Loan, Loan Details, Schedules, Customer Arrangements")
    log_output("Product Designer (EPD): List Products, List Product Types, Get Product By ID")

    log_output("\n--- KNOWN NON-WORKING APIs on modivju (SKIPPED) ---")
    log_output("- delete-fund-block: DELETE /holdings/fundBlocks/{ref} (schema error)")
    log_output("- get-overdraft-status: GET /holdings/accounts/{id}/overdraftStatus")
    log_output("- get-interest-accruals: GET /holdings/accounts/{id}/interestAccruals")
    log_output("- change-branch: PUT /holdings/accounts/{id}/branch")
    log_output("- change-channel: PUT /holdings/accounts/{id}/channel")
    log_output("- change-dormancy: PUT /holdings/accounts/{id}/dormancyStatus")
    log_output("- post-restriction: PUT /holdings/accounts/{id}/restrictions")
    log_output("- change-statement-frequency: PUT /holdings/accounts/{id}/statementFrequencies")
    log_output("- account-opening-sim: POST /holdings/accounts/simulation")
    log_output("- account-migration: POST /holdings/accounts/migrations")
    log_output("- TD management (rollover, changeTerm, earlyWithdrawal, etc.): 404/405")

    log_output(f"\nDetailed logs saved to: {OUTPUT_FILE}")
    log_output("=" * 80)

if __name__ == "__main__":
    main()
