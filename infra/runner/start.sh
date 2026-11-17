#!/bin/sh
set -eu
install -d -m 755 /run/sshd
install -o root -g root -m 644 /run/secrets/runner_authorized_keys /run/sshd/authorized_keys
chown node:node /workspace
exec /usr/sbin/sshd -D -e -f /etc/ssh/sshd_config
