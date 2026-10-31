#!/usr/bin/env bash
# Install (or refresh) the user-level one-shot timer for the qualifying purchase.
#
#   scripts/h2_install_timer.sh            # install + enable
#   scripts/h2_install_timer.sh --status   # show timer state
#   scripts/h2_install_timer.sh --remove
#
# No root, no secrets in the unit: the script re-reads keys from ~/.secrets.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UNIT_DIR="$HOME/.config/systemd/user"
mkdir -p "$UNIT_DIR"

if [ "${1:-}" = "--status" ]; then
  systemctl --user list-timers counterproof-h2-qualifying.timer --all || true
  systemctl --user status counterproof-h2-qualifying.service --no-pager || true
  echo "--- sentinel ---"; "$REPO_ROOT/scripts/h2_autonomous_coordination.sh" --status || true
  exit 0
fi

if [ "${1:-}" = "--remove" ]; then
  systemctl --user disable --now counterproof-h2-qualifying.timer || true
  rm -f "$UNIT_DIR/counterproof-h2-qualifying.timer" "$UNIT_DIR/counterproof-h2-qualifying.service"
  systemctl --user daemon-reload
  echo "removed"
  exit 0
fi

sed -e "s|WorkingDirectory=.*|WorkingDirectory=$REPO_ROOT|" \
    -e "s|ExecStart=.*|ExecStart=$REPO_ROOT/scripts/h2_autonomous_coordination.sh --live|" \
    "$REPO_ROOT/systemd/counterproof-h2-qualifying.service.template" > "$UNIT_DIR/counterproof-h2-qualifying.service"
cp "$REPO_ROOT/systemd/counterproof-h2-qualifying.timer.template" "$UNIT_DIR/counterproof-h2-qualifying.timer"

systemctl --user daemon-reload
systemctl --user enable --now counterproof-h2-qualifying.timer
echo "installed. next runs:"
systemctl --user list-timers counterproof-h2-qualifying.timer --all
echo
echo "run now (optional, if the window is open):  systemctl --user start counterproof-h2-qualifying.service"
echo "logs:                                       journalctl --user -u counterproof-h2-qualifying.service -n 50"
