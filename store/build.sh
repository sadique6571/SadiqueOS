#!/bin/bash
set -euo pipefail
revision=bd12526a77dec1fdcae99a64d670f44e20679176
curl -fsSL --retry 3 "https://codeload.github.com/eclipse-oniro4openharmony/f-oh/tar.gz/$revision" -o store.tgz
echo '8a99a8578af789238cf7d4293498b3c6e43b889cc97ef87bb9cafabe0c530efa  store.tgz' | sha256sum -c -
mkdir upstream
tar xf store.tgz -C upstream --strip-components=1
python3 store/theme.py upstream
tar czf Store-source.tar.gz upstream store harmony/visual/art.cpp
export ONIRO_SDK_ROOT_DIR="$HOME/setup-ohos-sdk"
export ONIRO_CMD_TOOLS_PATH="$HOME/command-line-tools"
export OHOS_BASE_SDK_HOME="$ONIRO_SDK_ROOT_DIR/linux"
npm install -g @oniroproject/oniro-app@0.20.1
oniro-app cmdtools install
url=https://cidownload.openharmony.cn/version/Master_Version/OpenHarmony_6.1.0.47/20261031_010437/version-Master_Version-OpenHarmony_6.1.0.47-20261031_010437-ohos-sdk-full_6.1-LTS.tar.gz
archive="$RUNNER_TEMP/ohos-sdk.tar.gz"
curl -fsSL --retry 3 --speed-limit 10240 --speed-time 120 "$url" -o "$archive"
echo "31b0d09b487fe32ffc2487df3e9b926cd6172607a4151615025189b065ea2de6  $archive" | sha256sum -c -
oniro-app sdk install --from-archive "$archive" --tmp-dir "$RUNNER_TEMP"
rm -f "$archive"
test -d "$OHOS_BASE_SDK_HOME/23"
# Match the upstream client's install permissions on the disposable test system.
oniro-app sign --product default --apl system_core upstream
cd upstream
"$ONIRO_CMD_TOOLS_PATH/bin/ohpm" install --all
"$ONIRO_CMD_TOOLS_PATH/bin/hvigorw" assembleHap --mode module -p module=entry@default -p product=default -p buildMode=release --no-daemon
cp entry/build/default/outputs/default/*-signed.hap ../Store.hap
