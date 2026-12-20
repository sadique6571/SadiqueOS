"""Read and validate the packaged partition plan for setup."""
from pathlib import Path
import json,subprocess
disk=json.loads(subprocess.check_output(['sfdisk','--json','SadiqueOS.raw']))['partitiontable']
assert disk['label']=='gpt' and disk['sectorsize']==512
parts=disk['partitions']
assert [p['name'] for p in parts]==['SDQ_ESP','sdqmisc','sdqsystem','sdqvendor','sdqdata']
assert all(p['start']%2048==p['size']%2048==0 for p in parts)
assert all(a['start']+a['size']==b['start'] for a,b in zip(parts,parts[1:]))
assert parts[-1]['start']+parts[-1]['size']<8*2097152-33
print(parts[-1]['start'],parts[-1]['size'])
