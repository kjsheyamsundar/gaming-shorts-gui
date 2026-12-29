using System;
using System.IO;
using System.IO.Compression;
using System.Windows.Forms;
using System.Diagnostics;
using Microsoft.Win32;
using System.Security.Cryptography;
using System.Linq;
using System.Reflection;
[assembly: AssemblyTitle("Squid Studio Setup")]
[assembly: AssemblyProduct("Squid Studio")]
[assembly: AssemblyVersion("0.1.2.0")]
class Setup {
 const string title="Squid Studio",exe="SquidStudio.exe",key=@"Software\Microsoft\Windows\CurrentVersion\Uninstall\GamingShortsStudio";
 static string me=Assembly.GetExecutingAssembly().Location;
 static string dest=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs",title);
 static string un="Uninstall.exe";
 static string[] links={Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),Environment.GetFolderPath(Environment.SpecialFolder.Programs)};
 static string[] manifest=new StreamReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("files")).ReadToEnd().Replace("\r","").Split(new[]{'\n'},StringSplitOptions.RemoveEmptyEntries);
 static string hash(string path){using(var f=File.OpenRead(path))using(var sha=SHA256.Create())return BitConverter.ToString(sha.ComputeHash(f)).Replace("-","").ToLowerInvariant();}
 static void check(string folder){
 for(DirectoryInfo d=new DirectoryInfo(folder);d!=null;d=d.Parent)if(d.Exists&&(d.Attributes&FileAttributes.ReparsePoint)!=0)throw new Exception("Choose a local, non-linked program directory.");
 }
 static void shortcuts(bool remove){
 dynamic w=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
 foreach(string path in links){
 string file=Path.Combine(path,title+".lnk");
 dynamic link=w.CreateShortcut(file);
 string target=Path.Combine(dest,exe);
 if(remove){if(File.Exists(file)&&link.TargetPath==target)File.Delete(file);}
 else{if(File.Exists(file)&&link.TargetPath!=target)continue;link.TargetPath=target;link.WorkingDirectory=dest;link.IconLocation=target+",0";link.Save();}
 }}
 static void install(bool test){
 if(!test && Registry.CurrentUser.OpenSubKey(key)!=null)throw new Exception("A previous version is installed. Remove it from Installed apps before a fresh install. Your data stays in place.");
 if(Directory.Exists(dest))throw new Exception("Studio folder already exists. Uninstall the previous version first. Your data stays in place.");
 check(dest);
 string tmp=Path.GetTempFileName(),stage=dest+"-"+Guid.NewGuid().ToString("N");
 try{
 using(var src=File.OpenRead(me))using(var zip=File.Create(tmp)){
 src.Seek(-PAYLOADL,SeekOrigin.End);src.CopyTo(zip);}
 if(hash(tmp)!="DIGEST")throw new Exception("Package verification failed.");
 ZipFile.ExtractToDirectory(tmp,stage);
 using(var src=File.OpenRead(me))using(var stub=File.Create(Path.Combine(stage,un))){
 byte[] data=new byte[(int)(src.Length-PAYLOADL)];src.Read(data,0,data.Length);stub.Write(data,0,data.Length);}
 Directory.Move(stage,dest);
 if(test)return;
 using(var k=Registry.CurrentUser.CreateSubKey(key)){
 k.SetValue("DisplayName",title);k.SetValue("DisplayVersion","0.1.2");k.SetValue("DisplayIcon",Path.Combine(dest,exe));k.SetValue("UninstallString","\""+Path.Combine(dest,un)+"\" --uninstall");}
 shortcuts(false);
 }finally{File.Delete(tmp);}
 }
 static void remove(bool test){
 check(dest);
 if(!File.Exists(Path.Combine(dest,un)))throw new Exception("Studio installation not found.");
 if(!test){
 shortcuts(true);
 using(var run=Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Run",true)){
 if(run!=null&&(string)run.GetValue("GamingShortsStudio")=="\""+Path.Combine(dest,exe)+"\"")run.DeleteValue("GamingShortsStudio",false);}
 string menu=@"Software\Classes\SystemFileAssociations\.mp4\shell\GamingShortsStudio";
 var sub=Registry.CurrentUser.OpenSubKey(menu+@"\command");if(sub!=null&&(string)sub.GetValue("")=="\""+Path.Combine(dest,exe)+"\" \"%1\"")Registry.CurrentUser.DeleteSubKeyTree(menu,false);
 }
 foreach(string line in manifest){
 string file=Path.Combine(dest,line.Substring(65));check(Path.GetDirectoryName(file));
 if(File.Exists(file)&&(File.GetAttributes(file)&FileAttributes.ReparsePoint)==0&&hash(file)==line.Substring(0,64))File.Delete(file);}
 File.Delete(Path.Combine(dest,un));
 foreach(string dir in manifest.Select(l=>Path.GetDirectoryName(Path.Combine(dest,l.Substring(65)))).Distinct().OrderByDescending(d=>d.Length)){
 string path=dir;
 while(path.Length>=dest.Length&&Directory.Exists(path)&&!Directory.EnumerateFileSystemEntries(path).Any()){Directory.Delete(path);path=Path.GetDirectoryName(path);}
 }
 if(!test)Registry.CurrentUser.DeleteSubKeyTree(key,false);
 }
 [STAThread]static int Main(string[] args){
 bool test=args.Length==1&&args[0]=="--test";
 try{
 if(test){dest=Path.Combine(Path.GetDirectoryName(me),"check-"+Guid.NewGuid().ToString("N"));install(true);File.WriteAllText(Path.Combine(dest,"keep.txt"),"sample");remove(true);if(File.Exists(Path.Combine(dest,exe))||!File.Exists(Path.Combine(dest,"keep.txt")))throw new Exception("Uninstall check failed");return 0;}
 bool uninstall=Path.GetFileName(me).Equals(un,StringComparison.OrdinalIgnoreCase)||args.Contains("--uninstall");
 bool removing=args.Contains("--remove")&&Path.GetFileName(me).StartsWith("GST-remove-");
 if(Process.GetProcessesByName("GamingShortsStudio").Length!=0 || Process.GetProcessesByName("SquidStudio").Length!=0)throw new Exception("Exit Squid Studio from the tray first.");
 if(removing){System.Threading.Thread.Sleep(1200);remove(false);MessageBox.Show("Squid Studio removed. Your settings and recordings were kept.");return 0;}
 if(MessageBox.Show(uninstall?"Remove Squid Studio and its shortcuts? Settings, queue and media will be kept.":"Install Squid Studio for this user?\n\n"+dest+"\n\nIncludes desktop and Start menu shortcuts. No automatic uploads or startup will be enabled.",title,MessageBoxButtons.OKCancel)!=DialogResult.OK)return 0;
 if(uninstall){string temp=Path.Combine(Path.GetTempPath(),"GST-remove-"+Guid.NewGuid()+".exe");File.Copy(me,temp);Process.Start(temp,"--remove");}
 else{install(false);MessageBox.Show("Installed. Launch Squid Studio from your desktop.",title);}
 return 0;
 }catch(Exception ex){if(test)File.WriteAllText(me+".error",ex.ToString());else MessageBox.Show(ex.Message,title);return 1;}
 }
}
