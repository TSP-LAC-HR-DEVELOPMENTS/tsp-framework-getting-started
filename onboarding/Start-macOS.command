#!/bin/bash
cd "$(dirname "$0")" || exit 1
/bin/bash ./setup-macos.sh "$@"
tsp_result=$?
printf '\nPress Enter to close.'
read -r
exit "$tsp_result"
