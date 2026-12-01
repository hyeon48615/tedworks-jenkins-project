#!/bin/bash
set -e

cd "$(dirname "$0")"

echo "[77] 젠킨스 컨트롤러 실행"
docker compose -f ./jenkins-controller/docker-compose.yml up -d --build

echo "[77] 베이스 이미지 빌드"
docker compose -f ./node-base/docker-compose.yml build

for agent in ./jenkins-node*/; do
  echo "[77] $agent 실행"
  docker compose -f "${agent}docker-compose.yml" up -d --build
done

echo "[24] 베이스 이미지 빌드 및 에이전트 실행"
docker --context remote-server compose -f ./node-base/docker-compose.yml build
docker --context remote-server compose -f ./jenkins-node-ssh/docker-compose.yml up -d --build

echo "모든 컨테이너가 실행되었습니다."