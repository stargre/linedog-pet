# Runs in a separate process. Only toast subtrees and allowlisted window titles.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
[Console]::InputEncoding = New-Object System.Text.UTF8Encoding($false)
$config = [Console]::ReadLine() | ConvertFrom-Json
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type -AssemblyName System.Windows.Forms
Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public static class PetNotifyNative {
 [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
 [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
 public delegate bool EnumProc(IntPtr h, IntPtr p);
 [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr p);
 [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder b, int n);
 [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetClassName(IntPtr h, StringBuilder b, int n);
 [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint p);
 [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
 [DllImport("kernel32.dll")] static extern IntPtr OpenProcess(uint access, bool inherit, uint pid);
 [DllImport("kernel32.dll", CharSet=CharSet.Unicode)] static extern bool QueryFullProcessImageName(IntPtr process, uint flags, StringBuilder name, ref uint size);
 [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr process);
 public static string ProcessName(uint pid) {
  IntPtr process=OpenProcess(0x1000,false,pid);
  if(process==IntPtr.Zero) return "";
  try {
   uint size=32768; StringBuilder name=new StringBuilder((int)size);
   return QueryFullProcessImageName(process,0,name,ref size) ? System.IO.Path.GetFileNameWithoutExtension(name.ToString()) : "";
  } finally { CloseHandle(process); }
 }

}
'@
if($config.wechat_names){. (Join-Path $PSScriptRoot 'wechat_names.ps1')}
function Get-UnreadCount([string]$text) {
 $matchesUnread=[regex]::Matches($text,'(?i)(?:^[\[(（【]\s*(\d+)\+?\s*[\])）】]|(?:TIM|QQ|微信|WeChat|Weixin)\s*[\[(（【]\s*(\d+)\+?\s*[\])）】]|(\d+)\+?\s*(?:条)?\s*(?:新消息|未读|unread|new messages?))')
 $maximum=0
 foreach($m in $matchesUnread){foreach($g in @($m.Groups[1],$m.Groups[2],$m.Groups[3])){if($g.Success){$n=0;if([int]::TryParse($g.Value,[ref]$n)){$maximum=[Math]::Max($maximum,[Math]::Min($n,999999))}}}}
 return $maximum
}
function Get-NotificationLines($handle) {
 $result=New-Object 'System.Collections.Generic.List[string]'
 if(-not $config.sender -and -not $config.preview){return @()}
 try{
  $element=[System.Windows.Automation.AutomationElement]::FromHandle($handle)
  $condition=New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty,[System.Windows.Automation.ControlType]::Text)
  $nodes=$element.FindAll([System.Windows.Automation.TreeScope]::Descendants,$condition)
  for($i=0;$i -lt [Math]::Min(60,$nodes.Count);$i++){
   $name=$nodes[$i].Current.Name
   if($name){$result.Add($name.Substring(0,[Math]::Min(250,$name.Length)))}
  }
 }catch{}
 return @($result.ToArray() | Select-Object -Unique)
}
function Get-NotificationKey([string]$text) {
 $hasher=[System.Security.Cryptography.SHA256]::Create()
 try{return [BitConverter]::ToString($hasher.ComputeHash([Text.Encoding]::UTF8.GetBytes($text)))}finally{$hasher.Dispose()}
}
 $lastProbe=$null
$lastNameRequest=''
while ($true) {
 $processNames=@{}
 $windows = New-Object 'System.Collections.Generic.List[object]'
 $callback = [PetNotifyNative+EnumProc]{
  param($h,$unused)
  try {
   [uint32]$owner = 0
   [void][PetNotifyNative]::GetWindowThreadProcessId($h,[ref]$owner)
   # Query limited public process metadata; .NET process snapshots can omit other apps.
   if(-not $processNames.ContainsKey($owner)){$processNames[$owner]=[PetNotifyNative]::ProcessName($owner)}
   $processName=$processNames[$owner]
   $titleBuffer = New-Object System.Text.StringBuilder 1024
   [void][PetNotifyNative]::GetWindowText($h,$titleBuffer,1024)
   $classBuffer = New-Object System.Text.StringBuilder 256
   [void][PetNotifyNative]::GetClassName($h,$classBuffer,256)
   $windows.Add(@{ handle=$h; process=$processName; title=$titleBuffer.ToString(); class=$classBuffer.ToString(); visible=[PetNotifyNative]::IsWindowVisible($h) })
  } catch {}
  return $true
 }
 [void][PetNotifyNative]::EnumWindows($callback,[IntPtr]::Zero)
 $counts=@{}
 $toasts=New-Object 'System.Collections.Generic.List[object]'
 foreach ($app in $config.apps) { if ($app.enabled) { $counts[$app.name]=0 } }
 foreach ($window in $windows) {
  foreach ($app in $config.apps) {
   if (-not $app.enabled -or $app.processes -notcontains $window.process) { continue }
   $counts[$app.name]=[Math]::Max($counts[$app.name],(Get-UnreadCount $window.title))
   if($window.visible -and $window.class -match 'TXGuiFoundation|Chrome_WidgetWin|Qt.*QWindow') {
    $rect=New-Object PetNotifyNative+RECT
    [void][PetNotifyNative]::GetWindowRect($window.handle,[ref]$rect)
    $width=$rect.Right-$rect.Left;$height=$rect.Bottom-$rect.Top
    $area=[System.Windows.Forms.Screen]::FromHandle($window.handle).WorkingArea
    $atCorner=([Math]::Abs($rect.Right-$area.Right) -lt 80 -and [Math]::Abs($rect.Bottom-$area.Bottom) -lt 160)
    $explicit=($window.title -match '(?i)新消息|消息通知|new message|notification')
    $messenger=($window.process -in @('TIM','QQ','QQNT','WeChat','Weixin'))
    if($width -ge 160 -and $width -le 650 -and $height -ge 60 -and $height -le 420 -and ($explicit -or ($messenger -and $atCorner))) {
     $lines=@(Get-NotificationLines $window.handle)
     $joined=$lines -join ' '
     $key='native-'+$window.handle.ToString()+'-'+(Get-NotificationKey ($window.title+' '+$joined))
     $preview=if($config.preview){$joined.Substring(0,[Math]::Min(200,$joined.Length))}else{''}
     $title=if($config.sender){$window.title}else{''}
     $toasts.Add(@{app=$app.name;key=$key;text=$preview;source='应用提示窗';lines=$lines;title=$title})
    }
   }
  }
  # Read only taskbar/notification-area accessibility labels, never chat controls.
  if($window.visible -and $window.class -in @('Shell_TrayWnd','Shell_SecondaryTrayWnd','NotifyIconOverflowWindow','TopLevelWindowForOverflowXamlIsland')){
   try{
    $bar=[System.Windows.Automation.AutomationElement]::FromHandle($window.handle)
    $icons=$bar.FindAll([System.Windows.Automation.TreeScope]::Descendants,[System.Windows.Automation.Condition]::TrueCondition)
    for($i=0;$i -lt [Math]::Min(250,$icons.Count);$i++){
     $label=$icons[$i].Current.Name
     if(-not $label){continue}
     foreach($app in $config.apps){if($app.enabled){
      $matched=$false
      foreach($keyword in $app.keywords){if($label.IndexOf($keyword,[StringComparison]::OrdinalIgnoreCase) -ge 0){$matched=$true;break}}
      if($matched){$n=Get-UnreadCount $label;if($n -eq 0 -and $label -match '(?i)有新消息|新消息|未读|new messages?|unread'){$n=1};$counts[$app.name]=[Math]::Max($counts[$app.name],$n)}
     }}
    }
   }catch{}
  }
  # Never walk chat windows, the notification center, or the full desktop tree.
  if (-not $window.visible -or $window.process -notin @('ShellExperienceHost','ShellHost','explorer')) { continue }
  if ($window.title -notmatch '(?i)新通知|new notification|notification popup|toast' -and $window.class -notmatch '(?i)toast') { continue }
  try {
   $element=[System.Windows.Automation.AutomationElement]::FromHandle($window.handle)
   $nodes=$element.FindAll([System.Windows.Automation.TreeScope]::Descendants,[System.Windows.Automation.Condition]::TrueCondition)
   $names=New-Object 'System.Collections.Generic.List[string]'
   if ($element.Current.Name) { $names.Add($element.Current.Name) }
   for($i=0;$i -lt [Math]::Min($nodes.Count,100);$i++){
    $name=$nodes[$i].Current.Name
    if($name){$names.Add($name)}
   }
   $text=($names | Select-Object -Unique) -join ' '
   if($text.Length -gt 4096){$text=$text.Substring(0,4096)}
   foreach($app in $config.apps){
    if(-not $app.enabled){continue}
    $matched=$false
    foreach($keyword in $app.keywords){
     if($text.IndexOf($keyword,[StringComparison]::OrdinalIgnoreCase) -ge 0){$matched=$true;break}
    }
    if($matched){
     $key=Get-NotificationKey $text
     $preview=if($config.preview){$text.Substring(0,[Math]::Min(200,$text.Length))}else{''}
     $lines=@(Get-NotificationLines $window.handle)
     $toasts.Add(@{app=$app.name;key=$key;text=$preview;lines=$lines})
     break
    }
   }
  }catch{}
 }
 $running=@(foreach($selected in $config.apps){
  if($selected.enabled -and @($windows | Where-Object {$_.process -in $selected.processes}).Count -gt 0){$selected.name}
 })
 $nameReplies=New-Object 'System.Collections.Generic.List[object]'
 if($config.wechat_names){
  Update-WechatNames $windows
  try{
   if($config.control_file -and [IO.File]::Exists($config.control_file) -and (Get-Item -LiteralPath $config.control_file).Length -lt 2048){
    $request=[IO.File]::ReadAllText($config.control_file,[Text.Encoding]::UTF8) | ConvertFrom-Json
    if($request.command -eq 'sender' -and $request.app -eq '微信' -and $request.request -ne $lastNameRequest){
     $lastNameRequest=$request.request
     $nameReplies.Add((Get-WechatNameReply $request))
    }
   }
  }catch{}
 }
 if($env:LINEDOG_NOTIFY_TEST_REPORT -and $lastProbe -ne ($running -join "|")){
  try{
   $summary=@{windows=$windows.Count;running=$running;version='native-process-name-v1'} | ConvertTo-Json -Compress
   [IO.File]::WriteAllText(($env:LINEDOG_NOTIFY_TEST_REPORT+'.collector.json'),$summary,(New-Object Text.UTF8Encoding($false)))
   $lastProbe=$running -join '|'
  }catch{}
 }
 @{type='snapshot';counts=$counts;toasts=@($toasts.ToArray());running=$running;name_replies=@($nameReplies.ToArray())} | ConvertTo-Json -Compress -Depth 6 | ForEach-Object { [Console]::WriteLine($_) }
 [Console]::Out.Flush()
 Start-Sleep -Milliseconds 1000
}
