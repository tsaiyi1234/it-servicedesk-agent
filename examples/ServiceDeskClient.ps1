<#
.SYNOPSIS
    IT ServiceDesk Mock API - PowerShell Client
    適用於 Windows 環境、排程工作、監控腳本

.DESCRIPTION
    提供建單、查詢、更新、列表等功能
    支援 Windows PowerShell 5.1+ / PowerShell 7+

.EXAMPLE
    # 建立工單
    New-ServiceDeskTicket -Title "測試工單" -Description "說明" -RequesterEmail "user@xbria.com" -Priority High -Category Hardware

    # 列出工單
    Get-ServiceDeskTickets -Status Open -Priority High

    # 更新工單
    Update-ServiceDeskTicket -TicketId "uuid" -Status InProgress -AssigneeEmail "it@xbria.com"
#>

param(
    [string]$BaseUrl = "http://localhost:8083",
    [string]$ApiKey = "test-api-key"
)

# 共用 HTTP 設定
$headers = @{
    "Authorization" = "Bearer $ApiKey"
    "Content-Type"  = "application/json"
}

$defaultParams = @{
    Uri         = ""
    Method      = "GET"
    Headers     = $headers
    ContentType = "application/json"
    ErrorAction = "Stop"
}

function Invoke-ServiceDeskApi {
    param(
        [string]$Endpoint,
        [string]$Method = "GET",
        [object]$Body = $null,
        [hashtable]$QueryParams = @{}
    )

    $uri = "$BaseUrl$Endpoint"
    if ($QueryParams.Count -gt 0) {
        $query = $QueryParams.GetEnumerator() | ForEach-Object { "$($_.Key)=$([System.Web.HttpUtility]::UrlEncode($_.Value))" } -join "&"
        $uri += "?$query"
    }

    $params = @{
        Uri         = $uri
        Method      = $Method
        Headers     = $headers
        ContentType = "application/json"
        ErrorAction = "Stop"
    }

    if ($Body) {
        $params.Body = $Body | ConvertTo-Json -Depth 5
    }

    try {
        $response = Invoke-RestMethod @params
        return $response
    } catch {
        $statusCode = $_.Exception.Response.StatusCode.value__
        $body = $_.Exception.Response.GetResponseStream() | ForEach-Object { (New-Object IO.StreamReader $_).ReadToEnd() }
        Write-Error "API Error [$statusCode]: $body"
        throw
    }
}

# ==================== 公開函數 ====================

function Test-ServiceDeskHealth {
    <#
    .SYNOPSIS
        檢查 API 服務健康狀態
    #>
    Invoke-ServiceDeskApi -Endpoint "/health"
}

function New-ServiceDeskTicket {
    <#
    .SYNOPSIS
        建立新工單
    .PARAMETER Title
        工單標題 (必要)
    .PARAMETER Description
        詳細描述 (必要)
    .PARAMETER RequesterEmail
        請求者信箱 (必要)
    .PARAMETER RequesterName
        請求者姓名
    .PARAMETER Priority
        優先級: Low, Medium, High, Critical (預設: Medium)
    .PARAMETER Category
        類別: Hardware, Software, Network, Access, Email, Security, Account, General, Other (預設: General)
    .PARAMETER AssigneeEmail
        指派人信箱
    .PARAMETER Tags
        標籤陣列
    .PARAMETER Metadata
        額外資料
    #>
    param(
        [Parameter(Mandatory)][string]$Title,
        [Parameter(Mandatory)][string]$Description,
        [Parameter(Mandatory)][string]$RequesterEmail,
        [string]$RequesterName,
        [ValidateSet("Low","Medium","High","Critical")][string]$Priority = "Medium",
        [ValidateSet("Hardware","Software","Network","Access","Email","Security","Account","General","Other")][string]$Category = "General",
        [string]$AssigneeEmail,
        [string[]]$Tags,
        [hashtable]$Metadata
    )

    $body = @{
        title           = $Title
        description     = $Description
        requester_email = $RequesterEmail
        priority        = $Priority.ToLower()
        category        = $Category.ToLower()
    }

    if ($RequesterName)     { $body.requester_name  = $RequesterName }
    if ($AssigneeEmail)     { $body.assignee_email  = $AssigneeEmail }
    if ($Tags)              { $body.tags            = $Tags }
    if ($Metadata)          { $body.metadata        = $Metadata }

    Invoke-ServiceDeskApi -Endpoint "/api/v1/tickets" -Method "POST" -Body $body
}

function Get-ServiceDeskTicket {
    <#
    .SYNOPSIS
        查詢單筆工單 (依 ID 或工單號)
    .PARAMETER TicketId
        工單 UUID
    .PARAMETER TicketNumber
        工單號 (如 INC-202611250001)
    #>
    param(
        [Parameter(ParameterSetName="ById")][string]$TicketId,
        [Parameter(ParameterSetName="ByNumber", Mandatory)][string]$TicketNumber
    )

    if ($TicketNumber) {
        Invoke-ServiceDeskApi -Endpoint "/api/v1/tickets/number/$([System.Web.HttpUtility]::UrlEncode($TicketNumber))"
    } else {
        Invoke-ServiceDeskApi -Endpoint "/api/v1/tickets/$TicketId"
    }
}

function Get-ServiceDeskTickets {
    <#
    .SYNOPSIS
        列出工單 (支援篩選、分頁、搜尋)
    .PARAMETER Page
        頁碼 (預設: 1)
    .PARAMETER PageSize
        每頁筆數 (預設: 20)
    .PARAMETER Status
        狀態篩選
    .PARAMETER Priority
        優先級篩選
    .PARAMETER Category
        類別篩選
    .PARAMETER AssigneeEmail
        指派人篩選
    .PARAMETER RequesterEmail
        請求者篩選
    .PARAMETER SearchQuery
        全文搜尋
    .PARAMETER SortBy
        排序欄位 (預設: created_at)
    .PARAMETER SortOrder
        排序方向: asc, desc (預設: desc)
    #>
    param(
        [int]$Page = 1,
        [int]$PageSize = 20,
        [ValidateSet("Open","InProgress","PendingUser","PendingVendor","Resolved","Closed","Cancelled")][string]$Status,
        [ValidateSet("Low","Medium","High","Critical")][string]$Priority,
        [ValidateSet("Hardware","Software","Network","Access","Email","Security","Account","General","Other")][string]$Category,
        [string]$AssigneeEmail,
        [string]$RequesterEmail,
        [string]$SearchQuery,
        [string]$SortBy = "created_at",
        [ValidateSet("asc","desc")][string]$SortOrder = "desc"
    )

    $params = @{
        page        = $Page
        page_size   = $PageSize
        sort_by     = $SortBy
        sort_order  = $SortOrder
    }

    if ($Status)          { $params.status          = $Status.ToLower().Replace("_","_") }
    if ($Priority)        { $params.priority        = $Priority.ToLower() }
    if ($Category)        { $params.category        = $Category.ToLower() }
    if ($AssigneeEmail)   { $params.assignee_email  = $AssigneeEmail }
    if ($RequesterEmail)  { $params.requester_email = $RequesterEmail }
    if ($SearchQuery)     { $params.search_query    = $SearchQuery }

    Invoke-ServiceDeskApi -Endpoint "/api/v1/tickets" -QueryParams $params
}

function Update-ServiceDeskTicket {
    <#
    .SYNOPSIS
        更新工單
    .PARAMETER TicketId
        工單 UUID (必要)
    .PARAMETER Status
        狀態
    .PARAMETER Priority
        優先級
    .PARAMETER Category
        類別
    .PARAMETER AssigneeEmail
        指派人
    .PARAMETER Resolution
        解決方案
    .PARAMETER Tags
        標籤
    #>
    param(
        [Parameter(Mandatory)][string]$TicketId,
        [ValidateSet("Open","InProgress","PendingUser","PendingVendor","Resolved","Closed","Cancelled")][string]$Status,
        [ValidateSet("Low","Medium","High","Critical")][string]$Priority,
        [ValidateSet("Hardware","Software","Network","Access","Email","Security","Account","General","Other")][string]$Category,
        [string]$AssigneeEmail,
        [string]$Resolution,
        [string[]]$Tags
    )

    $body = @{}
    if ($Status)          { $body.status          = $Status.ToLower().Replace("_","_") }
    if ($Priority)        { $body.priority        = $Priority.ToLower() }
    if ($Category)        { $body.category        = $Category.ToLower() }
    if ($AssigneeEmail)   { $body.assignee_email  = $AssigneeEmail }
    if ($Resolution)      { $body.resolution      = $Resolution }
    if ($Tags)            { $body.tags            = $Tags }

    Invoke-ServiceDeskApi -Endpoint "/api/v1/tickets/$TicketId" -Method "PATCH" -Body $body
}

function Add-ServiceDeskComment {
    <#
    .SYNOPSIS
        新增工單備註
    .PARAMETER TicketId
        工單 UUID (必要)
    .PARAMETER Comment
        備註內容 (必要)
    .PARAMETER AuthorEmail
        留言者信箱 (必要)
    .PARAMETER Internal
        是否內部備註 (預設: $false)
    #>
    param(
        [Parameter(Mandatory)][string]$TicketId,
        [Parameter(Mandatory)][string]$Comment,
        [Parameter(Mandatory)][string]$AuthorEmail,
        [switch]$Internal
    )

    $body = @{
        comment      = $Comment
        author_email = $AuthorEmail
        internal     = $Internal.IsPresent
    }

    Invoke-ServiceDeskApi -Endpoint "/api/v1/tickets/$TicketId/comments" -Method "POST" -Body $body
}

function Get-ServiceDeskTicketHistory {
    <#
    .SYNOPSIS
        取得工單歷史/審計軌跡
    #>
    param([Parameter(Mandatory)][string]$TicketId)
    Invoke-ServiceDeskApi -Endpoint "/api/v1/tickets/$TicketId/history"
}

function Get-ServiceDeskTicketComments {
    <#
    .SYNOPSIS
        取得工單備註
    #>
    param([Parameter(Mandatory)][string]$TicketId)
    Invoke-ServiceDeskApi -Endpoint "/api/v1/tickets/$TicketId/comments"
}

# ==================== 便利函數 ====================

function New-MonitoringTicket {
    <#
    .SYNOPSIS
        快速建立監控告警工單
    #>
    param(
        [Parameter(Mandatory)][string]$Title,
        [Parameter(Mandatory)][string]$Description,
        [Parameter(Mandatory)][string]$Host,
        [Parameter(Mandatory)][string]$Metric,
        [Parameter(Mandatory)][double]$Value,
        [ValidateSet("Warning","Critical")][string]$Severity = "Critical",
        [string]$RequesterEmail = "monitoring@xbria.com"
    )

    $priority = if ($Severity -eq "Critical") { "Critical" } else { "High" }
    $tags = @("monitoring", $Metric, "auto-generated", $Severity.ToLower())
    $metadata = @{
        host   = $Host
        metric = $Metric
        value  = $Value
        severity = $Severity
    }

    New-ServiceDeskTicket `
        -Title "[監控告警] $Title" `
        -Description "$Description`n`n主機: $Host`n指標: $Metric`n數值: $Value`n嚴重度: $Severity" `
        -RequesterEmail $RequesterEmail `
        -RequesterName "監控系統" `
        -Priority $priority `
        -Category "Hardware" `
        -Tags $tags `
        -Metadata $metadata
}

function New-EmailTicket {
    <#
    .SYNOPSIS
        快速建立郵件轉單工單
    #>
    param(
        [Parameter(Mandatory)][string]$Subject,
        [Parameter(Mandatory)][string]$Body,
        [Parameter(Mandatory)][string]$From,
        [ValidateSet("Low","Medium","High","Critical")][string]$Priority = "Medium",
        [ValidateSet("Hardware","Software","Network","Access","Email","Security","Account","General","Other")][string]$Category = "General"
    )

    $tags = @("email", "auto-generated")
    $metadata = @{
        source = "email"
        original_subject = $Subject
    }

    New-ServiceDeskTicket `
        -Title "[郵件轉單] $Subject" `
        -Description "來源：郵件轉單`n寄件者：$From`n`n內容：`n$Body" `
        -RequesterEmail $From `
        -Priority $Priority `
        -Category $Category `
        -Tags $tags `
        -Metadata $metadata
}

# ==================== 使用範例 ====================

if ($MyInvocation.InvocationName -eq "ServiceDeskClient.ps1") {
    Write-Host "=== IT ServiceDesk PowerShell Client Demo ===" -ForegroundColor Cyan

    # 健康檢查
    $health = Test-ServiceDeskHealth
    Write-Host "Health: $($health | ConvertTo-Json -Compress)" -ForegroundColor Green

    # 建立監控告警工單
    $ticket = New-MonitoringTicket `
        -Title "CPU 使用率超過 90%" `
        -Description "伺服器 web-01 CPU 連續 5 分鐘超過 90%" `
        -Host "web-01" `
        -Metric "cpu_usage" `
        -Value 94 `
        -Severity "Critical"

    Write-Host "建立工單: $($ticket.ticket_number) - $($ticket.title)" -ForegroundColor Green

    # 更新狀態
    $updated = Update-ServiceDeskTicket -TicketId $ticket.id -Status "InProgress" -AssigneeEmail "ops@xbria.com"
    Write-Host "更新狀態: $($updated.status)" -ForegroundColor Green

    # 新增備註
    Add-ServiceDeskComment -TicketId $ticket.id -Comment "已登入伺服器排查，發現 java 進程佔用 85% CPU" -AuthorEmail "ops@xbria.com"

    # 列出高優先級待處理
    $result = Get-ServiceDeskTickets -Status "Open" -Priority "High" -Page 1 -PageSize 10
    Write-Host "高優先級待處理工單: $($result.total) 筆" -ForegroundColor Green
    $result.tickets | ForEach-Object {
        Write-Host "  - $($_.ticket_number): $($_.title)"
    }
}