#!/usr/bin/env bash
# Tag the locally built semantic-version images as :latest as well (e.g. 1.0.0 -> latest).
#   docker compose build && bash scripts/tag-latest.sh
set -euo pipefail
PREFIX="${IMAGE_PREFIX:-smahadhassan}"
TAG="${IMAGE_TAG:-1.0.0}"
for img in football-ml-service football-backend-php football-frontend; do
  docker tag "$PREFIX/$img:$TAG" "$PREFIX/$img:latest"
  echo "tagged $PREFIX/$img:$TAG -> latest"
done
docker images "$PREFIX/football-*"
