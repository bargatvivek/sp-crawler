#!/usr/bin/env sh
set -eu

REPLICATION_FACTOR="${KAFKA_REPLICATION_FACTOR:-1}"

# Main indexing queue (all ingestion paths).
kafka-topics.sh --bootstrap-server "$KAFKA_BOOTSTRAP_SERVERS" --create --if-not-exists \
  --topic sp.documents.crawl --partitions 12 --replication-factor "$REPLICATION_FACTOR" \
  --config retention.ms=$((7 * 24 * 60 * 60 * 1000))

# Deletion events.
kafka-topics.sh --bootstrap-server "$KAFKA_BOOTSTRAP_SERVERS" --create --if-not-exists \
  --topic sp.documents.deletes --partitions 6 --replication-factor "$REPLICATION_FACTOR" \
  --config retention.ms=$((3 * 24 * 60 * 60 * 1000))

# Dead-letter queue.
kafka-topics.sh --bootstrap-server "$KAFKA_BOOTSTRAP_SERVERS" --create --if-not-exists \
  --topic sp.documents.dlq --partitions 3 --replication-factor "$REPLICATION_FACTOR" \
  --config retention.ms=$((30 * 24 * 60 * 60 * 1000))

# Raw webhook notifications.
kafka-topics.sh --bootstrap-server "$KAFKA_BOOTSTRAP_SERVERS" --create --if-not-exists \
  --topic sp.documents.notifications --partitions 6 --replication-factor "$REPLICATION_FACTOR" \
  --config retention.ms=$((24 * 60 * 60 * 1000))
