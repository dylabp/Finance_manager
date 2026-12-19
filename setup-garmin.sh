#!/usr/bin/env bash
set -euo pipefail

echo "Installing optional 'garminconnect' Python package for Dylan's super awesome amazing tracker..."
python3 -m pip install --upgrade garminconnect
echo ""
echo "Done! Restart the app and open: Running Log -> Import GPS -> Garmin Connect Direct Sync"
