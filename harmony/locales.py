"""Restrict the pinned Oniro live image while keeping its SELinux labels and extents."""
import re
import os
import subprocess
from pathlib import Path
from xml.etree import ElementTree as ET

def edit(image, path, transform):
    def inspect(cmd):
        return subprocess.check_output([os.getenv("DEBUGFS","debugfs"),"-R",cmd,str(image)],stderr=subprocess.DEVNULL)
    original = inspect("cat "+path)
    data = transform(original.decode()).encode()
    blocks = [int(b) for b in inspect("blocks "+path).split()]
    if len(data)!=len(original) or not data or len(blocks)!=(len(data)+4095)//4096:
        raise ValueError("Unexpected image layout: "+path)
    with image.open("r+b") as img:
        for index, block in enumerate(blocks):
            piece = slice(index*4096,(index+1)*4096)
            img.seek(block*4096)
            if img.read(len(data[piece])) != original[piece]:
                raise ValueError("Block mismatch: "+path)
            img.seek(block*4096)
            img.write(data[piece])
    if inspect("cat "+path) != data:
        raise ValueError("Unexpected readback: "+path)
    print(path, "updated")

def only(keep):
    def transform(text):
        def item(m):
            return m[0] if m[1] in keep else ' '*len(m[0])
        output = re.sub(r'<item>([^<]*)</item>',item,text)
        actual = {i.text for i in ET.fromstring(output).iter('item')}
        if actual != keep:
            raise ValueError(str(actual))
        return output
    return transform

system=Path("images/system.img")
vendor=Path("images/vendor.img")
edit(system,"/system/etc/ohos_lang_config/supported_locales.xml",only({"en-Latn"}))
for file in ("supported_locales.xml","supported_locales_old.xml"):
    edit(system,"/system/etc/ohos_locale_config/"+file,only({"en-Latn-PK"}))
edit(system,"/system/etc/param/i18n.para",lambda s:s.replace('zh-Hans-CN','en-Latn-PK').replace('zh-Hans','en-Latn').replace('region=CN','region=PK'))
edit(vendor,"/etc/param/product_emulator.para",lambda s:s.replace('en-Latn-GB','en-Latn-PK').replace('region=GB','region=PK'))

def replace_padded(s, old, new):
    if old not in s or len(new)>len(old):
        raise ValueError(old)
    return s.replace(old,new.ljust(len(old)))
edit(system,"/system/etc/param/time.para",lambda s:replace_padded(s,'"Asia/Shanghai"','"Asia/Karachi"'))
edit(vendor,"/etc/param/product_emulator.para",lambda s:replace_padded(s,'Europe/London','Asia/Karachi'))
for src,dst in [('NotoNastaliqUrdu.ttf','/system/fonts/NotoNastaliqUrdu.ttf'),('OFL.txt','/system/etc/NotoNastaliqUrdu-OFL.txt')]:
    debug=os.getenv('DEBUGFS','debugfs')
    subprocess.run([debug,'-w','-R',f'write {src} {dst}',str(system)],check=True)
    if subprocess.check_output([debug,'-R','cat '+dst,str(system)])!=Path(src).read_bytes():
        raise ValueError(dst)
def font(s):
    s=replace_padded(s,'"HarmonyOS Sans Naskh Arabic UI"','"Noto Nastaliq Urdu"')
    return replace_padded(s,'"HarmonyOS_Sans_Naskh_Arabic_UI.ttf"','"NotoNastaliqUrdu.ttf"')
for filename in ('fontconfig.json','fontconfig_ohos.json'):
    edit(system,'/system/etc/'+filename,font)
