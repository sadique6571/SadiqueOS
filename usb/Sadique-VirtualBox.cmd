@echo off
setlocal EnableExtensions DisableDelayedExpansion
title SadiqueOS - VirtualBox test
set "VB=%ProgramFiles%\Oracle\VirtualBox\VBoxManage.exe"
set "ISO=%~dp0SadiqueOS.iso"
if not exist "%VB%" (
 echo Install Oracle VirtualBox 7 for Windows x64 in the default folder first.
 goto fail
)
if not exist "%ISO%" (
 echo Extract the native installer ZIP. Put this CMD next to SadiqueOS.iso.
 echo Do not use the Compatibility Live USB image for this test.
 goto fail
)
set "NAME=SadiqueOS-Test-%RANDOM%-%RANDOM%"
set "BASE=%USERPROFILE%\VirtualBox VMs"
set "DISK=%BASE%\%NAME%\SadiqueOS.vdi"
if exist "%BASE%\%NAME%" goto fail
echo New virtual machine: %NAME%
echo Virtual disk: "%DISK%"
echo Installer: "%ISO%"
echo EFI, 4096 MB RAM, 2 CPUs, 128 MB graphics, dynamic 16 GB VDI.
echo Only a new virtual disk will be attached. No USB drive is needed.
choice /C YN /M "Create and start this new VM"
if errorlevel 2 exit /b 0
"%VB%" createvm --name "%NAME%" --basefolder "%BASE%" --ostype Linux_64 --register || goto fail
"%VB%" modifyvm "%NAME%" --firmware efi64 --memory 4096 --cpus 2 --ioapic on --vram 128 --graphicscontroller vmsvga --boot1 dvd --boot2 disk --boot3 none --boot4 none --nic1 nat --nictype1 82540EM --mouse ps2 || goto fail
"%VB%" setextradata "%NAME%" VBoxInternal2/EfiGraphicsResolution 1280x720 || goto fail
"%VB%" storagectl "%NAME%" --name SATA --add sata --controller IntelAhci --portcount 2 --bootable on || goto fail
"%VB%" createmedium disk --filename "%DISK%" --size 16384 --format VDI --variant Standard || goto fail
"%VB%" storageattach "%NAME%" --storagectl SATA --port 0 --device 0 --type hdd --medium "%DISK%" || goto fail
"%VB%" storageattach "%NAME%" --storagectl SATA --port 1 --device 0 --type dvddrive --medium "%ISO%" || goto fail
"%VB%" startvm "%NAME%" --type gui || goto fail
echo Choose only the new 16 GB VBOX HARDDISK in Setup.
echo When setup finishes, eject the ISO from Devices - Optical Drives.
echo Start the same VM in VirtualBox next time. Do not run this file again.
pause
exit /b 0
:fail
echo Setup stopped. Check the message above. No existing VM was removed.
pause
exit /b 1
