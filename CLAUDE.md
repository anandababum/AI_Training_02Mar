# Temenos Composable Banking — Claude Code Workspace

This workspace contains everything you need to build applications that
integrate with Temenos Composable Banking APIs using Claude Code.

## CRITICAL — Read Before Building

**Always test against the live Temenos sandbox and iterate.**
The OpenAPI specs and demo scripts provide the general shape, but the actual
T24/Transact backend has undocumented validation rules, response shapes that
differ from documentation, and error formats that need hands-on discovery.
After completing your initial build, run a systematic end-to-end test against
every API endpoint and fix issues iteratively.

## Workspace Contents

### API-Event/
OpenAPI specifications and AsyncAPI event schemas for Temenos microservices.
- `docs/` — Swagger/OpenAPI specs for Party, Deposits, Holdings, and Lending services
- Event schemas describing CloudEvents published to Azure Event Hub

### ConfluenceExports/
PDF documentation exported from Confluence covering:
- Composable Banking architecture and design principles
- Service integration patterns and best practices
- Deployment guides and environment configuration
- Business domain knowledge for banking operations

### Sandbox/
Working demo scripts and API guides:
- `demoflow.py` — Complete Python demo script exercising all working APIs end-to-end
- `demoflow_event.py` — Same flow with Kafka event capture for POST/PUT/DELETE operations
- `MODULAR_BANKING_API_GUIDE.md` — Comprehensive API reference organized by service

### Vocabulary/
Banking domain vocabulary and terminology definitions used across Temenos services.

### bian/
BIAN (Banking Industry Architecture Network) v12.0 architecture diagrams in PlantUML format:
- `PUML/` — 5 business area diagrams: Sales & Services, Operations & Execution, Risk & Compliance, Business Support, Reference Data
- `complete_bian_architecture.puml` / `complete_bian_architecture_v2.puml` — Full BIAN architecture views
- `bian_service_mapping.md` — Mapping between BIAN service domains and Temenos capabilities

### diagrams/
PlantUML sequence and component diagrams for core banking flows:
- `LoanDisbursementFlow.puml` — End-to-end loan origination and settlement sequence
- `AccountCreationFlow.puml` — Party creation → account opening → funding sequence
- `DebitCreditTransaction.puml` — Payment processing (credit/debit) sequence
- `ProductConfiguration.puml` — Product catalogue and pricing configuration sequence
- `components/` — Component architecture diagrams for each capability (Deposits, Retail Lending, Pricing, Product Management, Shared Business Services, Shared Technology)

## Architecture Overview

Temenos Composable Banking uses four core microservices:

| Service | Purpose | Base URL |
|---------|---------|----------|
| **Party** | Customer management (create, query, KYC) | `http://modivju0551.northeurope.cloudapp.azure.com/ms-party-api/api/v5.0.0` |
| **Deposits** | Account lifecycle, payments, fund blocks, overdrafts, term deposits | `http://deposits-modivju.northeurope.cloudapp.azure.com/irf-deposits-container/api/v1.0.0` |
| **Holdings** | Query layer for balances, transactions, account details, arrangements | `http://modivju0551.northeurope.cloudapp.azure.com/ms-holdings-api/api/v1.0.0` |
| **Lending** | Loan origination (consumer loans, personal loans via Transact) | `http://transact-modivju.northeurope.cloudapp.azure.com/irf-provider-container/api/v8.0.0` |

## Key Constraints

### System Date
The T24/Transact backend operates on business date **2025-03-14**.
All date fields (`openingDate`, `paymentValueDate`, `effectiveDate`, fund block dates)
**MUST** use `2025-03-14`. Payments with different dates will NOT be executed.

### Company ID
The sandbox company identifier is `GB0010001`. Holdings endpoints that use
`{companyAccountId}` require the format `GB0010001-{accountId}`.

### Authentication
The sandbox APIs do not require authentication tokens. All endpoints are open.

## API Patterns

### Path Parameters
- `{partyId}` — Customer/party identifier (e.g., `2603564376`)
- `{accountId}` — Account identifier (e.g., `1013715579`)
- `{id}` — Generic identifier, often `GB0010001-{accountId}` for Holdings
- `{blockReference}` — Fund block reference returned from create fund block
- `{companyAccountId}` — Format: `GB0010001-{accountId}` for Holdings account details

### Holdings Account Details
To query rich account details via Holdings, append query parameters:
```
GET /holdings/accounts/{companyAccountId}/accountDetails?alternatekey=accountId&alternatename=ACCOUNT
```

### Request/Response Patterns
- **POST** operations return a reference ID in the response (e.g., `accountReference`, `id`)
- **GET** operations on Holdings use the `GB0010001-{accountId}` format
- **Funding** requires `fundingAmount` as a **string**, not integer (e.g., `"10000"`)
- **DELETE overdraft** requires a body: `{"accountId": "..."}`

## Lessons Learned — Critical Integration Gotchas

These lessons come from real-world testing against the Temenos sandbox.
**Read these carefully before writing any integration code.**

### 1. Reference fields reject special characters

The `quotationReference` field in account creation and term deposit APIs rejects
underscores, hyphens, and non-alphanumeric characters. The API returns a cryptic
`"WRONG ALPHANUMERIC CHAR."` error with code `T24-000`.

**Rule:** When generating reference fields (`quotationReference`, `blockingReference`),
use ONLY uppercase letters and digits. Pattern: `{PREFIX}{6_RANDOM_DIGITS}`.
Example: `QUOT123456`, `BLOCK987654`.

```javascript
// WRONG — will be rejected
const ref = `QUOT_${Date.now()}_${Math.random().toString(36)}`;

// CORRECT
const ref = `QUOT${Math.floor(100000 + Math.random() * 900000)}`;
```

Note: `paymentTransactionReference` is more lenient and accepts underscores,
but for safety use alphanumeric-only references everywhere.

### 2. Error responses are arrays, not strings

Temenos APIs return errors as:
```json
{
  "error": [
    {"code": "T24-000", "message": "WRONG ALPHANUMERIC CHAR."}
  ]
}
```

**Rule:** Always handle error responses as `{ error: Array<{ code: string, message: string }> }`.
Extract and join the `.message` fields for display. Some APIs may return errors
with a 200 status code, so always check for the `error` property regardless of HTTP status.

```javascript
if (Array.isArray(data?.error)) {
  const msg = data.error.map(e => e.message || JSON.stringify(e)).join('; ');
  throw new Error(msg);
}
```

### 3. Holdings transaction response shape

The Holdings transactions API (`GET /holdings/accounts/{id}/transactions`) returns:
```json
{
  "items": [{
    "transactionReference": "CREDIT001",
    "bookingDate": "2025-03-14",
    "narrative": "Initial Deposit",
    "amountInAccountCurrency": 50000,
    "transactionAmount": 50000,
    "currency": "USD",
    "externalReference": "BOOK642354939300",
    "customerReference": "BOOK.ENTRIES.API...",
    "categorisactionId": 258
  }]
}
```

**Key differences from what you might assume:**
- Field is `narrative`, NOT `description`
- `amountInAccountCurrency` / `transactionAmount`, NOT separate `creditAmount` / `debitAmount`
- No `runningBalance` field exists
- Transaction direction is inferred from amount sign (positive = credit, negative = debit)
- Results are wrapped in `{ items: [...] }`

### 4. Holdings arrangements use alternateReferences for account IDs

The arrangements endpoint does not have a simple `accountId` field. The actual
account ID is inside `alternateReferences`:
```json
{
  "alternateReferences": [
    {"alternateType": "T24.IBAN", "alternateId": "GB0010001-GB96DEMO..."},
    {"alternateType": "ACCOUNT", "alternateId": "GB0010001-1013715331"}
  ]
}
```

**Rule:** To get the human-readable account ID, find the entry where
`alternateType === "ACCOUNT"` and strip the `GB0010001-` prefix.

### 5. Blocked funds GET returns metadata, not a list of blocks

`GET /holdings/accounts/{accountId}/blockedFunds` returns:
```json
{"account": "1013716192", "currency": "USD", "productCode": "AC", "companyCode": "GB0010001"}
```
NOT an array of block objects. To track individual blocks, maintain a local record
of `blockedReference` values returned from POST operations.

### 6. Fund block creation requires sufficient balance

Creating a fund block on an account with zero balance returns:
```
"Ac 1013716192 Today's Balance USD 0 will fall below Locked 500.00 from 20250314"
```
**Rule:** Always fund an account (via credit or funding API) before creating fund blocks.

### 7. Deposits vs Holdings — two views of the same data

- **Deposits service** (`GET /holdings/accounts/{accountId}`) returns minimal info:
  `accountId`, `currency`, `companyCode`, `accountStatus`, `startDate`, `parties`
- **Holdings service** (`GET /holdings/accounts/GB0010001-{accountId}/accountDetails?...`)
  returns rich, nested details: `baseDetails`, `accountDates`, `productDetails`,
  `services`, `roles`, `alternateReferences`, etc.

**Rule:** Use Deposits for simple lookups. Use Holdings for comprehensive details.
When building detailed account views, query both services.

## Building Guide — Example Applications

### Mobile Banking App
1. Use Party APIs to create/query customers
2. Use Deposits APIs to open current accounts and savings accounts
3. Implement payment flows (credit, debit, internal transfer)
4. Query transaction history and balances via Holdings
5. Display account details using Holdings account details endpoint

### Card Management Interface
1. Create accounts with Deposits APIs
2. Manage fund blocks (create, update, delete) for card authorization holds
3. Monitor real-time events for transaction notifications
4. Query blocked funds status

### Account Onboarding Flow
1. Create party (customer) with KYC details
2. Open current account linked to party
3. Fund the account with initial deposit
4. Set up overdraft limits if needed
5. Query arrangements to verify setup

### Loan Origination
1. Ensure customer has a funded deposit account (required for settlement)
2. Create consumer or personal loan via Lending API
3. Settlement accounts reference format: `deposits|GB0010001|{accountId}`
4. Override codes are required in the header for loan creation
5. Query loan details via Holdings arrangements

## Known Sandbox Limitations (modivju)
- `DELETE /holdings/fundBlocks/{ref}` has a schema error (modivju sandbox bug)
- `GET /holdings/accounts/{id}/overdraftStatus` fails on modivju
- Most CA/TD management PUT APIs (change-channel, change-dormancy, post-restriction, etc.) return 404/405 on modivju
- `fundingAmount` must be a **string** (e.g., `"10000"`)
- Holdings is a **query layer** — it does NOT process transactions
