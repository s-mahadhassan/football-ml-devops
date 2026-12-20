#!/usr/bin/env bash
# One-time EC2 bootstrap (Ubuntu 22.04/24.04): Docker Engine + Compose plugin, Ansible, app checkout.
#   ssh -i football-key.pem ubuntu@<EC2_PUBLIC_IP>
#   curl -fsSL https://raw.githubusercontent.com/s-mahadhassan/football-ml-devops/main/deploy/ec2-setup.sh | bash
# (or copy this file over with scp and run: bash ec2-setup.sh)
set -euo pipefail
REPO_URL="${REPO_URL:-https://github.com/s-mahadhassan/football-ml-devops.git}"
APP_DIR="${APP_DIR:-$HOME/football-ml-devops}"

echo "==> Installing Docker Engine + Compose plugin (official Docker apt repository)"
sudo apt-get update -y
sudo apt-get install -y ca-certificates curl git
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
sudo apt-get update -y
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker "$USER"
sudo systemctl enable --now docker

echo "==> Installing Ansible + community.docker collection"
sudo apt-get install -y ansible
ansible-galaxy collection install community.docker

echo "==> 2 GB swap (helps t2.micro/t3.small during image builds)"
if ! swapon --show | grep -q /swapfile; then
  sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

echo "==> Cloning the application"
[ -d "$APP_DIR/.git" ] || git clone "$REPO_URL" "$APP_DIR"
cd "$APP_DIR"
if [ ! -f .env ]; then
  cp .env.example .env
  PUBLIC_IP="$(curl -fsS --max-time 3 http://checkip.amazonaws.com || true)"
  [ -n "$PUBLIC_IP" ] && sed -i "s#^CORS_ORIGINS=.*#CORS_ORIGINS=http://$PUBLIC_IP,http://localhost:4200#" .env
fi

echo "==> Building and starting the stack"
sudo docker compose up -d --build --wait --wait-timeout 600
sudo docker compose ps
echo "Done. Open http://$(curl -fsS --max-time 3 http://checkip.amazonaws.com || echo '<EC2_PUBLIC_IP>')/"
echo "Log out and back in once so 'docker' works without sudo."
