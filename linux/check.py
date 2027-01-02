import unittest
from disks import eligible
disk=dict(path='/dev/vda',type='disk',size=24*1024**3,ro=False,rm=False,tran='virtio',mountpoints=[None])
class Safety(unittest.TestCase):
    def test_empty(self):
        self.assertTrue(eligible(disk))
        self.assertTrue(eligible(dict(disk,path='/dev/nvme0n1')))
        # Sab storage (user 2027-01-02): eMMC/SD (mmcblk) aur USB
        # storage bhi install target ban sakti hai.
        self.assertTrue(eligible(dict(disk,path='/dev/mmcblk0',rm=True,tran='mmc')))
        self.assertTrue(eligible(dict(disk,path='/dev/sdb',rm=True,tran='usb')))
    def test_live_medium_kabhi_target_nahi(self):
        from unittest.mock import patch
        with patch('disks.live_disk',return_value='/dev/sdb'):
            self.assertFalse(eligible(dict(disk,path='/dev/sdb',rm=True,tran='usb')))
            self.assertTrue(eligible(dict(disk,path='/dev/sda')))
    def test_unsafe(self):
        for props in [dict(size=1),dict(ro=True),
                      dict(path='/dev/loop0'),dict(mountpoints=['/cdrom']),
                      dict(children=[dict(type='part',mountpoints=['/'])]),
                      dict(children=[dict(type='part',mountpoints=[None],fstype='crypto_LUKS')])]:
            self.assertFalse(eligible(dict(disk,**props)))
    def test_real_scan_requires_partition_tree(self):
        import json
        from unittest.mock import patch
        from disks import available,EFI,LINUX,MS
        def node(number,kind,fs,size):
            return dict(type='part',path='/dev/vda'+str(number),parttype=kind,fstype=fs,
                        ro=False,size=size,mountpoints=[None])
        # Root must hold 16 GB OS + 4 GiB recovery carved from it.
        layout=dict(disk,pttype='gpt',children=[node(1,EFI,'vfat',512*1024**2),
                    node(2,MS,'ntfs',24*1024**3),node(3,LINUX,'ext4',24*1024**3)])
        def scan(args):
            self.assertIn('--tree',args)
            self.assertIn('NAME',args[-1].split(','))
            return json.dumps({'blockdevices':[layout]})
        with patch('disks.subprocess.check_output',side_effect=scan),patch('os.path.isdir',return_value=True):
            self.assertTrue(available()[0]['dual'])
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
        self.assertTrue(opts[0]['dual'])
        self.assertFalse(swaps(opts[0]))
        parts.append(part(4,SWAP,'swap'))
        self.assertEqual(swaps(opts[0]),['/dev/vda4'])
        parts[3]['mountpoints']=['[SWAP]']
        self.assertFalse(plans(candidate,True))
        parts[3]['mountpoints']=[None]
        parts[0]['mountpoints']=['/boot/efi']
        self.assertFalse(plans(candidate,True))
    def test_manual_size_and_type(self):
        from disks import plans,valid_size
        empty=plans(disk,False)[0]
        # 24 GiB disk: max root leaves ESP/BIOS/slack + 4 GiB recovery.
        for size in (0,16000,20000,20868):self.assertTrue(valid_size(empty,size))
        for size in (True,False,-1,'20000',0.1,15999,20869,26000):self.assertFalse(valid_size(empty,size))
        self.assertFalse(valid_size(dict(empty,root='/dev/vda1'),20000))

    def test_protect_foreign_filesystems(self):
        from disks import plans,EFI,LINUX,MS,BIOS
        part=dict(type='part',ro=False,mountpoints=[None],size=24*1024**3)
        esp=dict(part,path='/dev/nvme0n1p1',parttype=EFI,fstype='vfat',size=512*1024**2)
        root=dict(part,path='/dev/nvme0n1p2',parttype=LINUX,fstype='ext4')
        bios=dict(part,path='/dev/nvme0n1p3',parttype=BIOS,fstype=None,size=2*1024**2)
        layout=dict(disk,path='/dev/nvme0n1',children=[esp,root,bios],pttype='gpt')
        for uefi in (True,False):
            self.assertEqual(len(plans(layout,uefi)),1)
            self.assertFalse(plans(layout,uefi)[0]['dual'])
        for prop in [dict(fstype='ntfs'),dict(parttype=MS),dict(fstype='BitLocker'),dict(size=1),
                     dict(fstype='crypto_LUKS'),dict(children=[{}]),dict(ro=True)]:
            self.assertFalse(plans(dict(layout,children=[esp,dict(root,**prop)]),True))
        for prop in [dict(fstype='ntfs'),dict(size=2),dict(parttype=MS)]:
            self.assertFalse(plans(dict(layout,children=[dict(esp,**prop),root]),True))
        # Undersized root cannot hold 16 GB OS + 4 GiB recovery.
        self.assertFalse(plans(dict(layout,children=[esp,dict(root,size=18*1024**3)]),True))
        # Our own labelled LUKS root may be recovered; foreign may not.
        own=dict(root,fstype='crypto_LUKS',partlabel='SadiqueOS')
        self.assertEqual(len(plans(dict(layout,children=[esp,own]),True)),1)

    def test_no_initialization_of_existing_table(self):
        self.assertFalse(eligible(dict(disk,pttype='gpt')))
        self.assertFalse(eligible(dict(disk,fstype='ntfs')))
def load_tests(loader,tests,pattern):
    # Adaptive-resolution geometry + GRUB geometry: yahi check CI
    # ke "Check installer safety" step mein pehle hi chalta hai, is
    # liye alag workflow step/cache-key change ki zaroorat nahi.
    # Test fast hai (<1s, koi Gtk/display nahi).
    import test_geometry
    tests.addTests(loader.loadTestsFromModule(test_geometry))
    import test_version
    tests.addTests(loader.loadTestsFromModule(test_version))
    class TourWiring(unittest.TestCase):
        def test_tour_wiring(self):
            import test_tour_wiring;test_tour_wiring.main()
    tests.addTests(loader.loadTestsFromTestCase(TourWiring))
    return tests
if __name__=='__main__':unittest.main()
