#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
cat schema/001_initial.sql indexes/001_core.sql views/001_views.sql functions/001_business.sql triggers/001_integrity.sql
