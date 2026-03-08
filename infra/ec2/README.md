# EC2 Deployment Guide (OpenClaw + Rental Agent)

## When to switch to EC2
Move to EC2 after local checks pass:
1. API starts and `/health` returns `ok`
2. `pytest` passes
3. You can run `/openclaw/inbound` tenant -> vendor confirmation flow locally

## 1) Create EC2 host
- Ubuntu 22.04 LTS
- Security group: allow SSH (22), app port (8000) as needed
- Attach IAM role for SSM/CloudWatch/Secrets access

## 2) Install runtime dependencies on EC2
```bash
sudo apt-get update
sudo apt-get install -y git docker.io docker-compose-plugin
sudo usermod -aG docker $USER
newgrp docker
```

## 3) Pull repo and configure env
```bash
git clone <your-repo-url>
cd rental_management_agent
cp .env.example .env
```

Set `.env` values:
- `OPENCLAW_MODE=remote` when your OpenClaw runtime endpoint is ready
- `OPENCLAW_BASE_URL=<openclaw-endpoint>`
- `YELP_API_KEY=<api-key>`
- `MESSAGING_PROVIDER=twilio`
- `TWILIO_ACCOUNT_SID=<sid>`
- `TWILIO_AUTH_TOKEN=<token>`
- `TWILIO_FROM_NUMBER=<twilio-number>`
- `OWNER_ALERT_CONTACT=<owner-phone-or-email>` (optional)

## 4) Start services
```bash
docker compose up -d --build
```

## 5) Verify
```bash
curl http://localhost:8000/health
curl -X POST http://localhost:8000/openclaw/inbound \
  -H 'Content-Type: application/json' \
  -d '{
    "actor_type":"tenant",
    "actor_name":"Demo Tenant",
    "actor_contact":"demo-tenant@example.com",
    "message":"The bathroom sink leak is getting worse",
    "preferred_time_windows":["Tue 10:00-12:00"]
  }'
```

## 6) Production hardening (next)
- Put behind Nginx/ALB + TLS
- Add CloudWatch agent and log shipping
- Use AWS Secrets Manager or SSM Parameter Store
- Add process restart policies and alerts
