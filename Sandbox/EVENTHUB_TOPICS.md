# Event Hub Topics - modivju0561

## Connection Details

| Setting | Value |
|---------|-------|
| Namespace | `modivju0561.servicebus.windows.net` |
| Port | 9093 |
| Protocol | SASL_SSL (Kafka) |
| SASL Mechanism | PLAIN |
| Username | `$ConnectionString` |
| Connection String | `Endpoint=sb://modivju0561.servicebus.windows.net/;SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=<REDACTED>` |

---

## All Topics (25 total)

| Topic | Partitions | Purpose |
|-------|------------|---------|
| `accounttbc-event-topic` | 4 | Account TBC events |
| `api-event-topic` | 1 | API events |
| `assembled-event` | 4 | Assembled events |
| `deposits-event-topic` | 4 | Deposits module events (accounts, transactions) |
| `error` | 1 | General error events |
| `error-holdings` | 4 | Holdings error events |
| `external-account-event` | 4 | External account events |
| `external-holdings-event` | 4 | External holdings events |
| **`modelbank-event-topic`** | 1 | **ModelBank events (includes LENDING)** |
| `ms-adapterservice-event-topic` | 4 | Adapter service events |
| `ms-adapterservice-inbox-error-topic` | 4 | Adapter service errors |
| `ms-enterprise-product-design-event-topic` | 4 | Enterprise Product Design events |
| `ms-epd-transact-topic` | 1 | EPD-Transact integration events |
| `ms-epp-basecondition-topic` | 1 | EPP base condition events |
| `ms-eventstore-inbox-error-topic` | 4 | Event store error events |
| **`ms-eventstore-inbox-topic`** | 4 | **Event store inbox (includes LENDING)** |
| `ms-holdings-event-topic` | 1 | Holdings microservice events |
| `ms-party-event-topic` | 1 | Party microservice events |
| `ms-party-inbox-topic` | 4 | Party inbox events |
| `ms-party-outbox-topic` | 4 | Party outbox events |
| `partyservice` | 4 | Party service events |
| `reprocess-holdings` | 4 | Holdings reprocessing events |
| `table-update` | 4 | Table update events |
| `table-update-paymentorder` | 4 | Payment order table updates |
| `tep-event-topic` | 1 | TEP events |

---

## Topics by Module

### Deposits Module
- `deposits-event-topic` - Account creation, credits, debits, transfers, fund blocks

### Lending Module (Transact)
- **`modelbank-event-topic`** - Primary topic for loan events
- **`ms-eventstore-inbox-topic`** - Also receives loan events (mirrored)

### Party Module
- `ms-party-event-topic` - Party creation and updates
- `ms-party-inbox-topic` - Party inbox
- `ms-party-outbox-topic` - Party outbox
- `partyservice` - Party service events

### Holdings Module
- `ms-holdings-event-topic` - Holdings query events
- `error-holdings` - Holdings errors
- `external-holdings-event` - External holdings
- `reprocess-holdings` - Reprocessing

---

## Lending Event Types

When a loan is created, the following events are published to `modelbank-event-topic` and `ms-eventstore-inbox-topic`:

### Business Events
| Event Type | Description |
|------------|-------------|
| `lending.consumer-installment-loans.createLoan.loanCreated` | Loan created |
| `lending.consumer-installment-loans.issueBill.billIssued` | Bill issued for loan |
| `lending.consumer-installment-loans.makeDue.disburseBillMadeDue` | Disbursement bill made due |
| `lending.consumer-installment-loans.settleSettlement.settlementSettled` | Settlement completed |
| `lending.consumer-installment-loans.update.conditionUpdated` | Loan condition updated |

### Data Events (AA = Arrangement Architecture)
| Event Type | Description |
|------------|-------------|
| `AA_ARRANGEMENT_DATA_EVENT` | Arrangement master data |
| `AA_ARR_CUSTOMER_DATA_EVENT` | Customer linked to arrangement |
| `AA_ARR_ACCOUNT_DATA_EVENT` | Account linked to arrangement |
| `AA_ACCOUNT_DETAILS_DATA_EVENT` | Account details |
| `AA_ARR_TERM_AMOUNT_DATA_EVENT` | Term and amount data |
| `AA_ARR_STATEMENT_DATA_EVENT` | Statement configuration |
| `AA_ARR_PAYMENT_SCHEDULE_DATA_EVENT` | Payment schedule |
| `AA_BILL_DETAILS_DATA_EVENT` | Bill details |
| `AA_INTEREST_ACCRUALS_DATA_EVENT` | Interest accruals |
| `AA_ARR_INTEREST_DATA_EVENT` | Interest configuration |

### Related Events
| Event Type | Description |
|------------|-------------|
| `ACCOUNT_DATA_EVENT` | Account data change |
| `EB_CASHFLOW_DATA_EVENT` | Cash flow data |
| `EB_CONTRACT_BALANCES_DATA_EVENT` | Contract balances |
| `financialAccounting.createCashFlow.cashFlowCreated` | Cash flow created |
| `financialAccounting.updateAccountingJournalEntries.accountingJournalEntriesUpdated` | Journal entries |
| `paymentRequests.createOrder.requestInternalPayOut` | Internal payout request |

---

## Event Key Format

All events use a consistent key format:
```
ModelBank|{COMPANY_ID}|{ACTIVITY_ID}
```

Example: `ModelBank|GB0010001|AAACT251059P8XJK6T`

---

## Recommended Topics for Demo

For capturing comprehensive events during the modular banking demo:

```python
EVENT_TOPICS = [
    "deposits-event-topic",        # Deposits: accounts, transactions
    "modelbank-event-topic",       # Lending: loans, disbursements
    "ms-eventstore-inbox-topic",   # General event store (all events)
    "ms-party-event-topic",        # Party: customer events
]
```

---

*Scanned: 2026-02-04*
*Environment: modivju (202601-release)*
