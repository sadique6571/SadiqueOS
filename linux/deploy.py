#!/usr/bin/python3 -I
import sys, json, subprocess, os, fcntl
from pathlib import Path
sys.path.insert(0,'/usr/local/bin')
from disks import available, swaps, disks, valid_size
import partitions
import account
import system_tools as tools

def deploy():
    if os.getuid()!=0 or 'boot=casper' not in Path('/proc/cmdline').read_text().split():
        raise SystemExit('Use a live session')
    with open('/run/sadique-install.lock','w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        req=json.load(sys.stdin)
        if isinstance(req,dict) and 'partition_ops' in req:
            # Own partition manager (no GParted): the GUI queued operations
            # and the user confirmed the preview.  Re-enumerate here and
            # refuse if the disk changed since the preview, if it is no
            # longer an idle safe disk, or if any operation is invalid.
            path=req.get('disk');ops=req.get('partition_ops')
            if not isinstance(ops,list) or not ops or len(ops)>64:
                raise SystemExit('Invalid partition queue')
            disk=next((d for d in disks() if d['path']==path),None)
            if disk is None:
                raise SystemExit('Disk is not available or not idle: '+str(path))
            if partitions.fingerprint(disk)!=req.get('fingerprint'):
                raise SystemExit('Disk layout changed since the preview. Nothing was applied; reopen the partition manager.')
            sim,errors=partitions.validate(disk,ops)
            if errors:
                raise SystemExit('Invalid partition operations: '+'; '.join(errors))
            with open('/var/log/sadique-partitions.log','w') as log:
                def note(line):
                    log.write(str(line)+'\n');log.flush()
                    print('PART '+str(line),flush=True)
                result=partitions.execute(disk,ops,log=note)
            print('PARTITIONS_OK '+json.dumps(result),flush=True)
            return
        if not isinstance(req,list) or len(req) not in (5,6):
            raise SystemExit('Invalid install request')
        plan,password,swap,fmt,mb=req[:5]
        extras=req[5] if len(req)==6 else {}
        if not isinstance(extras,dict):raise SystemExit('Invalid options')
        if not isinstance(password,str) or plan not in available() or len(password)<10 or any(c in password for c in '\r\n:\0'):
            raise SystemExit('Invalid credentials or disk changed')
        if swap not in ['0','2','4','8',*swaps(plan)] or fmt not in ['format','reuse']:
            raise SystemExit('Invalid options')
        if not plan['root'] and fmt!='format':raise SystemExit('Blank disk requires format')
        # Encryption: re-validate the UI choice here, on
        # the re-enumerated plan, before the disk is touched.  The
        # encryption passphrase stays in memory and goes to the copy
        # engine on stdin only -- never argv, env, file or log.
        blank=not plan['root']
        encrypt=bool(extras.get('encrypt'))
        encrypt_pass=extras.get('encrypt_passphrase') or ''
        if not isinstance(encrypt_pass,str):raise SystemExit('Invalid options')
        recovery_pass=extras.get('recovery_passphrase') or ''
        if not isinstance(recovery_pass,str):raise SystemExit('Invalid options')
        recovery_mode=extras.get('recovery_mode','install')
        keep_files=extras.get('keep_files',True)
        err=tools.recovery_error(recovery_mode,keep_files,blank)
        if err:raise SystemExit(err)
        old_luks=False
        relock=False
        if not blank:
            selected=next((c for c in plan['disk'].get('children',[])
                           if c['path']==plan['root']),None)
            # 4 GiB recovery is carved only from this selected OS
            # partition; already-split roots keep their adjacent
            # labelled recovery and are accepted at 16 GB.
            children=plan['disk'].get('children',[])
            already=any((c.get('partlabel') or c.get('label'))==tools.RECOVERY_LABEL
                        and c['size']>=3800*1024**2 for c in children)
            if not selected or not (tools.selected_size_ok(selected['size'])
                                    or (already and selected['size']>=16000000000)):
                raise SystemExit('Selected OS partition needs at least 16 GB for SadiqueOS plus 4 GB recovery.')
            old_luks=selected.get('fstype')=='crypto_LUKS'
            if recovery_mode=='recover' and old_luks:
                # An encrypted system stays encrypted after recovery.
                encrypt_pass=recovery_pass
                if len(encrypt_pass)<12 or any(c in encrypt_pass for c in '\r\n\0'):
                    raise SystemExit('Tick the encrypted-disk box and enter your encryption passphrase.')
                if not any(c.get('partlabel')=='SadiqueBoot' for c in children):
                    raise SystemExit('Encrypted recovery needs the SadiqueBoot partition. Nothing was changed.')
                encrypt=relock=True
                fmt='format'
        if not relock:
            err=tools.encryption_error(encrypt,encrypt_pass,encrypt_pass,
                                       blank=blank,fmt=fmt)
            if err:raise SystemExit(err)
        if blank:
            if type(mb) is not int or not tools.root_size_ok(
                    plan['disk']['size'],mb,encrypt):
                raise SystemExit('Invalid partition size')
        elif not valid_size(plan,mb):
            raise SystemExit('Invalid partition size')
        # Account payload (chosen username/display/avatar/PIN record,
        # never the plain PIN or password): locate and fully validate
        # it before the disk is touched, hand its path to the copy
        # engine, and delete it whatever happens next.  The installer
        # rewrites it on a retry.
        payload_path=account.find_payload()
        if not payload_path:
            raise SystemExit('Account payload missing; reopen the installer account page')
        consumed=False
        try:
            sudo_uid=os.environ.get('SUDO_UID','')
            try:
                payload=account.load_payload(
                    payload_path,
                    expect_uid=int(sudo_uid) if sudo_uid.isdigit() else None)
                account.check_username_available(payload['username'])
            except (account.AccountError,OSError) as exc:
                raise SystemExit('Invalid account choices: '+str(exc))
            consumed=True
            args=[plan['disk']['path'],plan['root'],plan['efi'],str(int(plan['dual'])),swap,fmt,str(mb)]
            env=dict(os.environ,SADIQUE_ACCOUNT_PAYLOAD=payload_path,
                     SADIQUE_ENCRYPT='1' if encrypt else '0',
                     SADIQUE_RECOVERY_MODE=recovery_mode,
                     SADIQUE_KEEP_FILES='1' if keep_files else '0',
                     SADIQUE_OLD_LUKS='1' if old_luks else '0')
            with open('/var/log/sadique-install.log','w') as log:
                with subprocess.Popen(['/usr/local/sbin/sadique-copy',*args],stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace',env=env) as proc:
                    proc.stdin.write(password+'\n')
                    if encrypt:proc.stdin.write(encrypt_pass+'\n')
                    if old_luks and recovery_mode=='recover' and keep_files:proc.stdin.write(recovery_pass+'\n')
                    proc.stdin.close()
                    for line in proc.stdout:
                        log.write(line)
                        if line.startswith('Installer failed at line '):print('FAIL '+line.strip(),flush=True)
                        if line.startswith('STAGE '):
                            log.flush()
                            print(line.strip(),flush=True)
                    if proc.wait():raise SystemExit('Copy failed')
        finally:
            # Only delete a payload we actually validated and consumed;
            # a rejected file is the installer's to clean up.
            if consumed:
                try:os.unlink(payload_path)
                except OSError:pass
deploy()
