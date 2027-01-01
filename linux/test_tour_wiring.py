#!/usr/bin/python3
"""Tour ke shortcuts aur taskbar order asal product se match karte hain."""
import re, sys
from pathlib import Path


def main():
    here=Path(__file__).resolve().parent
    root=Path(sys.argv[1]) if len(sys.argv)>1 else here
    session=(root/'session').read_text()
    record=(root/'record.py').read_text()
    shell=(root/'shell.py').read_text()
    errors=[]

    tour=re.search(r"for shortcut,name in \[(.*?)\]:\n\s+_soft",record).group(1)
    for key,name in re.findall(r"\('(\w)','([\w-]+)'\)",tour):
        if 'key="C-A-%s"'%key not in session:
            errors.append('%s: Ctrl+Alt+%s bound nahi'%(name,key.upper()))

    block=shell[shell.index('\napps=[\n'):shell.index('\nif live_session:\n    apps.insert')]
    labels=re.findall(r"\('\w+','([^']+)',",block)
    order=[int(i) for i in re.search(r"apps=\[apps\[i\] for i in \(([\d,]+)\)\]",block).group(1).split(',')]
    short={'SadiqueOS':'launcher','Sadique AI':'ai'}
    real=[short.get(labels[i],labels[i].lower()) for i in order]
    names=re.search(r"names=\((\[.*?\]) if mode=='live' else\s+(\[.*?\])\)",record,re.S)
    live=re.findall(r"'(\w+)'",names.group(1))
    installed=re.findall(r"'(\w+)'",names.group(2))
    if installed!=real:errors.append('installed taskbar %s != tour %s'%(real,installed))
    if live!=real[:1]+['install']+real[1:]:errors.append('live taskbar order mismatch: %s'%live)

    # Panel tour proof gaps: har surface ki apni picture + _soft
    # step lazmi hai, warna preview mein woh surface ghayb rehti
    # hai aur defect nazar hi nahi ata. Fallback click panel tour
    # mein mana hai: OCR miss par andha click ghalat app kholta hai.
    panel=record[record.index('def panel_tour():'):record.index('\ndef full_tour():')]
    for shot in ('tour-tooltip','tour-desktop-menu','tour-calendar',
                 'tour-screenshot-preview','tour-screenshot-annotate',
                 'tour-terminal','tour-weather-log','tour-ai',
                 'tour-appearance'):
        if shot not in panel:errors.append('panel tour picture missing: '+shot)
    for label,shortcut in (('clipboard','c'),('notifications','n')):
        if "'%s','%s'"%(label,shortcut) not in panel:
            errors.append('panel tour toggle missing: '+label)
        if 'key="C-A-%s"'%shortcut not in session:
            errors.append('%s: Ctrl+Alt+%s bound nahi'%(label,shortcut.upper()))
    for label in ('tooltip','desktop-menu','calendar','screenshot',
                  'terminal','ai','appearance'):
        if "_soft('%s'"%label not in panel:
            errors.append('panel tour soft step missing: '+label)
    if 'fallback=' in panel:
        errors.append('panel tour mein fallback click hai (andha click)')
    if 'def right_click(' not in record or 'right_click(' not in panel:
        errors.append('desktop right-click tour wiring missing')

    # OS essentials: Date&Time zones 4 se zyada, default apps asal
    # mein badal sakain (set + dobara parh kar verify), aur dono
    # Settings search mein milain.
    center=(root/'center.py').read_text()
    zones=re.search(r"_zones=\[(.*?)\]",center,re.S).group(1)
    if len(re.findall(r"'[\w/]+'",zones))<=4:
        errors.append('time zones 4 ya kam hain')
    if center.count('_default_row(')-1<4:
        errors.append('default app rows 4 se kam hain')
    if 'set_as_default_for_type' not in center \
            or center.count('get_default_for_type')<2:
        errors.append('default app set/verify wiring missing')
    for entry in ("'Time zone'","'Default browser'"):
        if entry not in center.split('SETTINGS_INDEX=')[1]:
            errors.append('settings search index missing: '+entry)

    for e in errors:print('FAIL',e)
    if errors:sys.exit(1)
    print('tour wiring OK')

if __name__=="__main__":main()
