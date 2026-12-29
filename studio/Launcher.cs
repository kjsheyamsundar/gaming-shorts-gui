using System;
using System.Windows.Forms;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading;
using System.IO.Pipes;
using System.Text;
[assembly: System.Reflection.AssemblyTitle("Squid Studio")]
[assembly: System.Reflection.AssemblyProduct("Squid Studio")]
[assembly: System.Reflection.AssemblyVersion("0.1.2.0")]
class Studio:ApplicationContext{
 [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h,int how);
 [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
 [DllImport("user32.dll")] static extern IntPtr FindWindow(string cls,string title);
 [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")] static extern int GetWindowText(IntPtr h,StringBuilder b,int n);
 NotifyIcon tray=new NotifyIcon(); Process p;
 System.Windows.Forms.Timer timer=new System.Windows.Forms.Timer();
 static string root=AppDomain.CurrentDomain.BaseDirectory,name="GamingShortsStudio01"+System.Security.Principal.WindowsIdentity.GetCurrent().User.Value;
 void Send(string s){try{p.StandardInput.WriteLine(s);p.StandardInput.Flush();}catch{}}
 IntPtr hidden;
 void Open(){
 IntPtr h=hidden!=IntPtr.Zero?hidden:FindWindow("Chrome_WidgetWin_1","Squid Studio");
 if(h!=IntPtr.Zero&&Valid(h)){ShowWindow(h,9);SetForegroundWindow(h);hidden=IntPtr.Zero;Send("REFRESH");}else Send("OPEN");
 }
 bool Valid(IntPtr h){var b=new StringBuilder(300);GetWindowText(h,b,300);return b.ToString().StartsWith("Squid Studio");}
 void Bubble(string s){tray.ShowBalloonTip(5000,"Squid Studio",s,ToolTipIcon.Info);}
 Studio(string file){
 var si=new ProcessStartInfo(Path.Combine(root,@"runtime\python.exe"),"-B app\\server.py"+(file==""?"":" \""+file+"\""));
 si.WorkingDirectory=root;si.CreateNoWindow=true;si.UseShellExecute=false;si.RedirectStandardInput=true;si.RedirectStandardOutput=true;si.RedirectStandardError=true;si.EnvironmentVariables["PYTHONIOENCODING"]="utf-8";
 si.EnvironmentVariables["PATH"]=Path.Combine(root,"tools")+";"+Environment.SystemDirectory+";"+Environment.SystemDirectory+@"\WindowsPowerShell\v1.0";
 var dispatch=new Control();var hwnd=dispatch.Handle;
 p=Process.Start(si);
 tray.Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);tray.Text="Squid Studio";tray.Visible=true;
 var menu=new ContextMenuStrip();
 menu.Items.Add("Open Squid Studio",null,(s,e)=>Open());
 menu.Items.Add("Stop monitoring and auto uploads",null,(s,e)=>Send("STOP"));
 menu.Items.Add("Exit Squid Studio",null,(s,e)=>Send("EXIT"));
 tray.ContextMenuStrip=menu;tray.DoubleClick+=(s,e)=>Open();
 p.OutputDataReceived+=(s,e)=>{var t=e.Data;if(t==null)return;
 dispatch.BeginInvoke((Action)(()=>{if(t.StartsWith("NOTICE "))Bubble(t.Substring(7));
 if(t=="HIDE"){var h=GetForegroundWindow();if(Valid(h)){hidden=h;ShowWindow(h,0);}else Bubble("Close the window to keep Studio in the tray.");}}));};
 p.ErrorDataReceived+=(s,e)=>{if(e.Data!=null)Debug.WriteLine(e.Data);};
 p.BeginOutputReadLine();p.BeginErrorReadLine();
 timer.Interval=500;timer.Tick+=(s,e)=>{if(p.HasExited){timer.Stop();tray.Visible=false;tray.Dispose();if(hidden!=IntPtr.Zero&&Valid(hidden))ShowWindow(hidden,9);if(p.ExitCode!=0)MessageBox.Show("Studio could not start. Extract the entire package and check Microsoft Edge is installed.");ExitThread();}};
 timer.Start();
 var listen=new Thread(()=>{while(true){try{using(var pipe=new NamedPipeServerStream(name,PipeDirection.In,1)){pipe.WaitForConnection();var t=new StreamReader(pipe).ReadLine();if(t!=null&&Path.IsPathRooted(t)&&t.EndsWith(".mp4",StringComparison.OrdinalIgnoreCase)&&!t.StartsWith(@"\\")&&File.Exists(t))Send("FILE "+t);else dispatch.BeginInvoke((Action)Open);}}catch{Thread.Sleep(500);}}});
 listen.IsBackground=true;listen.Start();
 }
 [STAThread]static void Main(string[] args){
 bool created;
 using(var mu=new Mutex(true,@"Local\"+name,out created)){
 string file=args.Length==1&&args[0].EndsWith(".mp4",StringComparison.OrdinalIgnoreCase)&&File.Exists(args[0])?Path.GetFullPath(args[0]):"";
 if(!created){try{using(var pipe=new NamedPipeClientStream(".",name,PipeDirection.Out)){pipe.Connect(1000);using(var w=new StreamWriter(pipe))w.WriteLine(file);}}catch{}return;}
 Application.EnableVisualStyles();Application.Run(new Studio(file));GC.KeepAlive(mu);
 }}
}
