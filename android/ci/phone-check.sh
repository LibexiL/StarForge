#!/usr/bin/env bash
# Installs the APK on a running emulator, opens every part of it and fails if it crashes.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."
P=com.libexil.starforge; S=build/screens; mkdir -p "$S"
# Small copies of the screenshots go in the log, one line each, so they can be looked at without a download.
show() { for f in "$S"/*.png; do [ -f "$f" ] && echo "SHOT $(basename "$f") $(convert "$f" -resize 360x -quality 60 jpg:- | base64 -w0)"; done; true; }
shot() { adb exec-out screencap -p > "$S/$1.png"; }
page() { adb shell uiautomator dump /sdcard/ui.xml >/dev/null 2>&1 || true; adb shell cat /sdcard/ui.xml 2>/dev/null || true; }
tap() { # tap the first thing whose text or description matches
  local b; b="$(page | tr '>' '\n' | grep -E "(text|content-desc|hint|class)=\"$1" | head -1 | grep -oE '\[[0-9]+,[0-9]+\]\[[0-9]+,[0-9]+\]' || true)"
  [ -n "$b" ] || { echo "couldn't find '$1' on screen"; shot missing; page | tr '>' '\n' | grep -oE '(text|content-desc|hint)="[^"]+"' | head -40; adb logcat -d -s StarForge:* chromium:* AndroidRuntime:E | tail -30; return 1; }
  local n; IFS=' ' read -r -a n <<<"$(echo "$b" | tr -c '0-9' ' ' | xargs)"
  adb shell input tap $(( (n[0]+n[2])/2 )) $(( (n[1]+n[3])/2 )); sleep 2
}
trap show EXIT
adb logcat -c
adb install -r build/StarForge-*.apk
adb shell pm grant $P android.permission.POST_NOTIFICATIONS
adb shell am start -W -n $P/.MainActivity; sleep 8; shot 1-setup
box="$(page | tr '>' '\n' | grep 'text="Use my location' | grep -oE '[0-9]+,[0-9]+' | head -1)"
adb shell input tap 400 $(( ${box#*,} - 120 )); sleep 2; # the search box sits right above that button
 adb shell input text "40.36,-74.59"; sleep 2; shot 1b-typed; tap "40.36, -74.59"; sleep 20; shot 2-tonight
for t in Satellites Aurora Meteors Launches; do tap "$t"; shot "3-$t"; done
tap "Point at the sky"; sleep 4; shot 4-point
page | tr '>' '\n' | grep -oE 'text="(Facing|Straight|Drag)[^"]*"' || { echo "Point mode didn't open"; exit 1; }
adb shell input keyevent 4; sleep 1; tap "Settings"; shot 5-settings
echo "--- wake-ups booked:"; adb shell dumpsys alarm | grep -A3 "$P" | head -8
adb shell dumpsys alarm | grep -q "$P/.LookReceiver" || { echo "no alarm was booked"; exit 1; }
adb shell cmd jobscheduler run -f $P 1; sleep 12
adb logcat -d -s StarForge:* chromium:E AndroidRuntime:E > "$S/log.txt"; cat "$S/log.txt" | head -60
if grep -q "FATAL EXCEPTION" "$S/log.txt"; then echo "it crashed"; exit 1; fi
if grep -qE "Uncaught|ReferenceError|TypeError" "$S/log.txt"; then echo "the page had an error"; exit 1; fi
adb shell pidof $P >/dev/null || { echo "it isn't running any more"; exit 1; }
echo "phone check passed"
