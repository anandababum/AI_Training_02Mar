# Modular Banking API Guide

## Architecture Overview

Temenos Modular Banking is built on a **microservices architecture** with five distinct services that communicate via APIs and events. Each service is independently deployed, scaled, and versioned.

```
                              +-------------------+
                              |   Holdings API    |
                              |  (Query Layer)    |
                              +--------+----------+
                                       |
      +-------------+----------+-------+-------+----------+--------------+
      |              |                         |                         |
+-----+------+ +----+------+    +-------------+----------+    +---------+---------+
| Party Svc  | | EPD Svc   |    | Deposits Service       |    | Transact/Lending  |
| (ms-party) | | (ms-epd)  |    | (irf-deposits)         |    | (irf-provider)    |
+------------+ +-----------+    +-----------+------------+    +-------------------+
```

### Party Service
**Purpose:** Manages customer/party lifecycle independently from banking products.
**Key concept:** Party is a separate microservice - customers are created here first, then linked to accounts in Deposits or loans in Transact via their `partyId`.
**Base URL:** `http://modivju0551.northeurope.cloudapp.azure.com/ms-party-api/api/v5.0.0`

### Deposits Service
**Purpose:** Manages all deposit products - current accounts, savings accounts, term deposits, payments, fund blocks, and overdrafts.
**Key concept:** This is the core banking engine for deposits. It handles account creation, all payment operations (credit, debit, transfer), and deposit-specific features.
**Base URL:** `http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0`

### Holdings Service (Query Layer)
**Purpose:** Provides a read-only query view across all banking products. Aggregates data from Deposits, Lending, and other services.
**Key concept:** Holdings is the query layer - it provides rich account details, transaction history, and party arrangements that span across all product types. It is NOT a ledger; it simply reads and aggregates data from other services.
**Base URL:** `http://modivju0551.northeurope.cloudapp.azure.com/ms-holdings-api/api/v1.0.0`

### Transact/Lending Service
**Purpose:** Manages lending products - consumer loans, personal loans, and their lifecycle.
**Key concept:** Loans are created via Transact but disbursed into Deposits accounts. The settlement account format `deposits|{COMPANY_ID}|{accountId}` bridges the two services.
**Base URLs:**
- v6.5.0: `http://transact-modivju.northeurope.cloudapp.azure.com/irf-provider-container/api/v6.5.0` (loan creation)
- v7.0.0: `http://transact-modivju.northeurope.cloudapp.azure.com/irf-provider-container/api/v7.0.0` (customer arrangements)
- v8.0.0: `http://transact-modivju.northeurope.cloudapp.azure.com/irf-provider-container/api/v8.0.0` (loan details/schedules)

### Product Designer Service (EPD)
**Purpose:** Enterprise Product Design — manages banking product definitions, types, and configurations.
**Key concept:** Products (e.g. CurrentAccount, SavingsAccount, ShortTermAutoRolloverDeposit) are defined here. The EPD service is the master source for product templates used by Deposits, Lending, and other services.
**Base URL:** `http://modivju0551.northeurope.cloudapp.azure.com/ms-enterprise-product-design-api/api/v1.0.0`

---

## Modivju-Specific Notes

> **Environment:** modivju (202601-release) — northeurope region

### Data Type Restrictions
- **`fundingAmount` must be a STRING** (e.g., `"10000"`, not `10000`). The modivju sandbox rejects numeric values for this field.
- **`depositAmount`** can be a string (e.g., `"15000"`)

### Known Bugs (Modivju-Specific)
- **`DELETE /holdings/fundBlocks/{ref}`** — Returns a schema error on modivju. This is a sandbox bug; the API definition is correct but the backend rejects the request.
- **`GET /holdings/accounts/{id}/blockedFunds`** — Returns metadata only, not a list of individual blocks.
- **Most CA/TD management PUT APIs** (change-channel, change-dormancy, post-restriction, etc.) return 404/405 on modivju. These work on deplone.
- **`GET /holdings/accounts/{id}/overdraftStatus`** — Fails on modivju (works on deplone).

### What Works on Deplone but NOT Modivju
The following APIs are available on the deplone environment but return 404/405 on modivju: get-overdraft-status, get-interest-accruals, account-opening-sim, change-channel, change-dormancy, delete-fund-block, post-restriction, unblock-restriction, change-statement-frequency, account-migration, get-td-interest-accruals, td-manual-rollover, td-early-withdrawal-sim, td-post-restriction, td-dormancy-status, td-change-settlement, td-migration.

---

## Environment Configuration

### Current Environment: modivju (202601-release)

| Service | Base URL |
|---------|----------|
| Party | `http://modivju0551.northeurope.cloudapp.azure.com/ms-party-api/api/v5.0.0` |
| Deposits | `http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0` |
| Holdings | `http://modivju0551.northeurope.cloudapp.azure.com/ms-holdings-api/api/v1.0.0` |
| Transact Lending (create) | `http://transact-modivju.northeurope.cloudapp.azure.com/irf-provider-container/api/v6.5.0` |
| Transact Lending (query) | `http://transact-modivju.northeurope.cloudapp.azure.com/irf-provider-container/api/v8.0.0` |
| Transact (customer arr.) | `http://transact-modivju.northeurope.cloudapp.azure.com/irf-provider-container/api/v7.0.0` |
| Generic Config | `http://modivju0551.northeurope.cloudapp.azure.com/ms-genericconfig-api/api/v1.0.0` |
| Event Store | `http://modivju0551.northeurope.cloudapp.azure.com/ms-eventstore-api/api/v1.0.0` |

### Key Identifiers

| Identifier | Format | Example |
|------------|--------|---------|
| Company ID | `GB0010001` | `GB0010001` |
| Holdings Account ID | `{COMPANY_ID}-{accountId}` | `GB0010001-1013715579` |
| Settlement Account | `deposits\|{COMPANY_ID}\|{accountId}` | `deposits\|GB0010001\|1013715579` |

### Date Handling (CRITICAL)

| Date Type | Value | Usage |
|-----------|-------|-------|
| **SYSTEM_DATE** | `2025-03-14` | T24 business date. Use for **ALL** APIs: `openingDate`, `paymentValueDate`, `effectiveDate`, fund block `startDate`/`endDate` |

**Use SYSTEM_DATE for everything.** Payments will not be executed by the system if a different date is used.

### Event Hub (for Event Capture)

| Setting | Value |
|---------|-------|
| Namespace | `modivju0561.servicebus.windows.net` |
| Protocol | SASL_SSL (Kafka) |
| Port | 9093 |
| Connection String | `Endpoint=sb://modivju0561.servicebus.windows.net/;SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=<REDACTED>` |

### Event Topics

| Topic | Events |
|-------|--------|
| `deposits-event-topic` | Account creation, transactions, fund blocks |
| `modelbank-event-topic` | Lending: loans, disbursements (PRIMARY for loans) |
| `ms-eventstore-inbox-topic` | General event store (mirrors all events) |
| `ms-party-event-topic` | Party/customer events |

### Sample Test Data

**Party IDs:** `2603655230`, `2603564525`, `2603563579`
**Account IDs:** `1013715579`, `1013715207`, `1013715153`, `1013715218`
**Loan IDs:** `AA25105C4K2B`, `AA25105P4BJL`, `AA25105K15C6`, `AA25105CRKKJ`

---

## Party Service APIs

### Create Party/Customer

Creates a new party (customer) in the system. Must be done before creating accounts or loans.

**Endpoint:** `POST /party/parties`

```bash
curl -X POST "http://modivju0551.northeurope.cloudapp.azure.com/ms-party-api/api/v5.0.0/party/parties" \
  -H "Content-Type: application/json" \
  -d '{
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
    "firstName": "John",
    "middleName": "Demo",
    "lastName": "Smith",
    "nickName": "John",
    "nationalities": [{"country": "US"}],
    "citizenships": [{"countryOfCitizenship": "US", "endDate": "2030-12-31"}],
    "residences": [{"type": "Residence", "country": "US", "status": "Owner", "statutoryRequirementMet": true}],
    "partyIdentifiers": [{
      "type": "Passport", "status": "New", "issuingAuthority": "US State Department",
      "identifierNumber": "P12345678", "issuedDate": "2020-01-15", "expiryDate": "2030-01-15",
      "issuingCountry": "US", "holderName": "Mr. John Smith", "primary": true
    }],
    "addresses": [{
      "communicationNature": "Physical", "communicationType": "MailingAddress",
      "addressType": "Home", "primary": "true",
      "electronicAddress": "john.smith@example.com",
      "iddPrefixPhone": "1", "phoneNo": "5551234567",
      "countryCode": "US",
      "addressFreeFormat": [{"addressLine": "123 Main Street, New York, NY 10001"}],
      "town": "New York", "countrySubdivision": "New York", "postalOrZipCode": "10001"
    }]
  }'
```

**Notes:**
- `maritalStatus` must be `"Married"` (not `"Single"` - known constraint)
- Party ID is returned in the `id` field
- The party must exist before creating accounts or loans

### Get Party Details

**Endpoint:** `GET /party/parties/{partyId}`

```bash
curl -s "http://modivju0551.northeurope.cloudapp.azure.com/ms-party-api/api/v5.0.0/party/parties/2603655230"
```

---

## Deposits Service APIs

### Account Lifecycle

#### Create Current Account

**Endpoint:** `POST /holdings/accounts/currentAccounts`

```bash
curl -X POST "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/holdings/accounts/currentAccounts" \
  -H "Content-Type: application/json" \
  -d '{
    "parties": [{"partyId": "2603655230", "partyRole": "OWNER"}],
    "accountName": "My Current Account",
    "openingDate": "2025-03-14",
    "productId": "CurrentAccount",
    "currency": "USD",
    "quotationReference": "QUOT123456"
  }'
```

**Response:** `{"accountReference": "1013720572"}`

**Notes:**
- `openingDate` must use SYSTEM_DATE (`2025-03-14`)
- `productId` must be `"CurrentAccount"` (case-sensitive)

#### Create Savings Account

**Endpoint:** `POST /holdings/accounts/savingsAccounts`

```bash
curl -X POST "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/holdings/accounts/savingsAccounts" \
  -H "Content-Type: application/json" \
  -d '{
    "parties": [{"partyId": "2603655230", "partyRole": "OWNER"}],
    "accountName": "My Savings Account",
    "openingDate": "2025-03-14",
    "productId": "SavingsAccount",
    "currency": "USD",
    "quotationReference": "QUOT654321"
  }'
```

**Notes:**
- `productId` must be `"SavingsAccount"` (case-sensitive)
- Same payload structure as Current Account

#### Get Account Details (Deposits)

**Endpoint:** `GET /holdings/accounts/{accountId}`

```bash
curl -s "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/holdings/accounts/1013715579"
```

#### Get Account Balances

**Endpoint:** `GET /holdings/accounts/{accountId}/balances`

```bash
curl -s "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/holdings/accounts/1013715579/balances"
```

#### Get Account Statement

**Endpoint:** `GET /holdings/accounts/{accountId}/statement`

```bash
curl -s "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/holdings/accounts/1013715579/statement"
```

#### Get Party-Deposits Relation

**Endpoint:** `GET /holdings/parties/{partyId}/deposits`

```bash
curl -s "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/holdings/parties/2603655230/deposits"
```

### Payment Operations

#### Credit Account

Deposits funds into an account.

**Endpoint:** `POST /order/payments/creditAccount`

```bash
curl -X POST "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/order/payments/creditAccount" \
  -H "Content-Type: application/json" \
  -d '{
    "paymentTransactionReference": "CREDIT_001",
    "paymentValueDate": "2025-03-14",
    "creditAccount": "1013715579",
    "creditCurrency": "USD",
    "paymentAmount": 50000,
    "paymentDescription": "Initial Deposit"
  }'
```

**Notes:**
- `paymentValueDate` must use SYSTEM_DATE (`2025-03-14`)

#### Debit Account

Withdraws funds from an account.

**Endpoint:** `POST /order/payments/debitAccount`

```bash
curl -X POST "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/order/payments/debitAccount" \
  -H "Content-Type: application/json" \
  -d '{
    "paymentTransactionReference": "DEBIT_001",
    "paymentValueDate": "2025-03-14",
    "debitAccount": "1013715579",
    "debitCurrency": "USD",
    "paymentAmount": 500,
    "paymentDescription": "ATM Withdrawal"
  }'
```

**Notes:** Account must have sufficient funds. Overdraft debit does not work reliably.

#### Internal Transfer

Transfers funds between two accounts.

**Endpoint:** `POST /order/payments/internalTransfer`

```bash
curl -X POST "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/order/payments/internalTransfer" \
  -H "Content-Type: application/json" \
  -d '{
    "paymentTransactionReference": "TXN123456789",
    "paymentValueDate": "2025-03-14",
    "debitAccount": "1013715579",
    "creditAccount": "1013715207",
    "debitCurrency": "USD",
    "paymentAmount": 1000,
    "paymentDescription": "Transfer to savings"
  }'
```

**Notes:** Date format must be `YYYY-MM-DD` (not compact `YYYYMMDD`).

#### Reserve Funds

Reserves/locks funds for a pending transaction.

**Endpoint:** `POST /order/payments/reserveFunds`

```bash
curl -X POST "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/order/payments/reserveFunds" \
  -H "Content-Type: application/json" \
  -d '{
    "paymentValueDate": "2025-03-14",
    "debitAccount": "1013715579",
    "debitCurrency": "USD",
    "paymentAmount": 500,
    "paymentDescription": "Reserved for pending transaction",
    "paymentReservationReference": "RES_12345678"
  }'
```

#### Fund Account (Funding API)

Alternative funding endpoint.

**Endpoint:** `POST /order/payments/funding`

```bash
curl -X POST "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/order/payments/funding" \
  -H "Content-Type: application/json" \
  -d '{
    "accountId": "1013715579",
    "paymentTransactionReference": "FUND_12345678",
    "effectiveDate": "2025-03-14",
    "fundingAmount": "10000",
    "currency": "USD",
    "narrative": "Account Funding"
  }'
```

**Notes:**
- **`fundingAmount` must be a STRING on modivju** (e.g., `"10000"`, not `10000`)

### Fund Block Operations

#### Create Fund Block

**Endpoint:** `POST /holdings/fundBlocks`

```bash
curl -X POST "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/holdings/fundBlocks" \
  -H "Content-Type: application/json" \
  -d '{
    "accountId": "1013715579",
    "blockedAmount": 5000,
    "blockRemarks": "Blocked for security",
    "startDate": "2025-03-14",
    "endDate": "2025-04-13",
    "blockingReference": "BLOCK123"
  }'
```

**Notes:** `startDate`/`endDate` use SYSTEM_DATE (not today's date).

#### Get Blocked Funds

**Endpoint:** `GET /holdings/accounts/{accountId}/blockedFunds`

```bash
curl -s "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/holdings/accounts/1013715579/blockedFunds"
```

#### Update Fund Block

**Endpoint:** `PUT /holdings/fundBlocks/{blockReference}`

```bash
curl -X PUT "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/holdings/fundBlocks/BLOCK123" \
  -H "Content-Type: application/json" \
  -d '{
    "accountId": "1013715579",
    "blockedAmount": 7500,
    "endDate": "2025-05-13",
    "blockRemarks": "Updated fund block"
  }'
```

#### Delete Fund Block

**Endpoint:** `DELETE /holdings/fundBlocks/{blockReference}`

> **WARNING (Modivju):** This API has a known schema error bug on modivju. The request will fail with a backend error. Use deplone environment if you need to test fund block deletion.

```bash
curl -X DELETE "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/holdings/fundBlocks/BLOCK123"
```

### Overdraft Operations

#### Create Overdraft Limit

**Endpoint:** `POST /holdings/accounts/overdraftLimits`

```bash
curl -X POST "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/holdings/accounts/overdraftLimits" \
  -H "Content-Type: application/json" \
  -d '{
    "accountId": "1013715579",
    "overdraftLimitAmount": 8000,
    "overdraftAvailable": true,
    "effectiveDate": "2025-03-14",
    "narrative": "Overdraft limit setup"
  }'
```

#### Change Overdraft Limit

**Endpoint:** `PUT /holdings/accounts/{accountId}/overdraftLimits`

```bash
curl -X PUT "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/holdings/accounts/1013715579/overdraftLimits" \
  -H "Content-Type: application/json" \
  -d '{
    "overdraftLimitAmount": 12000,
    "overdraftAvailable": true,
    "effectiveDate": "2025-03-14",
    "narrative": "Overdraft limit updated"
  }'
```

#### Delete Overdraft Limit

**Endpoint:** `DELETE /holdings/accounts/{accountId}/overdraftLimits`

```bash
curl -X DELETE "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/holdings/accounts/1013715579/overdraftLimits"
```

**Notes:** `get-overdraft-status` (GET) is NOT working on modivju (works on deplone).

### Term Deposit Operations

#### Product IDs for Term Deposits

The correct productId for term deposits in this sandbox is the string `"ShortTermAutoRolloverDeposit"` (not a numeric code). This is the verified working product name. The numeric productCode 2112 maps to this product internally but the API expects the string name.

- **productId for term deposit:** `"ShortTermAutoRolloverDeposit"`
- **productCode (internal):** 2112
- **Product category:** Term Deposits (productCategoryId 6608, productGroup XPG.TermDeposits)

#### Create Term Deposit

**Endpoint:** `POST /holdings/deposits/termDeposits`

```bash
curl -X POST "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/holdings/deposits/termDeposits" \
  -H "Content-Type: application/json" \
  -d '{
    "parties": [{"partyId": "2603655230", "partyRole": "OWNER"}],
    "accountName": "My Term Deposit",
    "productId": "ShortTermAutoRolloverDeposit",
    "openingDate": "2025-03-14",
    "currency": "USD",
    "quotationReference": "QUOT789012",
    "depositAmount": "15000",
    "depositTerm": "1Y",
    "interestPayoutOption": "Settle at Scheduled Frequency",
    "interestPayoutFrequency": "Monthly",
    "fundingAccount": "1013715579",
    "payoutAccount": "1013715579"
  }'
```

**Notes:**
- `productId`: `"ShortTermAutoRolloverDeposit"` (verified working — use the string name, NOT numeric 2112)
- `fundingAccount` must be a funded current account

#### Get Term Deposit Details (Deposits)

**Endpoint:** `GET /holdings/deposits/{termDepositId}`

```bash
curl -s "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/holdings/deposits/1013720600"
```

#### Get Term Deposit Details (Holdings)

**Endpoint:** `GET /holdings/accounts/{COMPANY_ID}-{termDepositId}/accountDetails`

```bash
curl -s "http://modivju0551.northeurope.cloudapp.azure.com/ms-holdings-api/api/v1.0.0/holdings/accounts/GB0010001-1013720600/accountDetails?alternatekey=accountId&alternatename=ACCOUNT"
```

#### Get Term Deposit Balance

**Endpoint:** `GET /holdings/deposits/{termDepositId}/balances`

```bash
curl -s "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/holdings/deposits/1013720600/balances"
```

#### Get Term Deposit Statement

**Endpoint:** `GET /holdings/deposits/{termDepositId}/statement`

```bash
curl -s "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/holdings/deposits/1013720600/statement"
```

#### Get Term Deposit Blocked Funds

**Endpoint:** `GET /holdings/deposits/{termDepositId}/blockedFunds`

```bash
curl -s "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/holdings/deposits/1013720600/blockedFunds"
```

#### Get Party Deposits

**Endpoint:** `GET /holdings/parties/{partyId}/deposits`

```bash
curl -s "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/holdings/parties/2603655230/deposits"
```

#### Get Term Deposit Transactions (Holdings)

**Endpoint:** `GET /holdings/accounts/{COMPANY_ID}-{termDepositId}/transactions`

```bash
curl -s "http://modivju0551.northeurope.cloudapp.azure.com/ms-holdings-api/api/v1.0.0/holdings/accounts/GB0010001-1013720600/transactions"
```

#### Unblock Term Deposit Restriction

The only working restriction operation for term deposits on modivju.

**Endpoint:** `DELETE /holdings/deposits/{termDepositId}/restrictions`

```bash
curl -X DELETE "http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0/holdings/deposits/1013720600/restrictions" \
  -H "Content-Type: application/json" \
  -d '{
    "accountId": "1013720600",
    "unblockRestrictions": [{
      "restrictionCode": "POSTING_RESTRICT",
      "unblockingCode": "MANUAL_UNBLOCK",
      "unblockingReason": "Demo unblock"
    }]
  }'
```

---

## Holdings Service APIs

Holdings is the **read-only query layer** across all banking products. It aggregates data from Deposits, Lending, and other services.

### Get Account Details (Rich)

Returns comprehensive account information including balances.

**Endpoint:** `GET /holdings/accounts/{COMPANY_ID}-{accountId}/accountDetails`

```bash
curl -s "http://modivju0551.northeurope.cloudapp.azure.com/ms-holdings-api/api/v1.0.0/holdings/accounts/GB0010001-1013715579/accountDetails?alternatekey=accountId&alternatename=ACCOUNT"
```

**Notes:**
- Account ID must include company code prefix: `GB0010001-{accountId}`
- Query parameters `alternatekey=accountId&alternatename=ACCOUNT` are required

### Get Account Transactions

Returns transaction history for an account.

**Endpoint:** `GET /holdings/accounts/{COMPANY_ID}-{accountId}/transactions`

```bash
curl -s "http://modivju0551.northeurope.cloudapp.azure.com/ms-holdings-api/api/v1.0.0/holdings/accounts/GB0010001-1013715579/transactions"
```

### Get Party Arrangements

Returns all arrangements (accounts, deposits, loans) for a party across all services.

**Endpoint:** `GET /holdings/parties/{partyId}/arrangements`

```bash
curl -s "http://modivju0551.northeurope.cloudapp.azure.com/ms-holdings-api/api/v1.0.0/holdings/parties/2603655230/arrangements"
```

**Product Lines in Response:**
- `ACCOUNTS` - Current/Savings Accounts
- `DEPOSITS` - Term Deposits
- `LENDING` - Loans

---

## Transact/Lending Service APIs

### Create Consumer Loan

Creates a consumer loan with automatic disbursement to a Deposits account.

**Endpoint:** `POST /holdings/loans/consumerLoans` (v6.5.0)

```bash
curl -X POST "http://transact-modivju.northeurope.cloudapp.azure.com/irf-provider-container/api/v6.5.0/holdings/loans/consumerLoans" \
  -H "Content-Type: application/json" \
  -d '{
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
      "partyIds": [{"partyId": "2603655230", "partyRole": "OWNER"}],
      "productId": "CONSUMER.LOAN",
      "currency": "USD",
      "arrangementEffectiveDate": "",
      "commitment": [{"amount": "5000", "term": "1Y"}],
      "settlement": [{
        "payout": [{"payoutSettlement": "YES", "property": [{"payoutAccount": "deposits|GB0010001|1013715579"}]}],
        "assocSettlement": [
          {"payinSettlement": "YES", "payInRCType": "", "reference": [{"payinAccount": "deposits|GB0010001|1013715579"}]},
          {"payinSettlement": "YES", "payInRCType": "", "reference": [{"payinAccount": "deposits|GB0010001|1013715579"}]}
        ]
      }],
      "penaltyint": [{"interest": [{"fixedRate": "2"}]}]
    }
  }'
```

**Settlement Account Format:**
- Format: `deposits|{COMPANY_ID}|{accountId}`
- Example: `deposits|GB0010001|1013715579`
- The payout account receives the loan disbursement
- The payin accounts handle loan repayments

**Required Overrides:** All four overrides (O-12005, O-11236, O-13755, O-10942) must be included or the loan creation will fail.

### Create Personal Loan

Creates a personal loan with automatic disbursement.

**Endpoint:** `POST /holdings/loans/personalLoans` (v6.5.0)

```bash
curl -X POST "http://transact-modivju.northeurope.cloudapp.azure.com/irf-provider-container/api/v6.5.0/holdings/loans/personalLoans" \
  -H "Content-Type: application/json" \
  -d '{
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
      "partyIds": [{"partyId": "2603655230", "partyRole": "OWNER"}],
      "productId": "PERSONAL.LOAN",
      "currency": "USD",
      "arrangementEffectiveDate": "",
      "commitment": [{"amount": "3000", "term": "1Y"}],
      "schedule": [{"payment": [{}, {"paymentFrequency": "e0Y e1M e0W e0D e0F"}]}],
      "settlement": [{
        "payout": [{"payoutSettlement": "YES", "property": [{"payoutAccount": "deposits|GB0010001|1013715579"}]}],
        "assocSettlement": [
          {"payinSettlement": "YES", "payInRCType": "", "reference": [{"payinAccount": "deposits|GB0010001|1013715579"}]},
          {"payinSettlement": "YES", "payInRCType": "", "reference": [{"payinAccount": "deposits|GB0010001|1013715579"}]}
        ]
      }],
      "penaltyint": [{"interest": [{"fixedRate": "2"}]}]
    }
  }'
```

**Notes:**
- Personal loan has an additional `schedule` field for payment frequency
- `paymentFrequency`: `"e0Y e1M e0W e0D e0F"` = monthly payments

### Get Loan Details

**Endpoint:** `GET /holdings/loans/{arrangementId}` (v8.0.0)

```bash
curl -s "http://transact-modivju.northeurope.cloudapp.azure.com/irf-provider-container/api/v8.0.0/holdings/loans/AA25105C4K2B"
```

### Get Loan Schedules

Returns the payment schedule for a loan.

**Endpoint:** `GET /holdings/loans/{arrangementId}/schedules` (v8.0.0)

```bash
curl -s "http://transact-modivju.northeurope.cloudapp.azure.com/irf-provider-container/api/v8.0.0/holdings/loans/AA25105C4K2B/schedules"
```

### Get Customer Arrangements

Returns all arrangements for a customer from the Transact perspective.

**Endpoint:** `GET /holdings/customers/{customerId}/arrangements` (v7.0.0)

```bash
curl -s "http://transact-modivju.northeurope.cloudapp.azure.com/irf-provider-container/api/v7.0.0/holdings/customers/2603655230/arrangements"
```

---

## Loan Disbursement Flow (Cross-Service Integration)

The key integration between Transact (lending) and Deposits (accounts):

1. **Create Party** in Party Service
2. **Create Current Account** in Deposits Service
3. **Fund the Account** with initial credit (required for loan fees)
4. **Create Loan** in Transact with settlement pointing to deposits account:
   ```
   payoutAccount: deposits|GB0010001|{account_id}
   payinAccount: deposits|GB0010001|{account_id}
   ```
5. Loan disbursement is **automatically credited** to the deposits account
6. **Query Party Arrangements** (Holdings) to see both account and loan
7. **Get Loan Details** and **Schedules** from Transact

---

## Product Designer (EPD) APIs

### List All Products

Lists all available banking products configured in the system.

**Endpoint:** `GET /products`

```bash
curl -s "http://modivju0551.northeurope.cloudapp.azure.com/ms-enterprise-product-design-api/api/v1.0.0/products" \
  -H "Accept: application/json"
```

### List Product Types

Lists all product type categories (e.g. CurrentAccount, TermDeposit, Loan).

**Endpoint:** `GET /products/productTypes`

```bash
curl -s "http://modivju0551.northeurope.cloudapp.azure.com/ms-enterprise-product-design-api/api/v1.0.0/products/productTypes" \
  -H "Accept: application/json"
```

### Get Product By ID

Retrieves the full definition of a specific product by its ID.

**Endpoint:** `GET /references/products/{productId}`

```bash
curl -s "http://modivju0551.northeurope.cloudapp.azure.com/ms-enterprise-product-design-api/api/v1.0.0/references/products/ShortTermAutoRolloverDeposit" \
  -H "Accept: application/json"
```

**Common Product IDs:**
- `CurrentAccount` — Standard current account
- `SavingsAccount` — Savings account
- `ShortTermAutoRolloverDeposit` — Term deposit with auto-rollover
- `CONSUMER.LOAN` — Consumer loan product
- `PERSONAL.LOAN` — Personal loan product

---

## Complete API Status Summary

### Working APIs (37)

| # | API | Method | Endpoint | Service |
|---|-----|--------|----------|---------|
| 1 | Create Party | POST | `/party/parties` | Party |
| 2 | Get Party Details | GET | `/party/parties/{partyId}` | Party |
| 3 | Create Current Account | POST | `/holdings/accounts/currentAccounts` | Deposits |
| 4 | Create Savings Account | POST | `/holdings/accounts/savingsAccounts` | Deposits |
| 5 | Get Account Details | GET | `/holdings/accounts/{accountId}` | Deposits |
| 6 | Get Account Balances | GET | `/holdings/accounts/{accountId}/balances` | Deposits |
| 7 | Get Account Statement | GET | `/holdings/accounts/{accountId}/statement` | Deposits |
| 8 | Get Party-Deposits Relation | GET | `/holdings/parties/{partyId}/deposits` | Deposits |
| 9 | Credit Account | POST | `/order/payments/creditAccount` | Deposits |
| 10 | Debit Account | POST | `/order/payments/debitAccount` | Deposits |
| 11 | Internal Transfer | POST | `/order/payments/internalTransfer` | Deposits |
| 12 | Reserve Funds | POST | `/order/payments/reserveFunds` | Deposits |
| 13 | Fund Account | POST | `/order/payments/funding` | Deposits |
| 14 | Create Fund Block | POST | `/holdings/fundBlocks` | Deposits |
| 15 | Get Blocked Funds | GET | `/holdings/accounts/{id}/blockedFunds` | Deposits |
| 16 | Update Fund Block | PUT | `/holdings/fundBlocks/{ref}` | Deposits |
| 17 | Create Overdraft Limit | POST | `/holdings/accounts/overdraftLimits` | Deposits |
| 18 | Change Overdraft Limit | PUT | `/holdings/accounts/{id}/overdraftLimits` | Deposits |
| 19 | Delete Overdraft Limit | DELETE | `/holdings/accounts/{id}/overdraftLimits` | Deposits |
| 20 | Create Term Deposit | POST | `/holdings/deposits/termDeposits` | Deposits |
| 21 | Get TD Details | GET | `/holdings/deposits/{tdId}` | Deposits |
| 22 | Get TD Balance | GET | `/holdings/deposits/{tdId}/balances` | Deposits |
| 23 | Get TD Statement | GET | `/holdings/deposits/{tdId}/statement` | Deposits |
| 24 | Get TD Blocked Funds | GET | `/holdings/deposits/{tdId}/blockedFunds` | Deposits |
| 25 | Get Party Deposits | GET | `/holdings/parties/{partyId}/deposits` | Deposits |
| 26 | Unblock TD Restriction | DELETE | `/holdings/deposits/{tdId}/restrictions` | Deposits |
| 27 | Get Account Details (Rich) | GET | `/holdings/accounts/{companyAccountId}/accountDetails` | Holdings |
| 28 | Get Transactions | GET | `/holdings/accounts/{companyAccountId}/transactions` | Holdings |
| 29 | Get Party Arrangements | GET | `/holdings/parties/{partyId}/arrangements` | Holdings |
| 30 | Create Consumer Loan | POST | `/holdings/loans/consumerLoans` (v6.5.0) | Transact |
| 31 | Create Personal Loan | POST | `/holdings/loans/personalLoans` (v6.5.0) | Transact |
| 32 | Get Loan Details | GET | `/holdings/loans/{arrangementId}` (v8.0.0) | Transact |
| 33 | Get Loan Schedules | GET | `/holdings/loans/{arrangementId}/schedules` (v8.0.0) | Transact |
| 34 | Get Customer Arrangements | GET | `/holdings/customers/{customerId}/arrangements` (v7.0.0) | Transact |
| 35 | List Products | GET | `/products` | EPD |
| 36 | List Product Types | GET | `/products/productTypes` | EPD |
| 37 | Get Product By ID | GET | `/references/products/{productId}` | EPD |

### Known Non-Working APIs on Modivju (Skip in Demo)

| API | Issue |
|-----|-------|
| Delete Fund Block | `DELETE /holdings/fundBlocks/{ref}` — schema error (modivju sandbox bug) |
| Get Overdraft Status | `GET /holdings/accounts/{id}/overdraftStatus` — fails on modivju |
| Get Interest Accruals | `GET /holdings/accounts/{id}/interestAccruals` — 404/405 on modivju |
| Change Branch | `PUT /holdings/accounts/{id}/branch` — fails |
| Change Channel | `PUT /holdings/accounts/{id}/channel` — 404/405 on modivju |
| Change Dormancy | `PUT /holdings/accounts/{id}/dormancy` — 404/405 on modivju |
| Post Restriction | `PUT /holdings/accounts/{id}/restrictions` — 404/405 on modivju |
| Unblock Restriction | `DELETE /holdings/accounts/{id}/restrictions` — 404/405 on modivju |
| Change Statement Freq | `PUT /holdings/accounts/{id}/statementFrequency` — 404/405 on modivju |
| Account Migration | `PUT /holdings/accounts/{id}/migration` — 404/405 on modivju |
| Account Opening Sim | `POST /holdings/accounts/currentAccounts/simulation` — 404/405 on modivju |
| TD Rollover | `PUT /holdings/deposits/{id}/rollover` — 404/405 |
| TD Change Term | `PUT /holdings/deposits/{id}/changeTerm` — 404/405 |
| TD Early Withdrawal Sim | `PUT /holdings/deposits/{id}/earlyWithdrawal` — 404/405 on modivju |
| TD Post Restriction | `PUT /holdings/deposits/{id}/restrictions` — 404/405 on modivju |
| TD Dormancy Status | `PUT /holdings/deposits/{id}/dormancy` — 404/405 on modivju |
| TD Change Settlement | `PUT /holdings/deposits/{id}/settlement` — 404/405 on modivju |
| TD Migration | `PUT /holdings/deposits/{id}/migration` — 404/405 on modivju |
| TD Funding | `POST /holdings/deposits/{id}/funding` — 404/405 |
| Debit with Overdraft | Fails when using overdraft amount |

---

## Demo Scripts

### demoflow.py
API-only demo script that exercises all working APIs across all services. Generates `demooutput.txt` with full request/response logs. See this script for complete API payloads and correct data types.

### demoflow_event.py
Same comprehensive API coverage as `demoflow.py` but with Azure Event Hub integration. Captures events from Kafka topics during each operation. Generates `demooutput_event.txt`.

**Dependencies:**
```bash
pip install requests confluent-kafka
```

### Health Check APIs

```bash
# Holdings Health
curl -s "http://modivju0551.northeurope.cloudapp.azure.com/ms-holdings-api/api/v1.0.0/health/api"

# Party Health
curl -s "http://modivju0551.northeurope.cloudapp.azure.com/ms-party-api/api/v1.0.0/health/api"

# Generic Config Health
curl -s "http://modivju0551.northeurope.cloudapp.azure.com/ms-genericconfig-api/api/v1.0.0/health/api"

# Event Store Health
curl -s "http://modivju0551.northeurope.cloudapp.azure.com/ms-eventstore-api/api/v1.0.0/health/api"

# Product Designer (EPD) Health
curl -s "http://modivju0551.northeurope.cloudapp.azure.com/ms-enterprise-product-design-api/api/v1.0.0/health/api"
```

---

*Last Updated: February 2026*
*Environment: modivju (202601-release)*
