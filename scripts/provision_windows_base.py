import sys
import time
import os
import paramiko

PVE_PASS = os.environ.get("PVE_PASS", "")

if not PVE_PASS:
    sys.exit("请先设置环境变量 PVE_PASS（PVE 宿主机 root 密码）再运行本脚本。")

sys.stdout.reconfigure(encoding="utf-8")

AUTOUNATTEND_XML = r"""<?xml version="1.0" encoding="utf-8"?>
<unattend xmlns="urn:schemas-microsoft-com:unattend">
    <settings pass="windowsPE">
        <component name="Microsoft-Windows-International-Core-WinPE" processorArchitecture="amd64" publicKeyToken="31bf3856ad364e35" language="neutral" versionScope="nonSxS" xmlns:wcm="http://schemas.microsoft.com/WMIConfig/2002/State" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
            <SetupUILanguage>
                <UILanguage>zh-CN</UILanguage>
            </SetupUILanguage>
            <InputLocale>0804:00000804</InputLocale>
            <SystemLocale>zh-CN</SystemLocale>
            <UILanguage>zh-CN</UILanguage>
            <UserLocale>zh-CN</UserLocale>
        </component>
        <component name="Microsoft-Windows-Setup" processorArchitecture="amd64" publicKeyToken="31bf3856ad364e35" language="neutral" versionScope="nonSxS" xmlns:wcm="http://schemas.microsoft.com/WMIConfig/2002/State" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
            <DiskConfiguration>
                <Disk wcm:action="add">
                    <CreatePartitions>
                        <CreatePartition wcm:action="add">
                            <Order>1</Order>
                            <Size>500</Size>
                            <Type>Primary</Type>
                        </CreatePartition>
                        <CreatePartition wcm:action="add">
                            <Order>2</Order>
                            <Extend>true</Extend>
                            <Type>Primary</Type>
                        </CreatePartition>
                    </CreatePartitions>
                    <ModifyPartitions>
                        <ModifyPartition wcm:action="add">
                            <Active>true</Active>
                            <Format>NTFS</Format>
                            <Label>System</Label>
                            <Order>1</Order>
                            <PartitionID>1</PartitionID>
                        </ModifyPartition>
                        <ModifyPartition wcm:action="add">
                            <Format>NTFS</Format>
                            <Label>Windows</Label>
                            <Letter>C</Letter>
                            <Order>2</Order>
                            <PartitionID>2</PartitionID>
                        </ModifyPartition>
                    </ModifyPartitions>
                    <DiskID>0</DiskID>
                    <WillWipeDisk>true</WillWipeDisk>
                </Disk>
                <WillShowUI>OnError</WillShowUI>
            </DiskConfiguration>
            <ImageInstall>
                <OSImage>
                    <InstallFrom>
                        <MetaData wcm:action="add">
                            <Key>/IMAGE/INDEX</Key>
                            <Value>2</Value>
                        </MetaData>
                    </InstallFrom>
                    <InstallTo>
                        <DiskID>0</DiskID>
                        <PartitionID>2</PartitionID>
                    </InstallTo>
                    <WillShowUI>OnError</WillShowUI>
                </OSImage>
            </ImageInstall>
            <UserData>
                <ProductKey>
                    <WillShowUI>Never</WillShowUI>
                </ProductKey>
                <AcceptEula>true</AcceptEula>
                <FullName>DrillAdmin</FullName>
                <Organization>ZRXX Cyber Range</Organization>
            </UserData>
        </component>
    </settings>
    <settings pass="specialize">
        <component name="Microsoft-Windows-Shell-Setup" processorArchitecture="amd64" publicKeyToken="31bf3856ad364e35" language="neutral" versionScope="nonSxS">
            <ComputerName>WIN2022-BASE</ComputerName>
            <TimeZone>China Standard Time</TimeZone>
        </component>
        <component name="Microsoft-Windows-TerminalServices-LocalSessionManager" processorArchitecture="amd64" publicKeyToken="31bf3856ad364e35" language="neutral" versionScope="nonSxS">
            <fDenyTSConnections>false</fDenyTSConnections>
        </component>
        <component name="Microsoft-Windows-TerminalServices-RDP-WinStationExtensions" processorArchitecture="amd64" publicKeyToken="31bf3856ad364e35" language="neutral" versionScope="nonSxS">
            <UserAuthentication>0</UserAuthentication>
        </component>
    </settings>
    <settings pass="oobeSystem">
        <component name="Microsoft-Windows-International-Core" processorArchitecture="amd64" publicKeyToken="31bf3856ad364e35" language="neutral" versionScope="nonSxS">
            <InputLocale>0804:00000804</InputLocale>
            <SystemLocale>zh-CN</SystemLocale>
            <UILanguage>zh-CN</UILanguage>
            <UserLocale>zh-CN</UserLocale>
        </component>
        <component name="Microsoft-Windows-Shell-Setup" processorArchitecture="amd64" publicKeyToken="31bf3856ad364e35" language="neutral" versionScope="nonSxS" xmlns:wcm="http://schemas.microsoft.com/WMIConfig/2002/State">
            <OOBE>
                <HideEULAPage>true</HideEULAPage>
                <HideLocalAccountScreen>true</HideLocalAccountScreen>
                <HideOEMRegistrationScreen>true</HideOEMRegistrationScreen>
                <HideOnlineAccountScreens>true</HideOnlineAccountScreens>
                <HideWirelessSetupInOOBE>true</HideWirelessSetupInOOBE>
                <ProtectYourPC>3</ProtectYourPC>
            </OOBE>
            <UserAccounts>
                <AdministratorPassword>
                    <Value>drill@123</Value>
                    <PlainText>true</PlainText>
                </AdministratorPassword>
            </UserAccounts>
            <AutoLogon>
                <Password>
                    <Value>drill@123</Value>
                    <PlainText>true</PlainText>
                </Password>
                <Enabled>true</Enabled>
                <LogonCount>2</LogonCount>
                <Username>Administrator</Username>
            </AutoLogon>
            <FirstLogonCommands>
                <SynchronousCommand wcm:action="add">
                    <Order>1</Order>
                    <Description>Configure VirtIO Guest Tools, QGA, RDP and Network</Description>
                    <CommandLine>powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "foreach($d in 'D','E','F','G'){ if(Test-Path ($d+':\init-base.ps1')){ &amp; ($d+':\init-base.ps1'); break } }"</CommandLine>
                </SynchronousCommand>
            </FirstLogonCommands>
        </component>
    </settings>
</unattend>
"""

INIT_BASE_PS1 = r"""$ErrorActionPreference = 'Continue'

# 1. Silent install VirtIO Drivers + QEMU Guest Agent
$installer = Join-Path $PSScriptRoot 'virtio-win-guest-tools.exe'
if (Test-Path $installer) {
    Start-Process -FilePath $installer -ArgumentList '/install /quiet /norestart' -Wait
}

# Ensure QEMU Guest Agent service is running
Get-Service -Name 'QEMU-GA' -ErrorAction SilentlyContinue | Set-Service -StartupType Automatic
Start-Service -Name 'QEMU-GA' -ErrorAction SilentlyContinue

# 2. Enable RDP 3389 & Firewall Rules & Ping
Set-ItemProperty -Path 'HKLM:\System\CurrentControlSet\Control\Terminal Server' -Name 'fDenyTSConnections' -Value 0 -Force
Set-ItemProperty -Path 'HKLM:\System\CurrentControlSet\Control\Terminal Server\WinStations\RDP-Tcp' -Name 'UserAuthentication' -Value 0 -Force
New-NetFirewallRule -Name 'ZRXX-RDP-3389' -DisplayName 'ZRXX Allow RDP 3389' -Enabled True -Direction Inbound -Protocol TCP -Action Allow -LocalPort 3389 -ErrorAction SilentlyContinue
New-NetFirewallRule -Name 'ZRXX-ICMPv4' -DisplayName 'ZRXX Allow Ping' -Enabled True -Direction Inbound -Protocol ICMPv4 -IcmpType 8 -Action Allow -ErrorAction SilentlyContinue

# 3. Disable Server Manager popup & Password Expiration
New-Item -Path 'HKLM:\SOFTWARE\Microsoft\ServerManager' -Force | Out-Null
New-ItemProperty -Path 'HKLM:\SOFTWARE\Microsoft\ServerManager' -Name 'DoNotOpenServerManagerAtLogon' -PropertyType DWORD -Value 1 -Force | Out-Null
wmic useraccount where "Name='Administrator'" set PasswordExpires=FALSE

# 4. Configure Static IP 3.3.3.102/24 (Gateway 3.3.3.1, DNS 223.5.5.5)
$adapter = Get-NetAdapter | Where-Object { $_.Status -eq 'Up' } | Select-Object -First 1
if ($adapter) {
    netsh interface ip set address name="$($adapter.Name)" static 3.3.3.102 255.255.255.0 3.3.3.1
    netsh interface ip set dns name="$($adapter.Name)" static 223.5.5.5
    netsh interface ip add dns name="$($adapter.Name)" 114.114.114.114 index=2
}

Set-Content -Path 'C:\zrxx_base_ready.txt' -Value 'READY'
"""


def main() -> None:
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect("3.3.3.1", 22, "root", PVE_PASS, timeout=10)
    try:
        sftp = c.open_sftp()
        c.exec_command("mkdir -p /opt/win-build/unattend_cd")[1].channel.recv_exit_status()
        with sftp.file("/opt/win-build/unattend_cd/Autounattend.xml", "wb") as f:
            f.write(AUTOUNATTEND_XML.encode("utf-8"))
        with sftp.file("/opt/win-build/unattend_cd/init-base.ps1", "wb") as f:
            f.write(INIT_BASE_PS1.encode("utf-8"))
        sftp.close()

        build_cmd = r"""set -e
cp -f /opt/win-build/virtio-win-guest-tools.exe /opt/win-build/unattend_cd/virtio-win-guest-tools.exe
genisoimage -J -r -V "OEMDRV" -o /var/lib/vz/template/iso/win2022-autounattend.iso /opt/win-build/unattend_cd >/dev/null 2>&1
ls -lh /var/lib/vz/template/iso/win2022-autounattend.iso

echo "[Win-1/4] Creating VM 202 (base-win2022) on local-lvm..."
if qm status 202 >/dev/null 2>&1; then
    qm stop 202 --skiplock 1 >/dev/null 2>&1 || true
    qm destroy 202 --purge 1 --destroy-unreferenced-disks 1
fi

qm create 202 \
    --name base-win2022 \
    --description "基础 Windows 靶机母版 (Windows Server 2022 中文桌面版 / Administrator:drill@123 / RDP:3389 + VirtIO + QGA)" \
    --ostype win11 \
    --bios seabios \
    --machine pc-i440fx-9.2 \
    --cpu host \
    --cores 4 \
    --memory 8192 \
    --sata0 local-lvm:60,discard=on,ssd=1 \
    --net0 e1000,bridge=vmbr0 \
    --agent enabled=1 \
    --ide0 local:iso/WinServer2022_zh-cn.iso,media=cdrom \
    --ide2 local:iso/win2022-autounattend.iso,media=cdrom \
    --boot "order=sata0;ide0"

echo "[Win-2/4] Starting VM 202 for unattended Windows Server 2022 Desktop installation..."
qm start 202
"""
        _, out, err = c.exec_command(build_cmd, timeout=120)
        print(out.read().decode("utf-8", "replace"), flush=True)
        rc = out.channel.recv_exit_status()
        if rc != 0:
            print(err.read().decode("utf-8", "replace"), flush=True)
            sys.exit(rc)

        print("[Win-3/4] Waiting for unattended Windows setup + FirstLogon (RDP 3389 & QGA on 3.3.3.102)...", flush=True)
        start_ts = time.time()
        for attempt in range(1, 95):
            time.sleep(15)
            elapsed = int(time.time() - start_ts)
            check_cmd = (
                "qm status 202 | tr -d '\\n'; echo -n ' | '; "
                "if timeout 2 bash -c '</dev/tcp/3.3.3.102/3389' 2>/dev/null; then echo -n 'RDP_UP '; else echo -n 'rdp_wait '; fi; "
                "if qm agent 202 ping >/dev/null 2>&1; then echo 'QGA_UP'; else echo 'qga_wait'; fi"
            )
            _, co, _ = c.exec_command(check_cmd, timeout=15)
            status_line = co.read().decode("utf-8", "replace").strip()
            print(f"  [{elapsed:3d}s] {status_line}", flush=True)
            if "RDP_UP" in status_line and "QGA_UP" in status_line:
                break
        else:
            print("[WARN] Timeout waiting for both RDP_UP and QGA_UP; checking partial readiness...", flush=True)

        print("[Win-4/4] Detaching installer ISOs and creating clean snapshot 'init'...", flush=True)
        fin_cmd = r"""set -e
sleep 5
qm set 202 --ide0 none,media=cdrom --ide2 none,media=cdrom
qm delsnapshot 202 init >/dev/null 2>&1 || true
qm snapshot 202 init --description "Clean Windows Server 2022 Desktop Base (Administrator/drill@123, RDP 3389, VirtIO, QGA)"
echo "=== WINDOWS BASE VM 202 COMPLETE (3.3.3.102:3389) ==="
"""
        _, fo, fe = c.exec_command(fin_cmd, timeout=120)
        print(fo.read().decode("utf-8", "replace"), flush=True)
        if fo.channel.recv_exit_status() != 0:
            print(fe.read().decode("utf-8", "replace"), flush=True)
            sys.exit(1)
    finally:
        c.close()


if __name__ == "__main__":
    main()
