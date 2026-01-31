#!/bin/bash
# Wrapper to run verification script inside the API container
docker compose run --rm api python scripts/verify_infra.py
