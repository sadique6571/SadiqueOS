#!/bin/bash
# Public OpenHarmony sample credentials for disposable debug builds only.
# Never distribute production packages signed by this test keystore.
set -euo pipefail
root=$PWD
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
cd "$temp"
revision=24ef0c843d94f68d16975cac42e377f31def48c6
for f in OpenHarmony.p12 OpenHarmonyApplication.pem OpenHarmonyProfileRelease.pem UnsgnedReleasedProfileTemplate.json hap-sign-tool.jar; do
  curl -fsSL --retry 3 "https://raw.githubusercontent.com/openharmony/developtools_hapsigner/$revision/dist/$f" -o "$f"
done
sha256sum -c "$root/test-sign.sha256"
opts=(-mode localSign -signAlg SHA256withECDSA -keystoreFile OpenHarmony.p12 -keystorePwd 123456 -keyPwd 123456)
for title in Desktop Browser Video; do
  python3 - "$title" <<'PY'
import sys,json,time,uuid
from pathlib import Path
profile=json.loads(Path('UnsgnedReleasedProfileTemplate.json').read_text())
profile['bundle-info']['bundle-name']='org.sadique.'+sys.argv[1].lower()
profile['bundle-info']['distribution-certificate']=Path('OpenHarmonyApplication.pem').read_text().split('-----END CERTIFICATE-----')[0]+'-----END CERTIFICATE-----\n'
profile['validity']['not-after']=int(time.time())+30*86400
profile['uuid']=str(uuid.uuid4())
profile['acls']['allowed-acls']=[]
assert profile['bundle-info']['apl']=='normal'
Path('profile.json').write_text(json.dumps(profile))
PY
  java -jar hap-sign-tool.jar sign-profile "${opts[@]}" -keyAlias 'openharmony application profile release' -profileCertFile OpenHarmonyProfileRelease.pem -inFile profile.json -outFile "$title.p7b"
  java -jar hap-sign-tool.jar sign-app "${opts[@]}" -keyAlias 'openharmony application release' -appCertFile OpenHarmonyApplication.pem -profileFile "$title.p7b" -inFile "$root/$title.hap" -outFile "$title.hap"
  java -jar hap-sign-tool.jar verify-app -inFile "$title.hap" -outCertChain "$title.cer" -outProfile "$title.profile.p7b"
  cp "$title.hap" "$root/$title.hap"
done
