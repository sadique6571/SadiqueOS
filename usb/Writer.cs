using System;
using System.IO;
using System.Management;
using System.Linq;
using System.Drawing;
using System.Windows.Forms;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using Microsoft.Win32.SafeHandles;

class Writer : Form {
    class Drive {
        public int number;
        public long bytes;
        public string id, name;
        public List<string> volumes=new List<string>();
        public override string ToString(){
            return String.Format("Disk {0}    {1}    {2:0.0} GB    {3}",number,name,bytes/1e9,"");
        }
    }
    const string scope=@"\\.\root\Microsoft\Windows\Storage";
    static bool Safe(int bus,int index,bool boot,bool system,bool offline,bool ro,long size,string id){
        return bus==7 && index>0 && !boot && !system && !offline && !ro &&
            size>=1000000000 && size<=260000000000 && !String.IsNullOrWhiteSpace(id);
    }
    static IEnumerable<Drive> Devices(){
        using(var query=new ManagementObjectSearcher(scope,"SELECT * FROM MSFT_Disk"))
        foreach(ManagementObject m in query.Get()){
            var d=new Drive{number=Convert.ToInt32(m["Number"]),bytes=Convert.ToInt64(m["Size"]),
                id=Convert.ToString(m["UniqueId"])+"|"+m["Path"], name=Convert.ToString(m["FriendlyName"])};
            if(!Safe(Convert.ToInt32(m["BusType"]),d.number,(bool)m["IsBoot"],(bool)m["IsSystem"],
                (bool)m["IsOffline"],(bool)m["IsReadOnly"],d.bytes,Convert.ToString(m["UniqueId"])) ||
                Convert.ToInt32(m["LogicalSectorSize"])!=512 || String.IsNullOrEmpty(Convert.ToString(m["Path"]))) continue;
            bool ok=true;
            using(var parts=new ManagementObjectSearcher(scope,"SELECT * FROM MSFT_Partition WHERE DiskNumber="+d.number))
            foreach(ManagementObject part in parts.Get()){
                if((bool)part["IsBoot"] || (bool)part["IsSystem"]) ok=false;
                string[] paths=part["AccessPaths"] as string[] ?? new string[0];
                foreach(string path in paths){
                    if(path.StartsWith(@"\\?\Volume{",StringComparison.OrdinalIgnoreCase)) d.volumes.Add(path.TrimEnd('\\'));
                    else if(path.Length==3 && path[1]==':'){
                        if(path.Equals(Path.GetPathRoot(Environment.SystemDirectory),StringComparison.OrdinalIgnoreCase))ok=false;
                        d.name+=" "+path.Substring(0,2);
                    }
                }
            }
            if(ok)yield return d;
        }
    }
    [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)]
    static extern SafeFileHandle CreateFile(string path,uint access,uint share,IntPtr security,uint mode,uint flags,IntPtr template);
    [DllImport("kernel32.dll",SetLastError=true)]
    static extern bool DeviceIoControl(SafeFileHandle h,uint op,IntPtr i,int n,byte[] output,int length,out int returned,IntPtr overlapped);
    static SafeFileHandle OpenDevice(string path){
        var h=CreateFile(path,0xc0000000,3,IntPtr.Zero,3,0x80000000,IntPtr.Zero);
        if(h.IsInvalid)throw new System.ComponentModel.Win32Exception();
        return h;
    }
    static byte[] Control(SafeFileHandle h,uint op,int size){
        int n;
        byte[] data=new byte[size];
        if(!DeviceIoControl(h,op,IntPtr.Zero,0,data,size,out n,IntPtr.Zero))throw new System.ComponentModel.Win32Exception();
        if(n<size)throw new IOException("Incomplete device response");
        return data;
    }
    static void Check(bool valid){if(!valid)throw new IOException("Device or image validation failed. Refresh the USB list and verify the ISO.");}
    static string Digest(Stream s, long length, Action<int> progress,int offset){
        s.Position=0;
        byte[] buffer=new byte[1048576];
        using(var sha=SHA256.Create()){
            for(long pos=0;pos<length;){
                int n=s.Read(buffer,0,(int)Math.Min(buffer.Length,length-pos));
                if(n==0)throw new EndOfStreamException();
                sha.TransformBlock(buffer,0,n,buffer,0);
                pos+=n;
                progress(offset+(int)(25*pos/length));
            }
            sha.TransformFinalBlock(buffer,0,0);
            return BitConverter.ToString(sha.Hash).Replace("-","");
        }
    }
    static void Copy(Stream source,Stream target,Action<int> progress){
        source.Position=target.Position=0;
        byte[] buffer=new byte[1048576];
        int count;
        while((count=source.Read(buffer,0,buffer.Length))>0){
            Check(count%512==0);
            target.Write(buffer,0,count);
            progress(25+(int)(50*source.Position/source.Length));
        }
        target.Flush();
    }
    static void WriteImage(string path,Drive d,Action<int> progress){
        using(var iso=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.Read)){
            Check(iso.Length>67108864 && iso.Length%2048==0 && iso.Length<=d.bytes);
            iso.Position=32769;
            byte[] sig=new byte[5];
            Check(iso.Read(sig,0,5)==5 && System.Text.Encoding.ASCII.GetString(sig)=="CD001");
            string hash=Digest(iso,iso.Length,progress,0);
            string sums=Path.Combine(Path.GetDirectoryName(path),"SHA256SUMS");
            Check(File.ReadLines(sums).Any(line=>line.Length>65 && line.Substring(0,64).Equals(hash,StringComparison.OrdinalIgnoreCase) &&
                line.Substring(64).Trim().TrimStart('*')==Path.GetFileName(path)));
            Func<bool> same=()=>Devices().Any(x=>x.id==d.id && x.number==d.number && x.bytes==d.bytes && x.name==d.name && x.volumes.SequenceEqual(d.volumes));
            Check(same());
            var locks=new List<SafeFileHandle>();
            try{
                using(var raw=OpenDevice(@"\\.\PhysicalDrive"+d.number)){
                    Check(BitConverter.ToInt64(Control(raw,0x7405c,8),0)==d.bytes);
                    Check(same());
                    foreach(string v in d.volumes){
                        var h=OpenDevice(v);
                        locks.Add(h);
                        Check(BitConverter.ToInt32(Control(h,0x2d1080,12),4)==d.number);
                        Control(h,0x90018,0);
                    }
                    foreach(var h in locks)Control(h,0x90020,0);
                    using(var disk=new FileStream(raw,FileAccess.ReadWrite,1048576,false)){
                        Copy(iso,disk,progress);
                        disk.Flush(true);
                        Check(Digest(disk,iso.Length,progress,75)==hash);
                    }
                }
            } finally { foreach(var h in locks)h.Dispose(); }
        }
    }
    string path="";
    bool running;
    ComboBox disks=new ComboBox {DropDownStyle=ComboBoxStyle.DropDownList};
    ProgressBar bar=new ProgressBar();
    Label status=new Label();
    Button file=new Button{Text="Choose SadiqueOS-Compatibility.iso"};
    Button flash=new Button{Text="Write and verify USB"};
    Button scan=new Button{Text="Refresh"};
    void Add(Control c,int y,int w=560,int x=24){
        Controls.Add(c);
        c.SetBounds(x,y,w,38);
        c.BackColor=Color.FromArgb(38,52,104);
        c.ForeColor=Color.White;
    }
    void RefreshList(){
        disks.Items.Clear();
        try{foreach(Drive d in Devices())disks.Items.Add(d);}
        catch(Exception e){MessageBox.Show(e.Message);}
        status.Text=disks.Items.Count==0?"No eligible USB drive. Insert a USB stick and refresh.":"Select a USB drive. All files on it will be lost.";
    }
    Writer(){
        Text="SadiqueOS  /  USB Writer";
        Font=new Font("Segoe UI",10);
        BackColor=Color.FromArgb(13,21,50);
        FormBorderStyle=FormBorderStyle.FixedDialog;
        StartPosition=FormStartPosition.CenterScreen;
        MaximizeBox=false;
        ClientSize=new Size(608,346);
        Add(new Label{Text="  SadiqueOS    /    Compatibility Live USB",TextAlign=ContentAlignment.MiddleLeft},18);
        Add(file,68);
        Add(disks,119,438);
        Add(scan,115,110,474);
        Add(status,166);
        Add(bar,217);
        Add(flash,272);
        flash.BackColor=Color.FromArgb(59,66,200);
        Shown+=(s,e)=>RefreshList();
        FormClosing+=(s,e)=>e.Cancel=running;
        scan.Click+=(s,e)=>RefreshList();
        file.Click+=(s,e)=>{
            using(var dlg=new OpenFileDialog{Filter="SadiqueOS Live|SadiqueOS-Compatibility.iso",CheckFileExists=true}){
                if(dlg.ShowDialog()==DialogResult.OK){
                    path=dlg.FileName;
                    file.Text=Path.GetFileName(path);
                    status.Text="Keep SHA256SUMS in the same folder as the ISO.";
                }
            }
        };
        flash.Click+=async(s,e)=>{
            var d=disks.SelectedItem as Drive;
            if(d==null || Path.GetFileName(path)!="SadiqueOS-Compatibility.iso"){
                MessageBox.Show("Choose the Compatibility ISO and a USB drive first.");return;
            }
            if(MessageBox.Show("Erase all data on this USB?"+Environment.NewLine+d+Environment.NewLine+path,
              "Confirm USB erase",MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)!=DialogResult.Yes)return;
            running=true;
            flash.Enabled=scan.Enabled=file.Enabled=disks.Enabled=false;
            bar.Value=0;
            try{
                int last=-1;
                await System.Threading.Tasks.Task.Run(()=>WriteImage(path,d,v=>{
                    if(v==last)return;
                    last=v;
                    Invoke(new Action(()=>{bar.Value=v;status.Text=(v<25?"Checking ISO":v<75?"Writing USB":"Verifying USB")+"   "+v+"%";}));
                }));
                status.Text="Verified. Safely remove the USB. Cancel any Windows format prompt.";
            }catch(Exception ex){status.Text="USB not verified.";MessageBox.Show(ex.Message);}
            finally{running=false;flash.Enabled=scan.Enabled=file.Enabled=disks.Enabled=true;disks.SelectedIndex=-1;}
        };
    }
    [STAThread] static int Main(string[] args){
        if(args.Length>0){
            try{
                Check(Safe(7,2,false,false,false,false,8000000000,"TEST"));
                Check(!Safe(7,0,false,false,false,false,8000000000,"TEST"));
                Check(!Safe(7,2,true,false,false,false,8000000000,"TEST"));
                Check(!Safe(7,2,false,true,false,false,8000000000,"TEST"));
                Check(!Safe(17,2,false,false,false,false,8000000000,"TEST"));
                var data=new byte[2099200];new Random(123).NextBytes(data);
                var src=new MemoryStream(data);var dest=new MemoryStream();
                Copy(src,dest,x=>{});
                string hash=Digest(src,src.Length,x=>{},0);
                Check(Digest(dest,src.Length,x=>{},75)==hash);
                dest.Position=0;dest.WriteByte((byte)(data[0]^1));
                Check(Digest(dest,src.Length,x=>{},75)!=hash);
                Devices().ToList();
                return 0;
            }catch(Exception e){Console.Error.WriteLine(e);return 1;}
        }
        Application.EnableVisualStyles();Application.Run(new Writer());return 0;
    }
}
