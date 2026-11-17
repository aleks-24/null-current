#!/bin/sh
set -eu
install -d -m 755 /run/sshd
chown node:node /workspace
exec /usr/sbin/sshd -D -e -f /etc/ssh/sshd_config
