#!/bin/bash
set -euo pipefail
project=$PWD
mkdir -p src
cd src
fetch(){
  mkdir -p "$2"
  curl --retry 3 -fsSL "https://codeload.github.com/$1/tar.gz/$3" | tar xz --strip-components=1 -C "$2"
}
git clone --depth 1 --single-branch -b OpenHarmony-7.0-Release https://gitcode.com/openharmony/kernel_linux_6.6.git kernel/linux/linux-6.6
git -C kernel/linux/linux-6.6 rev-parse HEAD | tee ../kernel-revision
patch -d kernel/linux/linux-6.6 -p1 < "$project/native/pat.patch"
fetch eclipse-oniro4openharmony/device_board_oniro device/board/oniro refs/tags/v7.0.6
fetch eclipse-oniro4openharmony/vendor_oniro vendor/oniro 16f45785ace0e424f710e2b207bb0c4c84c66bc1
fetch eclipse-oniro-mirrors/drivers_hdf_core drivers/hdf_core 38afe8f4fa3d11c039173006ac2a820c127b03ba
fetch eclipse-oniro-mirrors/third_party_bounds_checking_function third_party/bounds_checking_function 2ae82839ecaaa7d031e66ccbd2076d671acfd615
fetch eclipse-oniro-mirrors/third_party_FreeBSD third_party/FreeBSD 74f769337b059bc4ee13123e7ce159b8b7447e71
fetch eclipse-oniro-mirrors/kernel_linux_common_modules kernel/linux/common_modules 77292565f9e5778fda5c31f34b01e771982baef3
k=device/board/oniro/emulator/kernel
cfg=$k/emulator_x86_64_defconfig
cp "$cfg" base.config
bash kernel/linux/linux-6.6/scripts/kconfig/merge_config.sh -m -O . base.config "$project/haswell.config"
cp .config "$cfg"
sed -i 's/LLVM_IAS=1 /LLVM_IAS=1 CC=ccache-clang /' "$k/build_kernel.sh"
mkdir -p "$project/bin"
printf '#!/bin/bash\nexec ccache clang "$@"\n' > "$project/bin/ccache-clang"
chmod +x "$project/bin/ccache-clang"
export PATH="$project/bin:$PATH"
bash "$k/build_kernel.sh" 2>&1 | tee ../kernel.log
obj=out/emulator_x86_64/kernel/OBJ/linux-6.6
cp "$obj/arch/x86/boot/bzImage" ../pc-kernel
cp "$obj/.config" ../pc.config
for opt in DRIVERS_HDF ACCESS_TOKENID ANDROID_BINDER_IPC DRM_I915 DRM_VMWGFX DRM_VBOXVIDEO MOUSE_PS2 KEYBOARD_ATKBD E1000 SATA_AHCI USB_HID USB_XHCI_PCI USB_EHCI_PCI SND_HDA_INTEL E1000E R8169; do
  grep -x "CONFIG_$opt=y" ../pc.config
done
