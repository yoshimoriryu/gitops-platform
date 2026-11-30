#!/usr/bin/env bash
# Remove the local kind demo cluster. Safe to run when it does not exist.
set -euo pipefail
kind delete cluster --name procal-demo
