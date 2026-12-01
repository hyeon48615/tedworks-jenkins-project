FROM jenkins-node-base:latest

RUN apt-get update \
  # Install system packages
  && apt-get install -y curl

# Configure agent startup
COPY entrypoint.sh /usr/local/bin/entrypoint.sh

RUN chmod +x /usr/local/bin/entrypoint.sh

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]