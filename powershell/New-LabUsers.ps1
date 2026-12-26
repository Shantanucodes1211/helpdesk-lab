<#
.SYNOPSIS
  Creates Active Directory accounts from a CSV file.
.DESCRIPTION
  For a Windows Server domain controller, or a PC with the RSAT Active Directory
  tools. Each account gets a random temporary password and must change it at first
  sign-in. Existing accounts are skipped, so the script is safe to run again.
  The passwords are returned as objects and never written to disk.
.EXAMPLE
  .\New-LabUsers.ps1 -Path .\new-starters.csv -OrganizationalUnit "OU=Staff,DC=corp,DC=lab,DC=test" -WhatIf
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)] [ValidateScript({ Test-Path $_ -PathType Leaf })] [string] $Path,
    [Parameter(Mandatory)] [string] $OrganizationalUnit,
    [string] $Domain = 'corp.lab.test'
)
$ErrorActionPreference = 'Stop'

function New-TemporaryPassword {
    # Works in Windows PowerShell 5.1 as well as PowerShell 7.
    $bytes = New-Object byte[] 12
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    'Aa1-' + [Convert]::ToBase64String($bytes)
}

$rows = @(Import-Csv -Path $Path)
$required = 'Username', 'FirstName', 'LastName', 'Department', 'Title', 'Groups'
$missing = $required | Where-Object { $rows.Count -eq 0 -or $_ -notin $rows[0].PSObject.Properties.Name }
if ($missing) { throw "The CSV has no rows or lacks these columns: $($missing -join ', ')" }

foreach ($row in $rows) {
    $result = [pscustomobject]@{ Username = $row.Username; Status = ''; TemporaryPassword = $null }
    try {
        if ($row.Username -notmatch '^[a-z0-9][a-z0-9._-]{0,19}$') { throw 'The username is not valid.' }
        if (Get-ADUser -Filter "SamAccountName -eq '$($row.Username)'") {
            $result.Status = 'Skipped, already exists'
        }
        elseif ($PSCmdlet.ShouldProcess($row.Username, 'Create account')) {
            $password = New-TemporaryPassword
            $user = @{
                Name                  = "$($row.FirstName) $($row.LastName)"
                DisplayName           = "$($row.FirstName) $($row.LastName)"
                GivenName             = $row.FirstName
                Surname               = $row.LastName
                SamAccountName        = $row.Username
                UserPrincipalName     = "$($row.Username)@$Domain"
                Department            = $row.Department
                Title                 = $row.Title
                Path                  = $OrganizationalUnit
                AccountPassword       = ConvertTo-SecureString $password -AsPlainText -Force
                ChangePasswordAtLogon = $true
                Enabled               = $true
            }
            New-ADUser @user
            $result.TemporaryPassword = $password
            $result.Status = 'Created'
            foreach ($group in ($row.Groups -split ';' | Where-Object { $_ })) {
                Add-ADGroupMember -Identity $group.Trim() -Members $row.Username
            }
        }
        else { $result.Status = 'Would be created' }
    }
    catch {
        # Keep going, so one bad row doesn't stop the others.
        $result.Status = "$($result.Status) Failed: $($_.Exception.Message)".Trim()
    }
    $result
}
