FROM ghcr.io/paperclipai/paperclip:2026.1106.0@sha256:d6584f05cf57a4b26c117eb083725f18c1fe69ddafa7d16c9f8cce83f6fa17da
USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends openssh-server \
    && rm -rf /var/lib/apt/lists/* \
    && groupmod -g 10001 node \
    && usermod -u 10001 -g 10001 -d /workspace -p '*' node
COPY sshd_config /etc/ssh/sshd_config
COPY start.sh /usr/local/bin/start-runner
RUN chmod 755 /usr/local/bin/start-runner
RUN apt-get update \
    && apt-get install -y --no-install-recommends chromium fonts-liberation \
    && rm -rf /var/lib/apt/lists/* \
    && npm install --prefix /opt/agent-browser --omit=dev --ignore-scripts --no-audit --no-fund playwright-core@1.64.1 \
    && npm cache clean --force
COPY browser/ /opt/agent-browser/
ENV HOME=/workspace HTTP_PROXY=http://agent-egress:3128 HTTPS_PROXY=http://agent-egress:3128 NO_PROXY=localhost,127.0.0.1,::1,paperclip
WORKDIR /workspace
ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/start-runner"]
