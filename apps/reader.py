"""Package the offline reader and its license with the desktop."""
import base64,hashlib,tarfile,subprocess as sp
from pathlib import Path
pkg=Path('pdfjs.tgz')
if not pkg.exists():
    sp.run(['curl','-fsSL','--retry','3','https://registry.npmjs.org/pdfjs-dist/-/pdfjs-dist-4.10.38.tgz','-o',str(pkg)],check=True)
if hashlib.sha256(pkg.read_bytes()).hexdigest()!='1011b38553532d7078c59f26b15a471f8dae00f101b60e2add9b8511737a1ce0':
    raise ValueError('Unexpected pdfjs-dist archive')
raw=Path('Desktop/entry/src/main/resources/rawfile')
raw.mkdir(parents=True,exist_ok=True)
with tarfile.open(pkg) as archive:
    def get(path):
        return archive.extractfile('package/'+path).read()
    template=Path('reader.html').read_text()
    for engine in ['pdf','pdf.worker']:
        value=base64.b64encode(get('build/'+engine+'.min.mjs')).decode()
        template=template.replace('worker-placeholder' if engine=='pdf.worker' else 'data-placeholder',value if engine=='pdf.worker' else 'data:text/javascript;base64,'+value)
    (raw/'pdfjs-LICENSE.txt').write_bytes(get('LICENSE'))
    (raw/'reader.html').write_text(template.replace("script-src 'unsafe-inline' blob:","script-src 'unsafe-inline' blob: data:"))
