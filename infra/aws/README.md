# AWS demo host

One EC2 instance that runs `docker compose up`. Good enough for a demo, not for production.

```
cd infra/aws
terraform init
terraform apply -var key_name=my-key -var admin_cidr=$(curl -s ifconfig.me)/32
```

Notes:
- The repo is private, so `git clone` in `user_data.sh` needs a public mirror or a deploy key.
- Only `admin_cidr` can reach ssh and the dashboard. The API is not exposed.
- `terraform destroy` when done; a t3.medium costs money while it runs.
- Not yet applied against a real account.
