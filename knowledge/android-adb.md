# Android | بررسی اتصال ADB

<div dir="rtl" align="right">
<p>برای عیب‌یابی اتصال گوشی خودتان، ابتدا کابل داده و فعال بودن USB debugging را بررسی کنید. فقط دستگاه و رایانه مورد اعتماد خود را مجاز کنید. ابزار رسمی Android Platform Tools باید نصب و در PATH باشد.</p>
</div>

```powershell
if (-not (Get-Command adb -ErrorAction SilentlyContinue)) {
    $report = "ADB not found. Install Android Platform Tools first."
} else {
    $report = (adb devices -l 2>&1 | Out-String)
}
$report | Set-Clipboard
$report
```

| Status | Meaning |
| --- | --- |
| device | ADB connection is available |
| unauthorized | Confirm the debugging authorization on the phone |
| offline | Recheck the connection and restart ADB if necessary |
| empty list | Check data cable, debugging settings and USB drivers |

<div dir="rtl" align="right">
<p>شناسه دستگاه در خروجی ADB ممکن است اطلاعات خصوصی باشد. قبل از انتشار گزارش آن را حذف کنید. پس از پایان کار، در صورت عدم نیاز USB debugging را غیرفعال کنید.</p>
</div>

[Official ADB documentation](https://developer.android.com/tools/adb) · [MobileConnector](https://github.com/AghaJ0n/MobileConnector) · [Back to knowledge base](README.md)
