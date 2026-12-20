# AWS EC2 deployment (Module 4) and Ansible on EC2 (Module 5)

Fill in every `<…>` value and add the screenshots after you deploy. They are the proof-of-work the rubric asks for.

## 1. Launch the instance (AWS Console → EC2 → Launch instance)
| Setting | Value |
|---|---|
| Name | `football-intelligence` |
| AMI | Ubuntu Server 24.04 LTS (x86_64) |
| Instance type | `t3.small` (2 vCPU, 2 GiB). `t2.micro` / `t3.micro` (free tier) also works: the setup script adds 2 GB of swap |
| Key pair | Create new → `football-key` (RSA, `.pem`). Download it and keep it private; never commit it |
| Storage | 20 GiB gp3 |
| Security group | `football-sg`, rules below |

### Security Group inbound rules (least privilege)
| Type | Port | Source | Why |
|---|---|---|---|
| SSH | 22 | **My IP** (`<your-ip>/32`) | Admin access only |
| HTTP | 80 | 0.0.0.0/0 | Angular UI and `/api` via nginx |
| HTTPS | 443 | 0.0.0.0/0 | Reserved for TLS |
| Custom TCP | 8080 | 0.0.0.0/0 | Direct PHP API (CORS demo). Remove it if not needed |

The ML service (5000) has **no** rule: it is reachable only inside the Docker network. Outbound: default (all).

## 2. Install Docker and start the stack
```bash
chmod 400 football-key.pem                       # Windows: use the key from PowerShell or WSL
ssh -i football-key.pem ubuntu@<EC2_PUBLIC_IP>
curl -fsSL https://raw.githubusercontent.com/s-mahadhassan/football-ml-devops/main/deploy/ec2-setup.sh | bash
```
[`deploy/ec2-setup.sh`](../deploy/ec2-setup.sh) installs Docker Engine, the Compose plugin and Ansible. It then clones the repo, writes `.env` (adds the public IP to `CORS_ORIGINS`) and runs `docker compose up -d --build`.

Verify it on the instance and from your laptop:
```bash
docker compose ps                                                     # 3 services, all (healthy)
curl http://<EC2_PUBLIC_IP>/api/health
BASE_URL=http://<EC2_PUBLIC_IP> API_URL=http://<EC2_PUBLIC_IP>:8080 bash e2e/api-e2e.sh   # from the repo on your laptop
```
Open `http://<EC2_PUBLIC_IP>/` in a browser. Register, run a prediction, and add a free agent to your shortlist.

## 3. Ansible on EC2
```bash
cd ~/football-ml-devops/ansible
ansible-playbook -i inventory.ini install_monitoring.yml | tee logs/ansible-ec2-run-1.log
ansible-playbook -i inventory.ini install_monitoring.yml | tee logs/ansible-ec2-run-2.log   # changed=0 means idempotent
```
If you see a Docker permission error, run `newgrp docker` (or log out and back in) first.

## 4. Automatic deployment from GitHub Actions (optional)
Add these repository secrets (Settings → Secrets and variables → Actions):
`EC2_HOST` = public IP/DNS, `EC2_USER` = `ubuntu`, `EC2_SSH_KEY` = full contents of `football-key.pem`.
On every push to `main`, `integration-e2e.yml` runs the E2E gate first. Only if it passes does `deploy-ec2` SSH in, pull, run `docker compose up -d --build`, and repeat the E2E suite against the public IP.
For SSH from GitHub, port 22 must accept GitHub's runners. Either allow 0.0.0.0/0 on port 22 with key-only auth, or deploy by hand and leave this job skipped.

## 5. Proof-of-work to record
| Item | Value / screenshot |
|---|---|
| Instance id / type / region | `<i-…>` / `t3.small` / `<region>` |
| Public IPv4 / DNS | `<…>` |
| Live URL | `http://<EC2_PUBLIC_IP>/` |
| Screenshot: instance summary | `docs/evidence/ec2-instance.png` |
| Screenshot: Security Group inbound rules | `docs/evidence/ec2-security-group.png` |
| Screenshot: live app in the browser (prediction + account) | `docs/evidence/ec2-live-app.png` |
| `docker compose ps` on EC2 | `docs/evidence/ec2-compose-ps.txt` |
| Ansible output on EC2 | `ansible/logs/ansible-ec2-run-*.log` |

Then fill in the EC2 column of Table III in `paper/main.tex`:
```bash
# on the EC2 instance
time docker compose up -d --wait                                     # cold start (after: docker compose down)
docker stats --no-stream
# from your laptop
for i in $(seq 40); do curl -s -o /dev/null -w '%{time_total}\n' -X POST http://<EC2_PUBLIC_IP>/api/predict \
  -H 'Content-Type: application/json' --data-binary @ml-service/test_payload.json; done | sort -n | sed -n 20p
```

**Cost:** stop the instance when you are not demonstrating it.
