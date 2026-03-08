# Rental Management Agent Spec

## Purpose
Build an OpenClaw-first rental operations agent that can coordinate repair and maintenance work end-to-end.

## Business Goals
1. Handle tenant maintenance requests quickly.
2. Prefer default handyman for simple work.
3. Escalate to licensed contractors when risk/complexity is high.
4. Coordinate scheduling between tenant and service provider.
5. Run recurring maintenance for HVAC and water heater.
6. Source alternatives on Yelp when default provider is not suitable/available.
7. Run continuously on EC2 and be deployable from GitHub.

## Operating Model
1. OpenClaw acts as the conversation coordinator.
2. This repo provides backend tools/APIs/data for OpenClaw.
3. Messaging transport (Twilio SMS) feeds inbound messages to this service.
4. Service returns/sends outbound responses to tenant and vendor.

## Core Actors
1. Tenant: reports issue, provides availability, receives updates.
2. Vendor: handyman, HVAC tech, water-heater tech, or licensed contractor.
3. Owner: override/control path for exceptions.
4. OpenClaw coordinator: drives the turn-by-turn decision flow.

## Decision Policy
1. Default route to handyman for low-risk general tasks.
2. Route to licensed contractor for high-risk/complex categories.
3. HVAC issues route to preferred HVAC vendor.
4. Water heater issues route to preferred water heater vendor.
5. If no qualified preferred vendor can take work, trigger Yelp fallback.
6. Track decision reason on every triage result.

## Workflow Requirements
1. Inbound message intake
- Accept tenant/vendor turns from API or Twilio webhook.
- Map sender contact to actor type.
- Require tenant verification for Twilio inbound before ticket creation.

2. Triage
- Classify category and urgency.
- Determine licensed-contractor requirement.

3. Routing
- Assign preferred vendor when possible.
- Trigger Yelp search when escalation/fallback required.

4. Scheduling
- Propose slots from tenant preferences.
- Vendor confirms a slot.
- Mark ticket scheduled and notify both sides.

5. Recurring maintenance
- Produce due tasks for HVAC and water heater.
- Start outreach workflow for due tasks.

## Current Implementation Status
Implemented:
1. OpenClaw-first conversation endpoint: `POST /openclaw/inbound`
2. Twilio SMS inbound webhook: `POST /webhooks/twilio/sms`
3. Triage, routing, scheduling confirmation flow
4. Yelp fallback placeholder integration
5. Tenant identity registry with verification gating for Twilio senders
6. Admin endpoints for tenant registration and verification
7. SQLite persistence for tickets/vendors/tenants
8. Outbound messaging abstraction (`console` and Twilio sender)
9. Automated tests for routing and turn flow

Pending:
1. Real Yelp Fusion lookup with ranking and persistence
2. Owner override actions in conversation channel
3. Production-grade retries, observability, and SLA alerts

## Non-Functional Requirements
1. Availability: long-running service on EC2 (24/7).
2. Auditability: persist triage/routing reason and scheduling state.
3. Security: secrets via env/SSM/Secrets Manager, HTTPS in production.
4. Reliability: idempotent webhook handling and retry strategy.

## Deployment Requirements
1. Run on EC2 via Docker Compose.
2. Support OpenClaw local mode and remote mode.
3. Configure Twilio webhook endpoint for live SMS.
4. Use GitHub as source of truth for all code/config/docs.

## Acceptance Criteria (MVP)
1. Tenant message creates/updates ticket.
2. Agent routes simple issue to default handyman.
3. Agent escalates risky issue and returns Yelp fallback suggestions.
4. Vendor can confirm slot by message and ticket moves to `scheduled`.
5. HVAC/water heater due tasks are generated.
6. End-to-end tests pass locally.
