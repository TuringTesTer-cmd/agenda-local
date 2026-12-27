#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:?Android SDK no disponible}}"
PLATFORM="$SDK/platforms/android-35/android.jar"
BT="$SDK/build-tools/35.0.0"
if [[ ! -f "$PLATFORM" || ! -x "$BT/aapt2" ]]; then
  sdkmanager "platforms;android-35" "build-tools;35.0.0"
fi
mkdir -p android/out android/work/res/drawable-nodpi android/work/classes android/work/dex
cp dist/icon-512.png android/work/res/drawable-nodpi/icon.png
"$BT/aapt2" compile --dir android/work/res -o android/work/resources.zip
"$BT/aapt2" link -I "$PLATFORM" --manifest android/AndroidManifest.xml -o android/work/unsigned.apk android/work/resources.zip
javac -source 8 -target 8 -classpath "$PLATFORM" -d android/work/classes android/src/es/agenda/lerma/MainActivity.java
jar cf android/work/classes.jar -C android/work/classes .
"$BT/d8" --min-api 26 --lib "$PLATFORM" --output android/work/dex android/work/classes.jar
zip -j android/work/unsigned.apk android/work/dex/classes.dex
"$BT/zipalign" -f 4 android/work/unsigned.apk android/work/aligned.apk
# The first device-test APK uses an ephemeral development key; no private key is uploaded.
if [[ -z "${APK_KEYSTORE:-}" ]]; then
  APK_KEYSTORE="$PWD/android/work/test-signing.jks"
  export APK_KEY_PASSWORD="$(openssl rand -hex 24)"
  export APK_KEY_ALIAS="lerma"
  keytool -genkeypair -noprompt -keystore "$APK_KEYSTORE" -storetype PKCS12 \
    -storepass:env APK_KEY_PASSWORD -keypass:env APK_KEY_PASSWORD -alias "$APK_KEY_ALIAS" \
    -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Lerma Cultural Test"
fi
"$BT/apksigner" sign --ks "$APK_KEYSTORE" --ks-key-alias "$APK_KEY_ALIAS" \
    --ks-pass env:APK_KEY_PASSWORD --key-pass env:APK_KEY_PASSWORD \
    --out android/out/lerma-cultural.apk android/work/aligned.apk
"$BT/apksigner" verify --verbose --print-certs android/out/lerma-cultural.apk
"$BT/aapt" dump badging android/out/lerma-cultural.apk | tee android/out/verification.txt
grep -q "sdkVersion:'26'" android/out/verification.txt
grep -q "targetSdkVersion:'34'" android/out/verification.txt
grep -q "launchable-activity: name='es.agenda.lerma.MainActivity'" android/out/verification.txt
sha256sum android/out/lerma-cultural.apk
