import unittest
from disks import eligible
disk=dict(path='/dev/vda',type='disk',size=24*1024**3,ro=False,rm=False,tran='virtio',mountpoints=[None])
class Safety(unittest.TestCase):
    def test_empty(self):
        self.assertTrue(eligible(disk))
        self.assertTrue(eligible(dict(disk,path='/dev/nvme0n1')))
    def test_unsafe(self):
        for props in [dict(size=1),dict(rm=True),dict(ro=True),dict(tran='usb'),
                      dict(path='/dev/loop0'),dict(mountpoints=['/cdrom']),
                      dict(children=[dict(type='part',mountpoints=['/'])]),
                      dict(children=[dict(type='part',mountpoints=[None],fstype='crypto_LUKS')])]:
            self.assertFalse(eligible(dict(disk,**props)))
    def test_dual_boot(self):
        from disks import plans,EFI,LINUX,SWAP,MS,swaps
        def part(num,kind,fs):
            return dict(type='part',path='/dev/vda'+str(num),ro=False,mountpoints=[None],
                        parttype=kind,fstype=fs,size=24*1024**3,uuid='test')
        parts=[part(1,EFI,'vfat'),part(2,MS,'ntfs'),part(3,LINUX,'ext4')]
        candidate=dict(disk,children=parts,pttype='gpt')
        self.assertFalse(eligible(candidate))
        self.assertFalse(plans(candidate,False))
        opts=plans(candidate,True)
        self.assertEqual([p['root'] for p in opts],['/dev/vda3']*2)
        self.assertTrue(opts[1]['dual'])
        self.assertFalse(swaps(opts[1]))
        parts.append(part(4,SWAP,'swap'))
        self.assertEqual(swaps(opts[1]),['/dev/vda4'])
        parts[0]['mountpoints']=['/boot/efi']
        self.assertFalse(plans(candidate,True))
    def test_no_initialization_of_existing_table(self):
        self.assertFalse(eligible(dict(disk,pttype='gpt')))
        self.assertFalse(eligible(dict(disk,fstype='ntfs')))
if __name__=='__main__':unittest.main()
