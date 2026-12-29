#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$(realpath "$0")")"
STUDIO_BIN="${1:-${ANDROID_STUDIO_BIN:-}}"
if [[ -n "$STUDIO_BIN" && -x "$STUDIO_BIN/../jbr/bin/java" ]]; then export JAVA_HOME="$(realpath "$STUDIO_BIN/../jbr")"; export PATH="$JAVA_HOME/bin:$PATH"; fi
export ANDROID_HOME="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Android/Sdk}}"
export ANDROID_SDK_ROOT="$ANDROID_HOME"
[[ -d "$ANDROID_HOME" ]] || { echo "Android SDK not found: $ANDROID_HOME"; exit 1; }
SDKMANAGER="$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager"
if [[ ! -d "$ANDROID_HOME/platforms/android-35" || ! -d "$ANDROID_HOME/build-tools/35.0.0" ]]; then
 [[ -x "$SDKMANAGER" ]] || { echo 'Install Android SDK Command-line Tools (latest) in SDK Manager first.'; exit 1; }
 "$SDKMANAGER" 'platforms;android-35' 'build-tools;35.0.0' 'platform-tools'
fi
CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/aegis-build"
mkdir -p "$CACHE"
if [[ ! -x "$CACHE/gradle-8.9/bin/gradle" ]]; then
 curl --fail --location --retry 2 https://services.gradle.org/distributions/gradle-8.9-bin.zip -o "$CACHE/gradle.zip"
 curl --fail --location https://services.gradle.org/distributions/gradle-8.9-bin.zip.sha256 -o "$CACHE/gradle.sha256"
 (cd "$CACHE"; printf '%s  gradle.zip\n' "$(cat gradle.sha256)" | sha256sum -c -; unzip -oq gradle.zip; rm gradle.zip)
fi
"$CACHE/gradle-8.9/bin/gradle" --no-daemon assembleDebug
printf '\nAPK: %s/app/build/outputs/apk/debug/app-debug.apk\n' "$PWD"
