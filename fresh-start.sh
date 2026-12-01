#!/bin/bash

# Fresh start script for luna-steampy Docker environment
# Brings services to an idle ready state and opens an interactive shell

set -euo pipefail

echo "========================================"
echo "Luna-Steampy Fresh Start"
echo "========================================"
echo ""

echo "Cleaning up existing containers and volumes..."
docker compose down -v

echo ""
echo "Building and starting services in ready state..."
docker compose up -d --build

echo ""
echo "========================================"
echo "Ready! Choose what to run next:"
echo "  Run Flask: python3 Flask/app.py"
echo "  Run tests: docker compose run --rm luna-steampy pytest -v"
echo "========================================"
echo ""

exec docker exec -it luna-steampy bash