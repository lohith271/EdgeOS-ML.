#!/bin/bash
# ==============================================================================
# Build Progress Monitor
# Reads ~/build_log.txt and reports compilation stages & metrics
# ==============================================================================

LOG_FILE="${HOME}/build_log.txt"

if [ ! -f "${LOG_FILE}" ]; then
    echo "[-] No build log found at ${LOG_FILE}"
    exit 1
fi

echo "=============================================================="
echo "               BUILD STATUS REPORT"
echo "=============================================================="

# Check if make process is actively running
if pgrep -f "make" > /dev/null; then
    echo "Status: [ RUNNING ] (Parallel compilation active)"
else
    if grep -q "BUILD COMPLETED SUCCESSFULLY" "${LOG_FILE}" || grep -q "=== BUILD FINISHED WITH CODE 0" "${LOG_FILE}"; then
        echo "Status: [ COMPLETED SUCCESSFULLY ]"
    else
        echo "Status: [ IDLE / STOPPED ]"
    fi
fi

# Package counts
INSTALLED_PKGS=$(grep -E '>>>' "${LOG_FILE}" | grep -c 'Installing to' || true)
TOTAL_STAGES=$(grep -c '>>>' "${LOG_FILE}" || true)

echo "Packages Installed : ${INSTALLED_PKGS}"
echo "Total Build Stages : ${TOTAL_STAGES}"

echo "--------------------------------------------------------------"
echo "Recent Package Milestones:"
grep -E '>>>' "${LOG_FILE}" | tail -n 8

echo "--------------------------------------------------------------"
echo "Last 10 Log Lines:"
tail -n 10 "${LOG_FILE}"
echo "=============================================================="
