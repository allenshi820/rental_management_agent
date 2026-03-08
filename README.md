# Rental Management Agent

OpenClaw-first rental operations backend for tenant repair handling, vendor routing, scheduling coordination, and recurring maintenance.

## What This Repo Is
This repo is the application/service layer that runs 24/7 on EC2.

1. It receives inbound messages (API or Twilio webhook).
2. It runs OpenClaw orchestration over your business tools.
3. It stores ticket/vendor/scheduling state.
4. It sends outbound messages (console or Twilio SMS).

OpenClaw is the coordinator runtime. This repo is the tool and data backend OpenClaw uses.

## Current Status
Implemented:
1. OpenClaw-first turn loop (`/openclaw/inbound`)
2. Twilio SMS webhook connector (`/webhooks/twilio/sms`)
3. Triage for handyman vs licensed contractor
4. Preferred vendor routing (handyman/HVAC/water heater)
5. Yelp fallback trigger when preferred routing is not suitable
6. Scheduling proposal + vendor confirmation -> ticket scheduled
7. HVAC/water-heater maintenance due task generation
8. Tenant identity registry with verification gate for Twilio senders
9. Admin APIs to register/list/verify tenants
10. Automated tests (`12 passed`)

Pending:
1. Real Yelp Fusion API integration (current implementation is a placeholder)
2. Owner override actions through conversation channel

## Architecture
Key modules:
1. [app/main.py](app/main.py): API and webhook entry points.
2. [app/services/openclaw_runtime.py](app/services/openclaw_runtime.py): OpenClaw runtime adapter.
3. [app/services/openclaw_coordinator.py](app/services/openclaw_coordinator.py): turn orchestration.
4. [app/services/channel_adapter.py](app/services/channel_adapter.py): channel payload -> canonical inbound message.
5. [app/services/db.py](app/services/db.py): SQLite persistence.
6. [app/integrations/messaging.py](app/integrations/messaging.py): outbound delivery (console/Twilio).
7. [app/integrations/yelp_client.py](app/integrations/yelp_client.py): Yelp lookup adapter.
8. [app/agents/triage.py](app/agents/triage.py): issue risk/complexity decision.
9. [app/agents/router.py](app/agents/router.py): provider assignment and Yelp fallback.
10. [app/agents/scheduler.py](app/agents/scheduler.py): proposed slots generation.
11. [app/agents/maintenance.py](app/agents/maintenance.py): recurring task generation.

## End-to-End Flow
1. Tenant sends message.
2. Channel adapter maps sender and message into `InboundMessage`.
3. OpenClaw turn executes:
- verify tenant identity for Twilio sender,
- create/load ticket,
- triage,
- route vendor or trigger Yelp fallback,
- propose schedule slots.
4. Outbound messages are generated for tenant/vendor.
5. Messaging service delivers outbound responses.
6. Vendor confirmation message sets `scheduled_slot` and ticket status becomes `scheduled`.

## API Endpoints
1. `GET /health`
- service health check.

2. `POST /openclaw/inbound`
- canonical turn API for tenant/vendor/owner messages.

3. `POST /webhooks/twilio/sms`
- Twilio inbound webhook endpoint (`From`, `Body`, optional `ProfileName`).

4. `GET /admin/tenants`
- list tenant registry records (`?verified=true|false` optional).

5. `POST /admin/tenants/register`
- register or update tenant identity record.

6. `POST /admin/tenants/{tenant_id}/verify`
- mark tenant as verified.

7. `POST /tickets`
- legacy debug endpoint to create ticket directly.

8. `POST /tickets/{ticket_id}/triage-route`
- legacy debug endpoint for direct triage/routing.

9. `GET /tickets/{ticket_id}`
- get ticket state.

10. `GET /maintenance/due`
- list generated maintenance tasks.

## Local Setup
```bash
cd /Users/AllenShi/Code/rental_management_agent
./scripts/bootstrap_local.sh
source .venv/bin/activate
uvicorn app.main:app --reload
```

In another terminal:
```bash
cd /Users/AllenShi/Code/rental_management_agent
source .venv/bin/activate
pytest
```

## Local Demo (OpenClaw-First)
1. Tenant turn:
```bash
curl -X POST http://127.0.0.1:8000/openclaw/inbound \
  -H 'Content-Type: application/json' \
  -d '{
    "actor_type":"tenant",
    "actor_name":"Alice",
    "actor_contact":"alice@example.com",
    "message":"Kitchen cabinet hinge is loose",
    "preferred_time_windows":["Tue 10:00-12:00","Wed 14:00-16:00"]
  }'
```

2. Vendor confirmation turn:
```bash
curl -X POST http://127.0.0.1:8000/openclaw/inbound \
  -H 'Content-Type: application/json' \
  -d '{
    "actor_type":"vendor",
    "actor_contact":"vendor-1@local",
    "ticket_id":1,
    "message":"I can do Tue 10:00-12:00"
  }'
```

3. Verify state:
```bash
curl http://127.0.0.1:8000/tickets/1
```

## Twilio Setup
Use Twilio as SMS transport (selected channel).

### Environment Variables
Copy `.env.example` to `.env` and set:

1. Core:
- `APP_ENV`
- `API_HOST`
- `API_PORT`
- `DB_PATH`
- `OPENCLAW_MODE` (`local` or `remote`)
- `OPENCLAW_BASE_URL`

2. Messaging:
- `MESSAGING_PROVIDER=twilio` (or `console` for local testing)
- `TWILIO_ACCOUNT_SID`
- `TWILIO_AUTH_TOKEN`
- `TWILIO_FROM_NUMBER`
- `OWNER_ALERT_CONTACT` (optional owner notification destination)

3. Other:
- `YELP_API_KEY`

### Webhook URL
Set Twilio Messaging webhook to:
`https://<your-domain>/webhooks/twilio/sms`

### Webhook Local Simulation
```bash
curl -X POST http://127.0.0.1:8000/webhooks/twilio/sms \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'From=+15551112222' \
  --data-urlencode 'Body=Kitchen cabinet hinge is loose'
```

### Step 3 Verification Demo
1. Unverified sender should be blocked:
```bash
curl -X POST http://127.0.0.1:8000/webhooks/twilio/sms \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'From=+15553334444' \
  --data-urlencode 'Body=My faucet is leaking'
```
Expected: no ticket created, sender receives verification-required message.

2. List pending tenants:
```bash
curl 'http://127.0.0.1:8000/admin/tenants?verified=false'
```

3. Verify tenant by ID (replace `1`):
```bash
curl -X POST http://127.0.0.1:8000/admin/tenants/1/verify
```

4. Resend same webhook message; ticket flow should now proceed.

## EC2 Deployment
See [infra/ec2/README.md](infra/ec2/README.md).

High-level:
1. Provision EC2 (Ubuntu 22.04).
2. Install Docker and compose plugin.
3. Clone repo and configure `.env`.
4. Run `docker compose up -d --build`.
5. Point Twilio webhook to EC2 domain endpoint.

## GitHub Push
If repository is not initialized yet:
```bash
git init
git add .
git commit -m "feat: openclaw-first rental management agent MVP"
git branch -M main
git remote add origin <your-github-repo-url>
git push -u origin main
```

## Design Decisions
1. OpenClaw-first orchestration to keep business conversation logic centralized.
2. Repo-as-tools approach so integrations/storage are versioned and testable.
3. Channel adapter abstraction so SMS/email/web can share same coordinator.
4. Messaging abstraction so provider can be swapped without rewriting orchestration.

## Known Limitations
1. Identity is registry-gated for Twilio but still contact-based; no MFA/KYC layer yet.
2. Yelp integration is currently placeholder behavior.
3. Owner override path is minimal.
4. No production auth/rate-limiting yet.

See [AGENT.md](AGENT.md) for product specification and acceptance criteria.
