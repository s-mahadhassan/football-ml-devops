#!/usr/bin/env bash
# Runs the monitoring playbook against the running containers, twice, to prove idempotency.
# Uses a containerised control node (ansible/Dockerfile). On EC2 you can also install Ansible
# directly:  sudo apt-get install -y ansible && ansible-galaxy collection install community.docker
#            cd ansible && ansible-playbook -i inventory.ini install_monitoring.yml
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p logs
docker build -q -t football-ansible:1.0.0 . >/dev/null
for run in 1 2; do
  echo "===== Ansible run $run ====="
  MSYS_NO_PATHCONV=1 docker run --rm \
    -v /var/run/docker.sock:/var/run/docker.sock \
    -v "$(pwd -W 2>/dev/null || pwd):/ansible" \
    -e ANSIBLE_CONFIG=/ansible/ansible.cfg \
    -e ANSIBLE_FORCE_COLOR=0 \
    football-ansible:1.0.0 | tee "logs/ansible-run-$run.log"
done
