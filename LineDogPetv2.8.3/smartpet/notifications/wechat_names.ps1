# Dot-sourced by watch.ps1. No input, files, chat-body capture, or network calls.
Add-Type -AssemblyName System.Drawing
Add-Type -ReferencedAssemblies System.Drawing @'
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Security.Cryptography;
using System.Runtime.InteropServices;
public sealed class PetNameRow {
 public byte[] Image;
 public string Signature;
}
public sealed class PetNameFrame {
 public string State;
 public PetNameRow[] Rows=new PetNameRow[0];
}
public static class PetWechatNames {
 [StructLayout(LayoutKind.Sequential)] struct RECT { public int Left,Top,Right,Bottom; }
 [DllImport("user32.dll")] static extern bool GetClientRect(IntPtr h,out RECT r);
 [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr h,IntPtr dc,uint flags);
 [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
 [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
 [DllImport("user32.dll")] static extern uint GetDpiForWindow(IntPtr h);
 [DllImport("user32.dll")] static extern IntPtr SetThreadDpiAwarenessContext(IntPtr context);
 static byte[] Png(Bitmap image) {
  using(MemoryStream stream=new MemoryStream()){image.Save(stream,ImageFormat.Png);return stream.ToArray();}
 }
 static string Hash(byte[] bytes) {
  using(SHA256 hash=SHA256.Create()){return Convert.ToBase64String(hash.ComputeHash(bytes));}
 }
 public static PetNameFrame Capture(IntPtr hwnd) {
  PetNameFrame frame=new PetNameFrame();
  if(IsIconic(hwnd)||!IsWindowVisible(hwnd)){frame.State="window-hidden";return frame;}
  IntPtr previous=SetThreadDpiAwarenessContext(new IntPtr(-4));
  try {
   RECT r;if(!GetClientRect(hwnd,out r)){frame.State="capture-failed";return frame;}
   double scale=GetDpiForWindow(hwnd)/96.0;
   // Weixin 4.x default sidebar: app rail 60, conversation list 160 logical px.
   // The clipped DC cannot contain the right-hand message pane.
   if(scale<=0||r.Right/scale<650||r.Bottom/scale<400){frame.State="layout-unsupported";return frame;}
   int left=(int)Math.Round(60*scale),top=(int)Math.Round(80*scale);
   int width=(int)Math.Round(160*scale),height=r.Bottom-top-(int)Math.Round(45*scale);
   List<PetNameRow> rows=new List<PetNameRow>();
   using(Bitmap prefix=new Bitmap(left+width,top+height,PixelFormat.Format32bppArgb)) {
    bool ok;
    using(Graphics g=Graphics.FromImage(prefix)) {
     g.Clear(Color.Magenta);IntPtr dc=g.GetHdc();
     try{ok=PrintWindow(hwnd,dc,3);}
     finally{g.ReleaseHdc(dc);}
    }
    if(!ok){frame.State="capture-failed";return frame;}
    using(Bitmap bitmap=prefix.Clone(new Rectangle(left,top,width,height),PixelFormat.Format32bppArgb)) {
    // Unread badges extend beyond the avatar's right edge. Avatar colours alone
    // must not qualify as an unread indicator.
    // Stop before the name column: a red emoji in a nickname is not a badge.
    int detectLeft=(int)Math.Round(52*scale),detectRight=(int)Math.Round(59*scale);
    int x1=(int)Math.Round(46*scale),x2=(int)Math.Round(60*scale);
    int[] red=new int[height];
    for(int y=0;y<height;y++)for(int x=detectLeft;x<detectRight;x++) {
     Color c=bitmap.GetPixel(x,y);
     if(c.R>180&&c.G<125&&c.B<145&&c.R>c.G*1.6&&c.R>c.B*1.4)red[y]++;
    }
    for(int y=0;y<height;y++) {
     if(red[y]<Math.Max(2,(int)scale))continue;
     int begin=y,last=y;
     while(++y<height){if(red[y]>=Math.Max(2,(int)scale))last=y;else if(y-last>2*scale)break;}
     int span=last-begin+1;
     if(span<4*scale||span>24*scale)continue;
     int centre=(begin+last)/2;
     int nameTop=Math.Max(0,centre-(int)Math.Round(5*scale));
     int nameLeft=(int)Math.Round(53*scale);
     int nameHeight=Math.Min((int)Math.Round(24*scale),height-nameTop);
     if(nameHeight<8*scale)continue;
     using(Bitmap name=bitmap.Clone(new Rectangle(nameLeft,nameTop,width-nameLeft,nameHeight),PixelFormat.Format32bppArgb))
     using(Bitmap badge=bitmap.Clone(new Rectangle(x1,begin,x2-x1,span),PixelFormat.Format32bppArgb)) {
      Color background=bitmap.GetPixel(width-2,nameTop);
      for(int ny=0;ny<name.Height;ny++)for(int nx=0;nx<Math.Min(name.Width,(int)(14*scale));nx++) {
       Color c=name.GetPixel(nx,ny);
       if(c.R>180&&c.G<125&&c.B<145&&c.R>c.G*1.6&&c.R>c.B*1.4)name.SetPixel(nx,ny,background);
      }
      byte[] image=Png(name);
      rows.Add(new PetNameRow{Image=image,Signature=Hash(image)+"|"+Hash(Png(badge))});
     }
     if(rows.Count>=12)break;
    }
    }
   }
   frame.State="ready";frame.Rows=rows.ToArray();return frame;
  } catch {frame.State="capture-failed";return frame;}
  finally {SetThreadDpiAwarenessContext(previous);}
 }
}
'@
$script:WechatHistory=New-Object 'System.Collections.Generic.List[object]'
$script:WechatFrame=$null
$script:WechatOcr=$null
function Update-WechatNames($windows) {
 $script:WechatFrame=$null
 if(-not $config.wechat_names){return}
 $targets=@($windows | Where-Object {$_.process -in @('Weixin','WeChat') -and $_.title -in @('微信','WeChat','Weixin')} | Sort-Object visible -Descending)
 foreach($target in $targets){
  $script:WechatFrame=[PetWechatNames]::Capture($target.handle)
  if($script:WechatFrame.State -eq 'ready'){break}
 }
 if(-not $script:WechatFrame){return}
 $now=[DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()/1000.0
 if($script:WechatFrame.State -eq 'ready'){
  $script:WechatHistory.Add(@{time=$now;keys=@($script:WechatFrame.Rows | ForEach-Object {$_.Signature})})
 }
 while($script:WechatHistory.Count -gt 0 -and $script:WechatHistory[0].time -lt $now-10){$script:WechatHistory.RemoveAt(0)}
}
function Await-PetWinRT($operation,[Type]$resultType) {
 $method=[System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {$_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'} | Select-Object -First 1
 $task=$method.MakeGenericMethod($resultType).Invoke($null,@($operation))
 if(-not $task.Wait(4000)){throw 'OCR timeout'}
 return $task.Result
}
function Read-WechatName([byte[]]$image) {
 if(-not $script:WechatOcr){
  Add-Type -AssemblyName System.Runtime.WindowsRuntime
  $engine=[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
  $language=$engine::AvailableRecognizerLanguages | Where-Object {$_.LanguageTag -like 'zh*'} | Select-Object -First 1
  if(-not $language){throw 'Chinese OCR language unavailable'}
  $script:WechatOcr=$engine::TryCreateFromLanguage($language)
 }
 $memory=New-Object IO.MemoryStream(,$image)
 $stream=$null;$bitmap=$null
 try{
  $stream=[System.IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream($memory)
  $decoder=Await-PetWinRT ([Windows.Graphics.Imaging.BitmapDecoder,Windows.Foundation,ContentType=WindowsRuntime]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
  $bitmap=Await-PetWinRT ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap,Windows.Foundation,ContentType=WindowsRuntime])
  $result=Await-PetWinRT ($script:WechatOcr.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult,Windows.Foundation,ContentType=WindowsRuntime])
  $text=($result.Lines | ForEach-Object {$_.Text}) -join ' '
  $text=$text -replace '(?<=[\p{IsCJKUnifiedIdeographs}])\s+(?=[\p{IsCJKUnifiedIdeographs}])',''
  # The right edge of a name row may also contain its timestamp.
  $text=$text -replace '\s*(?:\d{1,2}\s*[:：]\s*\d{2}|昨天|前天|星期[一二三四五六日天]|\d{1,2}/\d{1,2}|\d{1,2}月\d{1,2}日)\s*$',''
  return $text.Trim()
 }finally{
  if($bitmap){$bitmap.Dispose()};if($stream){$stream.Dispose()};$memory.Dispose()
 }
}
function Get-WechatNameReply($request) {
 $reply=@{request=[string]$request.request;app='微信';sender='';status='window-unavailable'}
 if(-not $config.wechat_names){$reply.status='disabled';return $reply}
 if(-not $script:WechatFrame){return $reply}
 $reply.status=$script:WechatFrame.State
 if($reply.status -ne 'ready'){return $reply}
 $previous=$script:WechatHistory | Where-Object {$_.time -le ([double]$request.time-0.4)} | Select-Object -Last 1
 if(-not $previous){$reply.status='baseline-needed';return $reply}
 $changed=@($script:WechatFrame.Rows | Where-Object {$previous.keys -notcontains $_.Signature})
 if($changed.Count -ne 1){$reply.status=if($changed.Count -eq 0){'no-new-unread'}else{'ambiguous'};return $reply}
 try{
  $name=Read-WechatName $changed[0].Image
  if($name -and $name.Length -le 40){$reply.sender=$name;$reply.status='recognized'}else{$reply.status='text-unavailable'}
 }catch{$reply.status='ocr-unavailable'}
 return $reply
}
