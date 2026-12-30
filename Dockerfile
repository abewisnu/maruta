FROM alpine:3.20
RUN apk add --no-cache openssh-client sshpass ca-certificates haproxy
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
COPY tunnels.txt /config/tunnels.txt
ENTRYPOINT ["/entrypoint.sh"]
