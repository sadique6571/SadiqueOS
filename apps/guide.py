"""Generate a two-page offline desktop quick reference using built-in PDF fonts."""
from pathlib import Path
pages=[
('Working with local files',[
('Files and storage','Open Files from the centered dock. The bar shows the user data filesystem.'),
('Import and export','Import copies a selected file into this workspace. The original stays in place.'),
('File actions','Click the three dots beside an item to rename, copy, move or export it.'),
('Move and restore','Choose a destination and click Paste here. Trash restores items to Home.'),
('Documents','Writer saves plain text. Sheets saves CSV. Use Export to share a saved copy.')]),
('Desktop controls',[
('Open applications','Use the S icon for Writer, Sheets and this guide. The dock opens Files, Browser and Video.'),
('Control Center','Click the switches icon. Stay awake applies only while this window is active.'),
('Connectivity','Wi-Fi and Bluetooth open system settings. Network support depends on hardware.'),
('Images and video','Open an imported image to rotate or zoom. Open a supported media file for playback.'),
('Disk safety','Use a separate empty SATA or NVMe disk for testing. Never install on a disk with personal files.')])]
objects=['<< /Type /Catalog /Pages 2 0 R >>','<< /Type /Pages /Kids [5 0 R 7 0 R] /Count 2 >>',
'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>','<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>']
def line(x,y,size,text,bold=False,color='0.06 0.11 0.3'):
    return f'BT {color} rg /F{2 if bold else 1} {size} Tf {x} {y} Td ({text}) Tj ET\n'
for index,(name,sections) in enumerate(pages):
    stream='0.05 0.08 0.27 rg 0 440 760 100 re f\n'
    stream+=line(40,505,13,'SADIQUEOS     /     DESKTOP GUIDE',True,'0.35 0.93 1')
    stream+=line(40,463,26,name,True,'1 1 1')
    for i,(title,desc) in enumerate(sections):
        stream+=line(40,399-i*70,16,title,True)
        stream+=line(40,376-i*70,13,desc)
    stream+=line(40,24,11,f'OpenHarmony     /     x64                                                SadiqueOS                                      {index+1} of 2')
    objects.extend([f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 760 540] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {6+2*index} 0 R >>',
                    f'<< /Length {len(stream)} >>\nstream\n{stream}endstream'])
pdf='%PDF-1.4\n'
xref='xref\n0 9\n0000000000 65535 f \n'
for i,obj in enumerate(objects):
    xref+=f'{len(pdf):010d} 00000 n \n'
    pdf+=f'{i+1} 0 obj\n{obj}\nendobj\n'
pdf+=xref+f'trailer\n<< /Root 1 0 R /Size 9 >>\nstartxref\n{len(pdf)}\n%%EOF\n'
Path('Desktop/entry/src/main/resources/rawfile/guide.pdf').write_bytes(pdf.encode('ascii'))
