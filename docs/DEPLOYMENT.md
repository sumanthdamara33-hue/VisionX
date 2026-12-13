# Deployment notes

## Local production-like server

1. Install Python and dependencies on the target Linux host.
2. Set `FLASK_SECRET_KEY` to a long random secret, `FLASK_DEBUG=0`, `COOKIE_SECURE=1`, and secure gateway test/production values through a secret manager.
3. Configure `PAYMENT_MODE=razorpay`; the demo simulator must not be enabled on a public host.
4. Run behind Nginx and HTTPS using Gunicorn, for example:

```sh
gunicorn --workers 3 --bind 127.0.0.1:8000 'app:app'
```

Use Nginx for TLS termination, static assets, request size/time limits, and proxy headers. Add systemd supervision, log rotation, backups, database migrations, monitoring, and a tested recovery process before real traffic.

## AWS starting point

`aws/cloudformation.yaml` provisions DynamoDB table skeletons for users, movies, theatres, shows, seats, bookings, and payments; an encrypted S3 bucket, SNS topic, and an EC2 IAM role/instance profile. Deploy it with CloudFormation and pass no static AWS access keys to the application. EC2 should use its instance profile. Restrict S3 access to the configured bucket and DynamoDB permissions to named tables.

The current Flask runtime uses SQLite SQL queries, not DynamoDB. The template is infrastructure groundwork only; a production DynamoDB migration needs a repository layer, transactional seat-hold/payment implementation, indexes, migration/backfill, load/concurrency tests, and an explicit cutover plan. Do not point the SQLite app at DynamoDB or assume creating these resources migrates data.

For production, put CloudFront in front of an HTTPS origin, use an ACM certificate and a domain, enforce least-privilege security groups, put the EC2 instance in private subnets behind an ALB, store secrets in Secrets Manager, and enable CloudWatch metrics/logs/alarms. The provided template does not create VPC, EC2 instances, CloudFront distributions, or a full deployment pipeline.

## Operational configuration

| Variable | Local default | Notes |
|---|---|---|
| `FLASK_SECRET_KEY` | development-only placeholder | Strong random secret required outside local development |
| `DATABASE_PATH` | `instance/movie_magic.sqlite` | Ensure persistent, backed-up storage for local/SQLite hosting |
| `PAYMENT_MODE` | `demo` | Set to `razorpay` for the provider sandbox |
| `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` | empty | Provider-issued keys; never expose secret to the browser |
| `AWS_REGION` | `ap-south-1` | AWS SDK region |
| `SNS_TOPIC_ARN` | empty | Optional; booking notifications are skipped if unset |
| `S3_BUCKET` | empty | Provisioned for future authorized poster/image uploads; upload workflow is not implemented |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | local sample values | Change before initializing a shared environment |

## Known gaps before a real production launch

- Implement and load-test a DynamoDB repository/transaction adapter; current data store is SQLite.
- Configure transactional email for password reset.
- Implement provider-backed refunds and administrator cancellation adjudication.
- Wire authorized image uploads to S3 and serve them through CloudFront.
- Add admin screens for theatre edits/deletion, customer/payment/cancellation management, and reports.
- Run an independent security review, accessibility review, and production-scale concurrency tests.
