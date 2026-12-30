FROM alpine:3.23
RUN apk upgrade --no-cache \
    && apk add --no-cache openssh-client sshpass ca-certificates haproxy \
    && adduser -D -H -s /sbin/nologin maruta \
    && mkdir -p /data/known_hosts /config \
    && chown -R maruta:maruta /data
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
# tunnels.txt is mounted at runtime (read-only /config), not baked into the image:
# real credentials stay out of the build context and are never in a git repo.
COPY tunnels.example.txt /config/tunnels.example.txt
USER maruta
ENTRYPOINT ["/entrypoint.sh"]
