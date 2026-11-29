<#
  Auto-clicks "Allow" on Chrome's "Allow remote debugging?" prompt.

  Usage:
    powershell -ExecutionPolicy Bypass -File ChromeAutoAllowDebug.ps1              # run for 30 min
    powershell -ExecutionPolicy Bypass -File ChromeAutoAllowDebug.ps1 -Minutes 0   # run until Ctrl+C
    powershell -ExecutionPolicy Bypass -File ChromeAutoAllowDebug.ps1 -DryRun      # only report, never click
    # Chrome in another language: pass the localized dialog title and button text
    powershell -ExecutionPolicy Bypass -File ChromeAutoAllowDebug.ps1 -DialogTitle '...' -ButtonName '...'

  WARNING: while this runs, ANY local program that connects to Chrome's debug port
  gets full control of your browser (cookies, logged-in sessions). Keep it time-limited.
#>
param(
    [int]$Minutes = 30,
    [int]$IntervalMs = 700,
    [switch]$DryRun,
    [string]$DialogTitle = 'Allow remote debugging?',
    [string]$ButtonName = 'Allow'
)

Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$AE   = [System.Windows.Automation.AutomationElement]
$Tree = [System.Windows.Automation.TreeScope]
$CT   = [System.Windows.Automation.ControlType]

$condButton = New-Object System.Windows.Automation.AndCondition(
    (New-Object System.Windows.Automation.PropertyCondition($AE::ControlTypeProperty, $CT::Button)),
    (New-Object System.Windows.Automation.PropertyCondition($AE::NameProperty, $ButtonName)))
$condTitle = New-Object System.Windows.Automation.PropertyCondition($AE::NameProperty, $DialogTitle)
$condChromeWin = New-Object System.Windows.Automation.PropertyCondition($AE::ClassNameProperty, 'Chrome_WidgetWin_1')

$deadline = if ($Minutes -gt 0) { (Get-Date).AddMinutes($Minutes) } else { [datetime]::MaxValue }
Write-Host "Watching for '$DialogTitle' (until $deadline). Ctrl+C to stop."

function Find-AllowButton {
    $chromePids = @(Get-Process chrome -ErrorAction SilentlyContinue | ForEach-Object Id)
    if (-not $chromePids) { return $null }
    $wins = $AE::RootElement.FindAll($Tree::Children, $condChromeWin)
    foreach ($w in $wins) {
        try {
            if ($chromePids -notcontains $w.Current.ProcessId) { continue }
            # The dialog is either its own top-level window titled with the prompt,
            # or a child of the browser window containing a text element with that title.
            $dialog = if ($w.Current.Name -eq $DialogTitle) { $w } else { $w.FindFirst($Tree::Descendants, $condTitle) }
            if (-not $dialog) { continue }
            $btn = $w.FindFirst($Tree::Descendants, $condButton)
            if ($btn) { return $btn }
        } catch { }   # window vanished mid-scan
    }
    return $null
}

while ((Get-Date) -lt $deadline) {
    $btn = Find-AllowButton
    if ($btn) {
        $ts = Get-Date -Format 'HH:mm:ss'
        if ($DryRun) {
            Write-Host "[$ts] Found Allow button (dry run, not clicking)."
        } else {
            try {
                $btn.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
                Write-Host "[$ts] Clicked Allow."
            } catch {
                Write-Host "[$ts] Found button but Invoke failed: $($_.Exception.Message)"
            }
        }
        Start-Sleep -Milliseconds 1500
    }
    Start-Sleep -Milliseconds $IntervalMs
}
Write-Host 'Time limit reached, exiting.'
