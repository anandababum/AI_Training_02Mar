#!/usr/bin/env python3
"""
Modular Banking Demo Flow with Event Capture - Complete API Coverage
=====================================================================

This script demonstrates ALL working APIs across all Temenos Modular Banking services
with full Azure Event Hub integration for event capture.

Services:
- Party Service: Create and query parties/customers
- Deposits Service: Current accounts, savings accounts, payments, fund blocks, overdrafts, term deposits
- Holdings Service: Account details, transactions, party arrangements
- Transact/Lending Service: Consumer loans, personal loans, loan details, schedules, customer arrangements

Environment: modivju (northeurope Azure) - 202601-release
Event Hub: modivju0561.servicebus.windows.net

Dependencies:
    pip install requests confluent-kafka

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
import threading
from collections import defaultdict

# Try to import Kafka consumer
try:
    from confluent_kafka import Consumer, KafkaError, KafkaException
    KAFKA_AVAILABLE = True
except ImportError:
    KAFKA_AVAILABLE = False
    print("WARNING: confluent-kafka not installed. Event capture will be disabled.")
    print("Install with: pip install confluent-kafka")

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

# --- Holdings Service: Queries ---
QUERY_TRANSACTIONS = True          # GET /holdings/accounts/{companyAccountId}/transactions

# Pre-existing test data (fallback if USE_EXISTING_ACCOUNTS=True)
EXISTING_PARTY_ID = "2603564376"
EXISTING_ACCOUNT_ID = "1013715196"
EXISTING_SECOND_ACCOUNT_ID = "1013715207"

# Event capture settings
CAPTURE_EVENTS = True and KAFKA_AVAILABLE
EVENT_CAPTURE_TIMEOUT = 10  # seconds to wait for events after each operation

OUTPUT_FILE = "demooutput_event.txt"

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

COMPANY_ID = "GB0010001"

# =============================================================================
# EVENT HUB CONFIGURATION (modivju0561)
# =============================================================================
EVENTHUB_NAMESPACE = "modivju0561.servicebus.windows.net"
EVENTHUB_CONNECTION_STRING = "Endpoint=sb://modivju0561.servicebus.windows.net/;SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=<REDACTED>"

# Event topics to monitor (verified working)
EVENT_TOPICS = [
    "deposits-event-topic",        # Deposits: accounts, transactions, fund blocks
    "modelbank-event-topic",       # Lending: loans, disbursements (PRIMARY for loans)
    "ms-eventstore-inbox-topic",   # General event store (mirrors all events)
    "ms-party-event-topic",        # Party: customer events
]

# Lending-specific event types to highlight
LENDING_EVENT_TYPES = [
    "lending.consumer-installment-loans.createLoan.loanCreated",
    "lending.consumer-installment-loans.issueBill.billIssued",
    "lending.consumer-installment-loans.makeDue.disburseBillMadeDue",
    "lending.consumer-installment-loans.settleSettlement.settlementSettled",
    "lending.consumer-installment-loans.update.conditionUpdated",
    "lending.personal-loans.createLoan.loanCreated",
    "lending.personal-loans.issueBill.billIssued",
    "lending.personal-loans.makeDue.disburseBillMadeDue",
    "lending.personal-loans.settleSettlement.settlementSettled",
    "AA_ARRANGEMENT_DATA_EVENT",
    "AA_ARR_CUSTOMER_DATA_EVENT",
    "AA_ARR_ACCOUNT_DATA_EVENT",
    "AA_ACCOUNT_DETAILS_DATA_EVENT",
    "AA_ARR_TERM_AMOUNT_DATA_EVENT",
    "AA_ARR_PAYMENT_SCHEDULE_DATA_EVENT",
    "AA_BILL_DETAILS_DATA_EVENT",
    "AA_INTEREST_ACCRUALS_DATA_EVENT",
    "AA_ARR_INTEREST_DATA_EVENT",
]

KAFKA_CONFIG = {
    'bootstrap.servers': f'{EVENTHUB_NAMESPACE}:9093',
    'security.protocol': 'SASL_SSL',
    'sasl.mechanism': 'PLAIN',
    'sasl.username': '$ConnectionString',
    'sasl.password': EVENTHUB_CONNECTION_STRING,
    'group.id': f'demoflow-consumer-{uuid.uuid4().hex[:8]}',
    'auto.offset.reset': 'latest',
    'enable.auto.commit': True,
    'session.timeout.ms': 30000,
}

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

# =============================================================================
# SAMPLE DATA
# =============================================================================
FALLBACK_PARTY_ID = "189993"
first_names = ["Alice", "Bob", "Charlie", "David", "Eve", "Fiona", "George",
               "Hannah", "Ian", "Julia", "John", "Sarah", "Michael", "Emma"]
last_names = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia",
              "Miller", "Davis", "Rodriguez", "Martinez"]

# =============================================================================
# EVENT CAPTURE CLASS
# =============================================================================

class EventCapture:
    """Handles Kafka event capture from Azure Event Hub"""

    def __init__(self, topics=None):
        self.topics = topics or EVENT_TOPICS
        self.consumer = None
        self.captured_events = []
        self.running = False
        self.capture_thread = None
        self.events_by_topic = defaultdict(list)

    def start(self):
        """Start event capture in background thread"""
        if not KAFKA_AVAILABLE:
            log_output("Event capture disabled - confluent-kafka not available")
            return

        try:
            self.consumer = Consumer(KAFKA_CONFIG)
            self.consumer.subscribe(self.topics)
            self.running = True
            self.capture_thread = threading.Thread(target=self._capture_loop, daemon=True)
            self.capture_thread.start()
            log_output(f"\n>>> Event capture started on topics: {', '.join(self.topics)}")
        except Exception as e:
            log_output(f"\n>>> Failed to start event capture: {str(e)}")
            self.consumer = None

    def _capture_loop(self):
        """Background loop to capture events"""
        while self.running and self.consumer:
            try:
                msg = self.consumer.poll(timeout=1.0)
                if msg is None:
                    continue
                if msg.error():
                    if msg.error().code() == KafkaError._PARTITION_EOF:
                        continue
                    else:
                        log_output(f"Event capture error: {msg.error()}")
                        continue

                # Parse and store event
                topic = msg.topic()
                try:
                    event_data = json.loads(msg.value().decode('utf-8'))
                except:
                    event_data = {"raw": msg.value().decode('utf-8', errors='replace')}

                event = {
                    "timestamp": datetime.now().isoformat(),
                    "topic": topic,
                    "partition": msg.partition(),
                    "offset": msg.offset(),
                    "key": msg.key().decode('utf-8') if msg.key() else None,
                    "data": event_data
                }

                self.captured_events.append(event)
                self.events_by_topic[topic].append(event)

            except Exception as e:
                if self.running:
                    log_output(f"Event capture exception: {str(e)}")

    def stop(self):
        """Stop event capture"""
        self.running = False
        if self.capture_thread:
            self.capture_thread.join(timeout=2.0)
        if self.consumer:
            self.consumer.close()
            self.consumer = None

    def wait_for_events(self, timeout=EVENT_CAPTURE_TIMEOUT):
        """Wait for events to arrive"""
        if not KAFKA_AVAILABLE or not self.running:
            return
        log_output(f"\n>>> Waiting {timeout}s for events...")
        time.sleep(timeout)

    def get_recent_events(self, since_count=None):
        """Get recently captured events"""
        if since_count is not None:
            return self.captured_events[since_count:]
        return self.captured_events

    def get_event_count(self):
        """Get total event count"""
        return len(self.captured_events)

    def print_event_summary(self):
        """Print summary of captured events"""
        log_output("\n" + "="*70)
        log_output("EVENT CAPTURE SUMMARY")
        log_output("="*70)

        if not self.captured_events:
            log_output("No events captured")
            return

        log_output(f"Total events captured: {len(self.captured_events)}")

        # Count lending vs other events
        lending_count = 0
        lending_by_type = {}
        deposit_count = 0
        party_count = 0
        for event in self.captured_events:
            event_type = event['data'].get('type', event['data'].get('eventType', 'unknown'))
            is_lending = any(lt in event_type for lt in ['lending.', 'AA_', 'LOAN', 'ARRANGEMENT'])
            is_party = 'party' in event_type.lower() or event['topic'] == 'ms-party-event-topic'
            if is_lending:
                lending_count += 1
                if event_type not in lending_by_type:
                    lending_by_type[event_type] = 0
                lending_by_type[event_type] += 1
            elif is_party:
                party_count += 1
            else:
                deposit_count += 1

        log_output(f"Party events: {party_count}")
        log_output(f"Deposit events: {deposit_count}")
        log_output(f"Lending events: {lending_count}")

        log_output("\nEvents by topic:")
        for topic, events in self.events_by_topic.items():
            topic_lending = sum(1 for e in events if any(lt in e['data'].get('type', e['data'].get('eventType', '')) for lt in ['lending.', 'AA_']))
            log_output(f"  - {topic}: {len(events)} events ({topic_lending} lending)")

        # Print lending event types
        if lending_by_type:
            log_output("\n*** LENDING EVENT TYPES ***")
            for event_type, count in sorted(lending_by_type.items()):
                log_output(f"  - {event_type}: {count}")

        log_output("\nRecent lending events (last 10):")
        lending_events = [e for e in self.captured_events if any(lt in e['data'].get('type', e['data'].get('eventType', '')) for lt in ['lending.', 'AA_'])]
        for event in lending_events[-10:]:
            event_type = event['data'].get('type', event['data'].get('eventType', 'unknown'))
            log_output(f"\n  [{event['timestamp']}] Topic: {event['topic']}")
            log_output(f"  Type: {event_type}")
            if event.get('key'):
                log_output(f"  Key: {event['key']}")
            data = event['data']
            if 'businesskey' in data:
                log_output(f"  Business Key: {data['businesskey']}")
            if 'entityname' in data:
                log_output(f"  Entity: {data['entityname']}")

    def print_events_for_operation(self, operation_name, event_start_count):
        """Print full event payloads captured during a specific operation"""
        new_events = self.captured_events[event_start_count:]
        if new_events:
            log_output(f"\n>>> Events captured during '{operation_name}': {len(new_events)} events")

            for i, event in enumerate(new_events, 1):
                event_type = event['data'].get('type', event['data'].get('eventType', 'unknown'))
                log_output(f"\n    --- Event {i}/{len(new_events)} ---")
                log_output(f"    Timestamp: {event['timestamp']}")
                log_output(f"    Topic: {event['topic']}")
                log_output(f"    Type: {event_type}")
                if event.get('key'):
                    log_output(f"    Key: {event['key']}")
                log_output(f"    Payload:\n{json.dumps(event['data'], indent=2)}")
        else:
            log_output(f"\n>>> No events captured during '{operation_name}'")

# Global event capture instance
event_capture = None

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
# PARTY SERVICE OPERATIONS (with event capture)
# =============================================================================

def create_party_with_events():
    """Create a new party/customer via Party Service"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output("# PARTY SERVICE: Create New Party/Customer")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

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

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events()
        event_capture.print_events_for_operation("Create Party", event_start)

    if response and not response.get("error"):
        party_id = response.get("id") or response.get("partyId") or response.get("customerId")
        if party_id:
            log_output(f"\n>>> Party created with ID: {party_id}")
            return {"party_id": party_id, "name": f"Demo{unique_id} {last_name}"}
    log_output(">>> Failed to create party")
    return None

def get_party_details_with_events(party_id):
    """Get party details via Party Service"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# PARTY SERVICE: Get Party Details ({party_id})")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    url = f"{GET_PARTY_API}/{party_id}"
    response = make_api_call(url, "GET", None, f"Get Party Details ({party_id})")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events(3)
        event_capture.print_events_for_operation("Get Party Details", event_start)

    return response

# =============================================================================
# DEPOSITS SERVICE: ACCOUNT LIFECYCLE (with event capture)
# =============================================================================

def create_current_account_with_events(party_id, account_name=None):
    """Create a current account via Deposits Service"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Create Current Account for Party {party_id}")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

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

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events()
        event_capture.print_events_for_operation("Create Current Account", event_start)

    if response and not response.get("error"):
        account_id = response.get("accountReference") or response.get("accountId")
        if account_id:
            log_output(f"\n>>> Current Account created: {account_id}")
            return {"account_id": account_id}
    return None

def create_savings_account_with_events(party_id, account_name=None):
    """Create a savings account via Deposits Service"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Create Savings Account for Party {party_id}")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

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

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events()
        event_capture.print_events_for_operation("Create Savings Account", event_start)

    if response and not response.get("error"):
        account_id = response.get("accountReference") or response.get("accountId")
        if account_id:
            log_output(f"\n>>> Savings Account created: {account_id}")
            return {"account_id": account_id}
    return None

def get_account_details_with_events(account_id):
    """Get account details via Deposits Service"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Get Account Details ({account_id})")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    url = f"{GET_ACCOUNT_API}/{account_id}"
    response = make_api_call(url, "GET", None, f"Get Account Details ({account_id})")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events(3)
        event_capture.print_events_for_operation("Get Account Details (Deposits)", event_start)

    return response

def get_account_details_holdings_with_events(account_id):
    """Get rich account details via Holdings Service"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# HOLDINGS SERVICE: Get Account Details ({account_id})")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    company_account_id = f"{COMPANY_ID}-{account_id}"
    url = f"{HOLDINGS_ACCOUNTS_API}/{company_account_id}/accountDetails?alternatekey=accountId&alternatename=ACCOUNT"
    response = make_api_call(url, "GET", None, f"Get Account Details - Holdings ({account_id})")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events(3)
        event_capture.print_events_for_operation("Get Account Details (Holdings)", event_start)

    return response

def get_account_balances_with_events(account_id):
    """Get account balances via Deposits Service"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Get Account Balances ({account_id})")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    url = f"{GET_ACCOUNT_API}/{account_id}/balances"
    response = make_api_call(url, "GET", None, f"Get Account Balances ({account_id})")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events(3)
        event_capture.print_events_for_operation("Get Account Balances", event_start)

    return response

def get_account_statement_with_events(account_id):
    """Get account statement via Deposits Service"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Get Account Statement ({account_id})")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    url = f"{GET_ACCOUNT_API}/{account_id}/statement"
    response = make_api_call(url, "GET", None, f"Get Account Statement ({account_id})")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events(3)
        event_capture.print_events_for_operation("Get Account Statement", event_start)

    return response

# =============================================================================
# DEPOSITS SERVICE: PAYMENT OPERATIONS (with event capture)
# =============================================================================

def credit_account_with_events(account_id, amount, description="Demo Credit Transaction"):
    """Credit (deposit) funds into an account"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Credit Account {account_id} with ${amount}")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    payload = {
        "paymentTransactionReference": f"CREDIT{uuid.uuid4().hex[:6].upper()}",
        "paymentValueDate": SYSTEM_DATE,
        "creditAccount": str(account_id),
        "creditCurrency": "USD",
        "paymentAmount": amount,
        "paymentDescription": description
    }

    response = make_api_call(CREDIT_ACCOUNT_API, "POST", payload, f"Credit Account ${amount}")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events()
        event_capture.print_events_for_operation("Credit Account", event_start)

    if response and not response.get("error"):
        log_output(f"\n>>> Account {account_id} credited with ${amount}")
    return response

def debit_account_with_events(account_id, amount, description="ATM Withdrawal"):
    """Debit (withdraw) funds from an account"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Debit Account {account_id} with ${amount}")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    payload = {
        "paymentTransactionReference": f"DEBIT{uuid.uuid4().hex[:6].upper()}",
        "paymentValueDate": SYSTEM_DATE,
        "debitAccount": str(account_id),
        "debitCurrency": "USD",
        "paymentAmount": amount,
        "paymentDescription": description
    }

    response = make_api_call(DEBIT_ACCOUNT_API, "POST", payload, f"Debit Account ${amount}")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events()
        event_capture.print_events_for_operation("Debit Account", event_start)

    if response and not response.get("error"):
        log_output(f"\n>>> Account {account_id} debited with ${amount}")
    return response

def internal_transfer_with_events(from_account, to_account, amount, description="Savings Transfer"):
    """Transfer funds between two accounts"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Internal Transfer ${amount} from {from_account} to {to_account}")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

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

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events()
        event_capture.print_events_for_operation("Internal Transfer", event_start)

    if response and not response.get("error"):
        log_output(f"\n>>> Transferred ${amount} from {from_account} to {to_account}")
    return response

def reserve_funds_with_events(account_id, amount, description="Reserved for pending transaction"):
    """Reserve/lock funds for a pending transaction"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Reserve ${amount} in Account {account_id}")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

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

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events()
        event_capture.print_events_for_operation("Reserve Funds", event_start)

    if response and not response.get("error"):
        log_output(f"\n>>> Reserved ${amount} in account {account_id}")
    return response

def fund_account_with_events(account_id, amount, narrative="Account funding"):
    """Fund an account via the funding endpoint"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Fund Account {account_id} with ${amount}")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    payload = {
        "accountId": str(account_id),
        "paymentTransactionReference": f"FUND{uuid.uuid4().hex[:6].upper()}",
        "effectiveDate": SYSTEM_DATE,
        "fundingAmount": str(amount),  # modivju requires string
        "currency": "USD",
        "narrative": narrative
    }

    response = make_api_call(FUNDING_ENDPOINT, "POST", payload, f"Fund Account ${amount}")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events()
        event_capture.print_events_for_operation("Fund Account", event_start)

    if response and not response.get("error"):
        log_output(f"\n>>> Account {account_id} funded with ${amount}")
    return response

# =============================================================================
# DEPOSITS SERVICE: FUND BLOCK OPERATIONS (with event capture)
# =============================================================================

def create_fund_block_with_events(account_id, amount):
    """Create a fund block on an account"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Create Fund Block ${amount} on Account {account_id}")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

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

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events()
        event_capture.print_events_for_operation("Create Fund Block", event_start)

    if response and not response.get("error"):
        log_output(f"\n>>> Fund block created: {block_ref}")
        return {"block_ref": block_ref}
    return None

def get_blocked_funds_with_events(account_id):
    """Get blocked funds for an account"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Get Blocked Funds for Account {account_id}")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    url = f"{GET_ACCOUNT_API}/{account_id}/blockedFunds"
    response = make_api_call(url, "GET", None, "Get Blocked Funds")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events(3)
        event_capture.print_events_for_operation("Get Blocked Funds", event_start)

    return response

def update_fund_block_with_events(account_id, block_ref, new_amount):
    """Update an existing fund block"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Update Fund Block {block_ref} to ${new_amount}")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    payload = {
        "accountId": str(account_id),
        "blockedAmount": new_amount,
        "endDate": "2025-05-14",
        "blockRemarks": "Increased block amount"
    }

    url = f"{FUND_BLOCKS_API}/{block_ref}"
    response = make_api_call(url, "PUT", payload, f"Update Fund Block to ${new_amount}")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events()
        event_capture.print_events_for_operation("Update Fund Block", event_start)

    if response and not response.get("error"):
        log_output(f"\n>>> Fund block {block_ref} updated to ${new_amount}")
    return response

def delete_fund_block_with_events(block_ref):
    """Delete a fund block"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Delete Fund Block {block_ref}")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    url = f"{FUND_BLOCKS_API}/{block_ref}"
    response = make_api_call(url, "DELETE", None, f"Delete Fund Block {block_ref}")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events()
        event_capture.print_events_for_operation("Delete Fund Block", event_start)

    if response and not response.get("error"):
        log_output(f"\n>>> Fund block {block_ref} deleted")
    return response

# =============================================================================
# DEPOSITS SERVICE: OVERDRAFT OPERATIONS (with event capture)
# =============================================================================

def create_overdraft_limit_with_events(account_id, limit_amount=8000):
    """Create overdraft limit for an account"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Create Overdraft Limit ${limit_amount} for Account {account_id}")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    payload = {
        "accountId": str(account_id),
        "overdraftLimitAmount": limit_amount,
        "overdraftAvailable": True,
        "effectiveDate": SYSTEM_DATE,
        "narrative": "Overdraft limit setup"
    }

    response = make_api_call(OVERDRAFT_LIMITS_API, "POST", payload, f"Create Overdraft Limit ${limit_amount}")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events()
        event_capture.print_events_for_operation("Create Overdraft Limit", event_start)

    if response and not response.get("error"):
        log_output(f"\n>>> Overdraft limit ${limit_amount} created for account {account_id}")
    return response

def change_overdraft_limit_with_events(account_id, new_limit_amount):
    """Change overdraft limit for an account"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Change Overdraft Limit to ${new_limit_amount}")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    payload = {
        "accountId": str(account_id),
        "overdraftLimitAmount": new_limit_amount,
        "overdraftAvailable": True,
        "effectiveDate": SYSTEM_DATE,
        "narrative": "Overdraft limit updated"
    }

    url = f"{GET_ACCOUNT_API}/{account_id}/overdraftLimits"
    response = make_api_call(url, "PUT", payload, f"Change Overdraft Limit to ${new_limit_amount}")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events()
        event_capture.print_events_for_operation("Change Overdraft Limit", event_start)

    if response and not response.get("error"):
        log_output(f"\n>>> Overdraft limit changed to ${new_limit_amount}")
    return response

def delete_overdraft_limit_with_events(account_id):
    """Delete overdraft limit from an account"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Delete Overdraft Limit for Account {account_id}")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    url = f"{GET_ACCOUNT_API}/{account_id}/overdraftLimits"
    payload = {"accountId": str(account_id)}
    response = make_api_call(url, "DELETE", payload, "Delete Overdraft Limit")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events()
        event_capture.print_events_for_operation("Delete Overdraft Limit", event_start)

    if response and not response.get("error"):
        log_output(f"\n>>> Overdraft limit deleted for account {account_id}")
    return response

# =============================================================================
# DEPOSITS SERVICE: TERM DEPOSIT OPERATIONS (with event capture)
# =============================================================================

def create_term_deposit_with_events(party_id, funding_account_id):
    """Create a term deposit"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Create Term Deposit for Party {party_id}")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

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

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events()
        event_capture.print_events_for_operation("Create Term Deposit", event_start)

    if response and not response.get("error"):
        td_id = response.get("accountReference") or response.get("termDepositId") or response.get("accountId")
        if td_id:
            log_output(f"\n>>> Term Deposit created: {td_id}")
            return {"td_id": td_id}
    return None

def get_td_details_with_events(td_id):
    """Get term deposit details"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Get Term Deposit Details ({td_id})")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    url = f"{GET_TD_API}/{td_id}"
    response = make_api_call(url, "GET", None, f"Get TD Details ({td_id})")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events(3)
        event_capture.print_events_for_operation("Get TD Details", event_start)

    return response

def get_td_details_holdings_with_events(td_id):
    """Get term deposit details via Holdings"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# HOLDINGS SERVICE: Get Term Deposit Details ({td_id})")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    company_td_id = f"{COMPANY_ID}-{td_id}"
    url = f"{HOLDINGS_ACCOUNTS_API}/{company_td_id}/accountDetails?alternatekey=accountId&alternatename=ACCOUNT"
    response = make_api_call(url, "GET", None, f"Get TD Details - Holdings ({td_id})")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events(3)
        event_capture.print_events_for_operation("Get TD Details (Holdings)", event_start)

    return response

def get_td_balance_with_events(td_id):
    """Get term deposit balance"""
    global event_capture
    event_start = event_capture.get_event_count() if event_capture else 0

    url = f"{GET_TD_API}/{td_id}/balances"
    response = make_api_call(url, "GET", None, f"Get TD Balance ({td_id})")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events(3)
        event_capture.print_events_for_operation("Get TD Balance", event_start)

    return response

def get_td_statement_with_events(td_id):
    """Get term deposit statement"""
    global event_capture
    event_start = event_capture.get_event_count() if event_capture else 0

    url = f"{GET_TD_API}/{td_id}/statement"
    response = make_api_call(url, "GET", None, f"Get TD Statement ({td_id})")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events(3)
        event_capture.print_events_for_operation("Get TD Statement", event_start)

    return response

def get_td_blocked_funds_with_events(td_id):
    """Get term deposit blocked funds"""
    global event_capture
    event_start = event_capture.get_event_count() if event_capture else 0

    url = f"{GET_TD_API}/{td_id}/blockedFunds"
    response = make_api_call(url, "GET", None, f"Get TD Blocked Funds ({td_id})")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events(3)
        event_capture.print_events_for_operation("Get TD Blocked Funds", event_start)

    return response

def get_party_deposits_with_events(party_id):
    """Get all deposits for a party"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Get Party Deposits for {party_id}")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    url = f"{DEPOSITS_BASE_URL}/holdings/parties/{party_id}/deposits"
    response = make_api_call(url, "GET", None, f"Get Party Deposits ({party_id})")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events(3)
        event_capture.print_events_for_operation("Get Party Deposits", event_start)

    return response

def get_td_transactions_with_events(td_id):
    """Get term deposit transactions via Holdings"""
    global event_capture
    event_start = event_capture.get_event_count() if event_capture else 0

    company_td_id = f"{COMPANY_ID}-{td_id}"
    url = f"{HOLDINGS_ACCOUNTS_API}/{company_td_id}/transactions"
    response = make_api_call(url, "GET", None, f"Get TD Transactions ({td_id})")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events(3)
        event_capture.print_events_for_operation("Get TD Transactions", event_start)

    return response

def get_td_party_relation_with_events(party_id):
    """Get TD accounts related to a party"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Get TD Party Relation for {party_id}")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    url = f"{DEPOSITS_BASE_URL}/holdings/parties/{party_id}/deposits/relation"
    response = make_api_call(url, "GET", None, f"Get TD Party Relation ({party_id})")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events(3)
        event_capture.print_events_for_operation("Get TD Party Relation", event_start)

    return response

def td_unblock_restriction_with_events(td_id):
    """Unblock a restriction on a term deposit"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# DEPOSITS SERVICE: Unblock Restriction on TD {td_id}")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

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
    response = make_api_call(url, "DELETE", payload, f"Unblock TD Restriction ({td_id})")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events()
        event_capture.print_events_for_operation("Unblock TD Restriction", event_start)

    return response

# =============================================================================
# TRANSACT/LENDING SERVICE OPERATIONS (with event capture)
# =============================================================================

def create_consumer_loan_with_events(party_id, settlement_account_id, amount=5000, term="1Y"):
    """Create a consumer loan with disbursement - captures ALL related events"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# TRANSACT/LENDING: Create Consumer Loan (KEY SCENARIO)")
    log_output(f"# Party: {party_id}, Amount: ${amount}, Term: {term}")
    log_output(f"# Disbursement Account: {settlement_account_id}")
    log_output(f"# This is a KEY scenario - capturing all loan + disbursement events")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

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

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events(15)
        event_capture.print_events_for_operation("Create Consumer Loan (with disbursement)", event_start)

    if response and not response.get("error"):
        loan_id = (response.get("id") or response.get("arrangementId") or
                   response.get("body", {}).get("arrangementActivity", {}).get("arrangementId") or
                   response.get("header", {}).get("aaaId"))
        if loan_id:
            log_output(f"\n>>> Consumer Loan created: {loan_id}")
            return {"loan_id": loan_id}
    return None

def create_personal_loan_with_events(party_id, settlement_account_id, amount=3000, term="1Y"):
    """Create a personal loan with disbursement - captures ALL related events"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# TRANSACT/LENDING: Create Personal Loan (KEY SCENARIO)")
    log_output(f"# Party: {party_id}, Amount: ${amount}, Term: {term}")
    log_output(f"# Disbursement Account: {settlement_account_id}")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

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

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events(15)
        event_capture.print_events_for_operation("Create Personal Loan (with disbursement)", event_start)

    if response and not response.get("error"):
        loan_id = (response.get("id") or response.get("arrangementId") or
                   response.get("body", {}).get("arrangementActivity", {}).get("arrangementId") or
                   response.get("header", {}).get("aaaId"))
        if loan_id:
            log_output(f"\n>>> Personal Loan created: {loan_id}")
            return {"loan_id": loan_id}
    return None

def get_loan_details_with_events(arrangement_id):
    """Get loan details via Transact/Lending v8"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# TRANSACT/LENDING: Get Loan Details ({arrangement_id})")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    url = f"{GET_LOAN_API}/{arrangement_id}"
    response = make_api_call(url, "GET", None, f"Get Loan Details ({arrangement_id})")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events(3)
        event_capture.print_events_for_operation("Get Loan Details", event_start)

    return response

def get_loan_schedules_with_events(arrangement_id):
    """Get loan payment schedules via Transact/Lending v8"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# TRANSACT/LENDING: Get Loan Schedules ({arrangement_id})")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    url = f"{GET_LOAN_API}/{arrangement_id}/schedules"
    response = make_api_call(url, "GET", None, f"Get Loan Schedules ({arrangement_id})")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events(3)
        event_capture.print_events_for_operation("Get Loan Schedules", event_start)

    return response

def get_customer_arrangements_with_events(customer_id):
    """Get all arrangements for a customer via Transact v7"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# TRANSACT/LENDING: Get Customer Arrangements ({customer_id})")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    url = f"{GET_CUSTOMER_ARR_API}/{customer_id}/arrangements"
    response = make_api_call(url, "GET", None, f"Get Customer Arrangements ({customer_id})")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events(3)
        event_capture.print_events_for_operation("Get Customer Arrangements", event_start)

    return response

# =============================================================================
# HOLDINGS SERVICE: QUERY OPERATIONS (with event capture)
# =============================================================================

def query_account_transactions_with_events(account_id):
    """Query account transactions via Holdings Service"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# HOLDINGS SERVICE: Query Transactions for Account {account_id}")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    holdings_account_id = f"{COMPANY_ID}-{account_id}"
    url = f"{HOLDINGS_ACCOUNTS_API}/{holdings_account_id}/transactions"

    response = make_api_call(url, "GET", None, "Query Account Transactions")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events(3)
        event_capture.print_events_for_operation("Query Transactions", event_start)

    if response and not response.get("error") and "items" in response:
        log_output(f"\n>>> Retrieved {len(response['items'])} transactions")
    return response

def query_party_arrangements_with_events(party_id):
    """Query all arrangements for a party via Holdings Service"""
    global event_capture
    log_output("\n" + "#"*70)
    log_output(f"# HOLDINGS SERVICE: Query Party Arrangements for {party_id}")
    log_output("#"*70)

    event_start = event_capture.get_event_count() if event_capture else 0

    url = f"{HOLDINGS_PARTIES_API}/{party_id}/arrangements"

    response = make_api_call(url, "GET", None, "Query Party Arrangements")

    if CAPTURE_EVENTS and event_capture:
        event_capture.wait_for_events(3)
        event_capture.print_events_for_operation("Query Party Arrangements", event_start)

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
    """Main demo flow - exercises ALL working APIs with event capture"""
    global event_capture

    # Initialize output file
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("=" * 80 + "\n")
        f.write("MODULAR BANKING DEMO FLOW WITH EVENT CAPTURE - COMPLETE API COVERAGE\n")
        f.write("Environment: modivju (northeurope Azure) - 202601-release\n")
        f.write("Event Hub: modivju0561.servicebus.windows.net\n")
        f.write(f"SYSTEM_DATE (T24 business): {SYSTEM_DATE}\n")
        f.write(f"Date used for all APIs: {SYSTEM_DATE}\n")
        f.write("=" * 80 + "\n\n")
        f.write(f"Execution Started: {datetime.now().isoformat()}\n")
        f.write(f"Company ID: {COMPANY_ID}\n")
        f.write("=" * 80 + "\n\n")

    log_output("=" * 80)
    log_output("STARTING MODULAR BANKING DEMO FLOW WITH EVENT CAPTURE - COMPLETE API COVERAGE")
    log_output(f"SYSTEM_DATE: {SYSTEM_DATE} (used for all APIs)")
    log_output(f"Kafka Available: {KAFKA_AVAILABLE}")
    log_output(f"Event Capture Enabled: {CAPTURE_EVENTS}")
    log_output("=" * 80)

    # Initialize event capture
    if CAPTURE_EVENTS:
        event_capture = EventCapture(EVENT_TOPICS)
        event_capture.start()
        time.sleep(2)  # Wait for consumer to connect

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

    try:
        # =====================================================================
        # STEP 1: Party Service - Create Party
        # =====================================================================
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
            result = create_party_with_events()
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
            get_party_details_with_events(party_id)
            time.sleep(1)

        # =====================================================================
        # STEP 2: Deposits Service - Create Current Account
        # =====================================================================
        if CREATE_CURRENT_ACCOUNT and party_id and not USE_EXISTING_ACCOUNTS:
            log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Create Current Account\n{'*'*80}")
            result = create_current_account_with_events(party_id, f"{party_name}'s Current Account")
            if result:
                account_id = result["account_id"]
            step += 1
            time.sleep(2)

        # =====================================================================
        # STEP 3: Deposits Service - Create Savings Account
        # =====================================================================
        if CREATE_SAVINGS_ACCOUNT and party_id and not USE_EXISTING_ACCOUNTS:
            log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Create Savings Account\n{'*'*80}")
            result = create_savings_account_with_events(party_id, f"{party_name}'s Savings Account")
            if result:
                savings_account_id = result["account_id"]
            step += 1
            time.sleep(2)

        # =====================================================================
        # STEP 4: Deposits Service - Fund Account (Credit)
        # =====================================================================
        if FUND_ACCOUNT and account_id:
            log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Fund Account (Credit)\n{'*'*80}")
            credit_account_with_events(account_id, 50000, "Initial Deposit")
            step += 1
            time.sleep(2)

        # =====================================================================
        # STEP 5: Deposits Service - Funding API
        # =====================================================================
        if FUNDING_API and account_id:
            log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Funding API\n{'*'*80}")
            fund_account_with_events(account_id, 15000, "Account funding")
            step += 1
            time.sleep(2)

        # =====================================================================
        # STEP 6: Deposits Service - Get Account Details
        # =====================================================================
        if GET_ACCOUNT_DETAILS and account_id:
            log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Get Account Details\n{'*'*80}")
            get_account_details_with_events(account_id)
            step += 1
            time.sleep(1)

        # =====================================================================
        # STEP 7: Holdings Service - Get Account Details (Rich)
        # =====================================================================
        if GET_ACCOUNT_DETAILS_HOLDINGS and account_id:
            log_output(f"\n\n{'*'*80}\n* STEP {step}: HOLDINGS SERVICE - Get Account Details\n{'*'*80}")
            get_account_details_holdings_with_events(account_id)
            step += 1
            time.sleep(1)

        # =====================================================================
        # STEP 8: Deposits Service - Get Account Balances
        # =====================================================================
        if GET_ACCOUNT_BALANCES and account_id:
            log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Get Account Balances\n{'*'*80}")
            get_account_balances_with_events(account_id)
            step += 1
            time.sleep(1)

        # =====================================================================
        # STEP 9: Deposits Service - Get Account Statement
        # =====================================================================
        if GET_STATEMENT and account_id:
            log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Get Account Statement\n{'*'*80}")
            get_account_statement_with_events(account_id)
            step += 1
            time.sleep(1)

        # =====================================================================
        # STEP 10: Create Second Account (for transfers)
        # =====================================================================
        if not USE_EXISTING_ACCOUNTS and party_id:
            log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Create Second Current Account\n{'*'*80}")
            result = create_current_account_with_events(party_id, f"{party_name}'s Second Account")
            if result:
                second_account_id = result["account_id"]
            step += 1
            time.sleep(2)

        # =====================================================================
        # STEP 11: Deposits Service - Payment Operations
        # =====================================================================
        if CREDIT_DEBIT and account_id:
            log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Payment Operations\n{'*'*80}")
            credit_account_with_events(account_id, 5000, "Salary Deposit")
            time.sleep(1)
            debit_account_with_events(account_id, 500, "ATM Withdrawal")
            time.sleep(1)
            credit_account_with_events(account_id, 1000, "Bonus Payment")
            step += 1
            time.sleep(2)

        # =====================================================================
        # STEP 12: Deposits Service - Internal Transfer
        # =====================================================================
        if INTERNAL_TRANSFER and account_id and second_account_id:
            log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Internal Transfer\n{'*'*80}")
            internal_transfer_with_events(account_id, second_account_id, 2000, "Savings Transfer")
            step += 1
            time.sleep(2)

        # =====================================================================
        # STEP 13: Deposits Service - Reserve Funds
        # =====================================================================
        if RESERVE_FUNDS and account_id:
            log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Reserve Funds\n{'*'*80}")
            reserve_funds_with_events(account_id, 500, "Reserved for pending transaction")
            step += 1
            time.sleep(2)

        # =====================================================================
        # STEP 14: Deposits Service - Fund Block Operations
        # =====================================================================
        if CREATE_FUND_BLOCK and account_id:
            log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Fund Block Operations\n{'*'*80}")
            block_result = create_fund_block_with_events(account_id, 5000)
            if block_result:
                fund_block_ref = block_result["block_ref"]
                time.sleep(2)
                if GET_BLOCKED_FUNDS:
                    get_blocked_funds_with_events(account_id)
                    time.sleep(2)
                if UPDATE_FUND_BLOCK and fund_block_ref:
                    update_fund_block_with_events(account_id, fund_block_ref, 7500)
                    time.sleep(2)
                if GET_BLOCKED_FUNDS:
                    get_blocked_funds_with_events(account_id)
                    time.sleep(2)
                if DELETE_FUND_BLOCK and fund_block_ref:
                    delete_fund_block_with_events(fund_block_ref)
            step += 1
            time.sleep(2)

        # =====================================================================
        # STEP 15: Deposits Service - Overdraft Operations
        # =====================================================================
        if CREATE_OVERDRAFT and account_id:
            log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Overdraft Operations\n{'*'*80}")
            create_overdraft_limit_with_events(account_id, 8000)
            time.sleep(2)
            if CHANGE_OVERDRAFT:
                change_overdraft_limit_with_events(account_id, 12000)
                time.sleep(2)
            if DELETE_OVERDRAFT:
                delete_overdraft_limit_with_events(account_id)
            step += 1
            time.sleep(2)

        # =====================================================================
        # STEP 16: Deposits Service - Term Deposit Operations
        # =====================================================================
        if CREATE_TERM_DEPOSIT and party_id and account_id:
            log_output(f"\n\n{'*'*80}\n* STEP {step}: DEPOSITS SERVICE - Term Deposit Operations\n{'*'*80}")
            td_result = create_term_deposit_with_events(party_id, account_id)
            if td_result:
                term_deposit_id = td_result["td_id"]
                time.sleep(2)

                if GET_TD_DETAILS:
                    get_td_details_with_events(term_deposit_id)
                    time.sleep(1)
                if GET_TD_DETAILS_HOLDINGS:
                    get_td_details_holdings_with_events(term_deposit_id)
                    time.sleep(1)
                if GET_TD_BALANCE:
                    get_td_balance_with_events(term_deposit_id)
                    time.sleep(1)
                if GET_TD_STATEMENT:
                    get_td_statement_with_events(term_deposit_id)
                    time.sleep(1)
                if GET_TD_BLOCKED_FUNDS:
                    get_td_blocked_funds_with_events(term_deposit_id)
                    time.sleep(1)
                if GET_TD_TRANSACTIONS:
                    get_td_transactions_with_events(term_deposit_id)
                    time.sleep(1)
                if GET_PARTY_DEPOSITS:
                    get_party_deposits_with_events(party_id)
                    time.sleep(1)
                if GET_TD_PARTY_RELATION:
                    get_td_party_relation_with_events(party_id)
                    time.sleep(1)
                if TD_UNBLOCK_RESTRICTION:
                    td_unblock_restriction_with_events(term_deposit_id)
            step += 1
            time.sleep(2)

        # =====================================================================
        # STEP 17: Transact/Lending - Create Consumer Loan
        # =====================================================================
        if CREATE_CONSUMER_LOAN and party_id and account_id:
            log_output(f"\n\n{'*'*80}\n* STEP {step}: TRANSACT/LENDING - Create Consumer Loan (KEY SCENARIO)\n{'*'*80}")
            log_output(f"Settlement: deposits|{COMPANY_ID}|{account_id}")
            result = create_consumer_loan_with_events(party_id, account_id, 5000, "1Y")
            if result:
                consumer_loan_id = result["loan_id"]
            step += 1
            time.sleep(3)

        # =====================================================================
        # STEP 18: Transact/Lending - Create Personal Loan
        # =====================================================================
        if CREATE_PERSONAL_LOAN and party_id and account_id:
            log_output(f"\n\n{'*'*80}\n* STEP {step}: TRANSACT/LENDING - Create Personal Loan (KEY SCENARIO)\n{'*'*80}")
            log_output(f"Settlement: deposits|{COMPANY_ID}|{account_id}")
            result = create_personal_loan_with_events(party_id, account_id, 3000, "1Y")
            if result:
                personal_loan_id = result["loan_id"]
            step += 1
            time.sleep(3)

        # =====================================================================
        # STEP 19: Transact/Lending - Query Loan Details & Schedules
        # =====================================================================
        if (GET_LOAN_DETAILS or GET_LOAN_SCHEDULES) and consumer_loan_id:
            log_output(f"\n\n{'*'*80}\n* STEP {step}: TRANSACT/LENDING - Query Loan Details\n{'*'*80}")
            if GET_LOAN_DETAILS:
                get_loan_details_with_events(consumer_loan_id)
                time.sleep(1)
            if GET_LOAN_SCHEDULES:
                get_loan_schedules_with_events(consumer_loan_id)
                time.sleep(1)
            if personal_loan_id:
                if GET_LOAN_DETAILS:
                    get_loan_details_with_events(personal_loan_id)
                    time.sleep(1)
                if GET_LOAN_SCHEDULES:
                    get_loan_schedules_with_events(personal_loan_id)
            step += 1
            time.sleep(2)

        # =====================================================================
        # STEP 20: Holdings Service - Query Transactions
        # =====================================================================
        if QUERY_TRANSACTIONS and account_id:
            log_output(f"\n\n{'*'*80}\n* STEP {step}: HOLDINGS SERVICE - Query Transactions\n{'*'*80}")
            query_account_transactions_with_events(account_id)
            step += 1
            time.sleep(2)

        # =====================================================================
        # STEP 21: Holdings Service - Query Party Arrangements
        # =====================================================================
        if GET_PARTY_ARRANGEMENTS and party_id:
            log_output(f"\n\n{'*'*80}\n* STEP {step}: HOLDINGS SERVICE - Query Party Arrangements\n{'*'*80}")
            query_party_arrangements_with_events(party_id)
            step += 1
            time.sleep(1)

        # =====================================================================
        # STEP 22: Transact/Lending - Query Customer Arrangements
        # =====================================================================
        if GET_CUSTOMER_ARRANGEMENTS and party_id:
            log_output(f"\n\n{'*'*80}\n* STEP {step}: TRANSACT/LENDING - Query Customer Arrangements\n{'*'*80}")
            get_customer_arrangements_with_events(party_id)
            step += 1

    finally:
        # Print event summary and cleanup
        if event_capture:
            log_output("\n\n")
            event_capture.print_event_summary()
            event_capture.stop()

    # =========================================================================
    # FINAL SUMMARY
    # =========================================================================
    log_output("\n\n" + "=" * 80)
    log_output("DEMO FLOW WITH EVENTS COMPLETED - ALL WORKING APIS EXERCISED")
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

    log_output("\n--- EVENT CAPTURE RESULTS ---")
    if event_capture:
        log_output(f"Total Events Captured: {event_capture.get_event_count()}")
        log_output(f"Topics Monitored: {', '.join(EVENT_TOPICS)}")
    else:
        log_output("Event capture was disabled or unavailable")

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
