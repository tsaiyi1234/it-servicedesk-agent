# VPN 連線問題排除指南

## 類別：網路 > VPN
## 標籤：vpn, 連線, 遠端工作, 故障排除, cisco anyconnect, forticlient

---

## 1. 無法連線 VPN

### 錯誤：連線逾時 / 伺服器無回應
**可能原因**：
- 網路防火牆封鎖 VPN 連接埠 (UDP 500/4500, TCP 443)
- 家用路由器未開啟 VPN Pass-through
- ISP 封鎖 VPN 流量
- VPN 伺服器維護中

**排查步驟**：
1. 確認網路連線正常 (可瀏覽網頁)
2. 嘗試使用手機熱點測試 (排除家用網路問題)
3. 檢查防火牆/防毒軟體是否封鎖 VPN 用戶端
4. 聯繫 IT 確認 VPN 伺服器狀態
5. 嘗試切換協定：IKEv2 → SSL VPN → L2TP/IPsec

**常見解決方案**：
- 家用路由器設定 → 開啟「IPSec Pass-through」、「PPTP Pass-through」
- Windows 防火牆 → 允許 Cisco AnyConnect / FortiClient 通過
- 重新安裝 VPN 用戶端 (清除舊設定檔)

---

### 錯誤：憑證驗證失敗
**現象**：顯示「伺服器憑證不受信任」或「憑證過期」

**解決方案**：
1. 系統時間同步：確認電腦時間正確 (UTC+8)
2. 更新根憑證：Windows Update 安裝最新根憑證更新
3. 重新下載 VPN 設定檔 (向 IT 申請新的 `.xml` 或 `.mobileconfig`)
4. 清除舊憑證：`certmgr.msc` → 受信任的根憑證授權單位 → 移除舊 VPN 憑證

---

## 2. 連線成功但無法存取內部資源

### 症狀：VPN 已連線，但無法存取內部網站/檔案伺服器/資料庫
**可能原因**：
- 分流模式：只有特定網段走 VPN
- DNS 解析問題
- 路由表未正確更新

**排查步驟**：
1. 測試 IP 直連：`ping 10.x.x.x` (內部伺服器 IP)
2. 測試 DNS：`nslookup internal-server.company.local`
3. 檢查路由表：`route print` 確認有指向 VPN 介面的路由
4. 嘗試清除 DNS 快取：`ipconfig /flushdns`

**解決方案**：
- 強制全域流量走 VPN (Full Tunnel) - 需 IT 協助調整原則
- 手動加入路由：`route add 10.0.0.0 mask 255.0.0.0 <VPN_GATEWAY_IP>`
- 變更 DNS 伺服器為公司內部 DNS

---

## 3. 斷線/重連問題

### 頻繁斷線 (每隔幾分鐘)
**可能原因**：
- 網路不穩定 (Wi-Fi 訊號弱、頻寬飽和)
- VPN 逾時設定過短
- 多裝置同時使用同一帳號 (某些原則限制單一連線)

**解決方案**：
1. 改用有線網路
2. 關閉不必要的串流/下載
3. 確認無其他裝置使用同帳號連線
4. 向 IT 申請調整 `Idle Timeout` / `Session Timeout` 設定

### 睡眠/休眠後無法自動重連
**解決方案**：
1. 設定 VPN 用戶端「啟動時自動連線」
2. Windows 電源選項 → 網路卡 → 取消「允許電腦關閉此裝置以節省電源」
3. 使用腳本監控自動重連 (參考 IT 提供的重連腳本)

---

## 4. 多因子認證 (MFA) 問題

### 推播通知收不到 / 驗證碼錯誤
**排查**：
1. 確認手機網路正常、未開啟勿擾模式
2. 檢查 Microsoft Authenticator / Google Authenticator 時間同步
3. 嘗試備用驗證方式 (SMS、電話、備用代碼)
4. 重新註冊 MFA：登入 `https://aka.ms/mfasetup` 重新設定

---

## 5. 不同用戶端設定

### Cisco AnyConnect
- 版本建議：4.10.x 或更新
- 設定檔：`%ProgramData%\Cisco\Cisco AnyConnect Secure Mobility Client\Profile\`
- 日誌：`%ProgramData%\Cisco\Cisco AnyConnect Secure Mobility Client\Log\`

### FortiClient
- 版本建議：7.0.x 或更新
- 設定檔：`%APPDATA%\Fortinet\FortiClient\conf\`
- 修復工具：FortiClient 工具箱 → 修復

### Windows 內建 VPN (IKEv2)
- 設定：設定 → 網路和網際網路 → VPN → 新增 VPN 連線
- 類型：IKEv2
- 登入資訊類型：使用者名稱和密碼 + 電腦憑證

---

## 6. 效能優化

### VPN 連線速度慢
**優化建議**：
1. 選擇地理位置最近的 VPN 閘道
2. 避開尖峰時段 (上午 9-10 點、下午 18-19 點)
3. 關閉不必要的雲端同步 (OneDrive、Dropbox 等)
4. 瀏覽器停用硬體加速 (某些情況下改善)
5. MTU 調整：`netsh interface ipv4 set subinterface "VPN介面名稱" mtu=1350 store=persistent`

---

## 相關連結
- [Cisco AnyConnect 管理員指南](https://www.cisco.com/c/en/us/support/security/anyconnect-secure-mobility-client/products-installation-and-configuration-guides-list.html)
- [FortiClient EMS 管理](https://docs.fortinet.com/document/forticlient-ems/7.0.0/administration-guide)
- [Windows VPN 疑難排解](https://learn.microsoft.com/windows-server/remote/remote-access/vpn/vpn-troubleshoot)

---

## 更新記錄
| 版本 | 日期 | 變更內容 | 作者 |
|------|------|----------|------|
| 1.0 | 2025-01-15 | 初版建立 | IT Team |