# Ansible control node as a container (same tooling on Windows, macOS, Linux and EC2).
# Talks to the host Docker daemon through the mounted /var/run/docker.sock.
FROM python:3.12-slim
COPY --from=docker:27-cli /usr/local/bin/docker /usr/local/bin/docker
RUN pip install --no-cache-dir "ansible-core==2.18.*" \
 && ansible-galaxy collection install community.docker
WORKDIR /ansible
ENTRYPOINT ["ansible-playbook"]
CMD ["-i", "inventory.ini", "install_monitoring.yml"]
