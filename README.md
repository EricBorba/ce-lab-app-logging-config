# Lab M6.01 - Deploy Application with Logging Configuration

## Overview

This lab deploys a Python Flask web application configured with structured JSON logging that ships logs to AWS CloudWatch Logs via the CloudWatch Agent. The application uses `structlog` to emit machine-readable JSON entries on every request, making it straightforward to query and analyze logs in CloudWatch Logs Insights.

The stack covers three pieces: the application itself, the CloudWatch Agent running on the EC2 instance reading the log file, and IAM permissions allowing the agent to write to CloudWatch.

---

## Repository Structure

```
ce-lab-app-logging-config/
├── README.md
├── app/
│   ├── server.py
│   ├── config.py
│   └── requirements.txt
├── config/
│   ├── cloudwatch-agent-config.json
│   ├── log-group-config.txt
│   └── retention-policy.txt
├── examples/
│   ├── sample-logs.json
│   └── queries.txt
└── screenshots/
    ├── 01-log-group.png
    ├── 02-log-streams.png
    ├── 03-log-insights.png
    ├── 04-application-running.png
    ├── 05-iam-policy-creation.png
    ├── 06-traffic-generation.png
    ├── 07-cli-describe-log-groups.png
    ├── 08-cli-describe-log-streams.png
    ├── 09-cli-get-log-events.png
    ├── 10-insights-order-created.png
    ├── 11-insights-health-check.png
    ├── 12-insights-correlation-id-tracking.png
    ├── 13-insights-correlation-id-filter.png
    ├── 14-insights-event-count-by-type.png
    └── 15-retention-policy-configured.png
```

---

## Steps to Deploy and Configure

### Part 1 - Set up the application

```bash
mkdir -p ~/app
cd ~/app
source ~/venv/bin/activate
pip install flask structlog boto3
```

Place `server.py`, `config.py`, and `requirements.txt` inside `~/app/`. `config.py` centralizes the `structlog` and `logging` setup so `server.py` stays focused on route logic — it just calls `configure_logging()` at startup. The `log_file` path can be overridden as a parameter, which is useful if you want to point to a different location without editing the main file.

The app exposes three endpoints:

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Returns Hello World with a correlation ID |
| `/health` | GET | Health check |
| `/order` | POST | Simulates order creation |

Every handler logs a structured JSON entry to `/home/ubuntu/app/application.log` using `structlog`.

Start the application:

```bash
python3 server.py
```

### Part 2 - Create IAM policy for CloudWatch

```bash
cat > cloudwatch-logs-policy.json << 'EOF'
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents",
        "logs:DescribeLogStreams"
      ],
      "Resource": "arn:aws:logs:*:*:*"
    }
  ]
}
EOF

aws iam create-policy \
  --policy-name CloudWatchLogsPolicy \
  --policy-document file://cloudwatch-logs-policy.json

aws iam attach-role-policy \
  --role-name YourEC2Role \
  --policy-arn arn:aws:iam::YOUR-ACCOUNT-ID:policy/CloudWatchLogsPolicy
```

### Part 3 - Install and configure the CloudWatch Agent

```bash
wget https://s3.amazonaws.com/amazoncloudwatch-agent/ubuntu/amd64/latest/amazon-cloudwatch-agent.deb
sudo dpkg -i -E ./amazon-cloudwatch-agent.deb
```

Place `config/cloudwatch-agent-config.json` at `/opt/aws/amazon-cloudwatch-agent/etc/config.json`, then start the agent:

```bash
sudo /opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-ctl \
  -a fetch-config \
  -m ec2 \
  -s \
  -c file:/opt/aws/amazon-cloudwatch-agent/etc/config.json

sudo /opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-ctl -a status
```

### Part 4 - Generate traffic and verify logs

```bash
curl http://localhost:5000/
curl http://localhost:5000/health
curl -X POST http://localhost:5000/order \
  -H "Content-Type: application/json" \
  -d '{"amount": 99.99, "items": 3, "user_id": "user-123"}'

# Generate bulk traffic
for i in {1..50}; do curl http://localhost:5000/ & done
```

Verify from the CLI:

```bash
aws logs describe-log-groups
aws logs describe-log-streams --log-group-name /aws/application/api
aws logs get-log-events \
  --log-group-name /aws/application/api \
  --log-stream-name i-YOUR-INSTANCE-ID \
  --limit 10
```

### Part 5 - Query with Logs Insights

See `examples/queries.txt` for all queries tested. Key ones:

```
# All request_received events
fields @timestamp, @message
| filter @message like /request_received/
| sort @timestamp desc
| limit 20

# Count events by type
fields @message
| filter @message like /request_received/ or @message like /health_check/ or @message like /order_created/
| stats count(@message) by @message
```

### Part 6 - Set retention policy

```bash
aws logs put-retention-policy \
  --log-group-name /aws/application/api \
  --retention-in-days 30
```

---

## How to Verify Logs Are Working

1. Check the agent status: `amazon-cloudwatch-agent-ctl -a status` should return `running`.
2. Open the AWS Console → CloudWatch → Log groups → `/aws/application/api` and confirm log streams with recent events appear.
3. Run a Logs Insights query against the log group and confirm JSON fields like `event`, `correlation_id`, and `timestamp` are parsed correctly.

---

## Screenshots

| File | What it shows |
|------|---------------|
| `01-log-group.png` | CloudWatch log group `/aws/application/api` with 2 active log streams |
| `02-log-streams.png` | Log events inside a log stream showing structured JSON entries |
| `03-log-insights.png` | Logs Insights query returning `request_received` events (50 matched) |
| `04-application-running.png` | Flask server running with live structured JSON output in the terminal |
| `05-iam-policy-creation.png` | IAM policy `CloudWatchLogsPolicy` created via AWS CLI |
| `06-traffic-generation.png` | Curl loop generating 50 concurrent requests to the application |
| `07-cli-describe-log-groups.png` | AWS CLI output confirming the log group exists |
| `08-cli-describe-log-streams.png` | AWS CLI listing both log streams with timestamps |
| `09-cli-get-log-events.png` | AWS CLI pulling raw log events from the stream |
| `10-insights-order-created.png` | Logs Insights filtering `order_created` events (2 matched) |
| `11-insights-health-check.png` | Logs Insights filtering `health_check` events (1 matched) |
| `12-insights-correlation-id-tracking.png` | Tracking a single request end-to-end by its correlation ID |
| `13-insights-correlation-id-filter.png` | Filtering all events sharing a correlation ID (52 matched) |
| `14-insights-event-count-by-type.png` | Counting events grouped by message type (54 total) |
| `15-retention-policy-configured.png` | Log group with 30-day retention confirmed via CLI |

---

## Challenges Faced and Solutions

**Server logs were only printing to the terminal and never reaching CloudWatch**
The original `server.py` had `structlog` configured with `PrintLoggerFactory`, which writes output to stdout only. The CloudWatch Agent watches a file on disk, so anything that never gets written there is invisible to it. The fix was adding `logging.basicConfig` with a `filename` pointing to `/home/ubuntu/app/application.log` and switching `structlog` to use `LoggerFactory` backed by the standard library logger. Once that was in place the agent started picking up entries immediately.

**Agent not picking up logs after configuration**
The first time the agent was started it showed `running` status but no logs appeared in CloudWatch. The issue was that the log file path in the config had a typo. After correcting the path and restarting the agent with `fetch-config`, logs started flowing within about 30 seconds.

---

## Reflection Questions

**Why use structured logging instead of plain text?**
Plain text logs are fine to read one at a time but fall apart when you have thousands of entries across multiple services. Structured JSON makes it trivial to filter, aggregate, and correlate events with a query tool like Logs Insights without writing fragile regex patterns.

**What sensitive data should never be logged?**
Passwords, API keys, and full credit card numbers are the obvious ones. User emails and phone numbers also fall into this category since they're PII, and logging them can create compliance issues even if the system was not breached.

**How does correlation ID help debugging?**
When a single user action touches several services or spawns multiple log lines, a shared correlation ID lets you pull the entire trace in one query. Without it you are left manually stitching together timestamps, which is slow and error-prone under pressure.

**What retention period should you use?**
It depends on the compliance requirements for your industry, but 30 days is a reasonable default for application logs. Security and audit logs often need 90 days or more, while debug-level logs can usually be discarded after a week.

**How can you reduce CloudWatch Logs costs?**
The biggest levers are setting a sensible retention policy so old data is deleted automatically, filtering out DEBUG-level logs before they leave the instance, and using log sampling on very high-throughput endpoints where every single request does not need to be stored.
