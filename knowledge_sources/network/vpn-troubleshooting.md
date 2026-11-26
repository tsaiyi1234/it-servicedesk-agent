# VPN 連線問題排查指南

## 常見錯誤代碼

### 錯誤 800 - 找不到 VPN 伺服器
**類別**: 網路 > VPN
**標籤**: vpn, forticlient, pulse secure, 連線失敗

#### 症狀
- FortiClient / Pulse Secure 顯示「無法連線到 VPN 伺服器」
- 錯誤代碼 800 或 "The VPN server is unreachable"

#### 排查步驟
1. **確認網路連線**: 可上網、可解析 DNS (nslookup vpn.company.com)
2. **檢查防火牆/防毒**: 暫時關閉 Windows Defender / 協力廠商防毒測試
3. **確認 VPN 伺服器位址**: 與 IT 確認最新 VPN 閘道位址
4. **重新安裝 VPN 用戶端**: 移除舊版 → 從內部入口下載最新版安裝
5. **檢查憑證**: `certmgr.msc` → 信任的根憑證授權單位 → 確認公司 CA 憑證存在

---

### 錯誤 619 - 連接埠已關閉
**類別**: 網路 > VPN
**標籤**: vpn, pptp, l2tp, 連接埠封鎖

#### 症狀
- 連線過程中斷，錯誤 619 "A connection to the remote computer could not be established"

#### 解決方案
1. 確認 Router/防火牆開啟 GRE 協定 (PPTP) 或 UDP 500/4500 (L2TP/IPsec)
2. 啟用 VPN 穿透功能 (VPN Passthrough)
3. 改用 SSL VPN (FortiClient/Pulse Secure) 繞過連接埠限制

---

## 分流設定 (Split Tunneling)
**類別**: 網路 > VPN
**標籤**: vpn, 分流, 效能, 存取內網

### 何時啟用分流
- 需同時存取內網資源 (檔案伺服器、內部系統) 和外部網路
- 視訊會議、雲端硬碟同步不需走 VPN 流量

### 設定方式 (FortiClient)
1. 開啟 FortiClient → 設定 → VPN 設定
2. 勾選 `Enable Split Tunneling`
3. 新增內網網段 (例: 10.0.0.0/8, 192.168.0.0/16)
4. 儲存並重新連線

### 注意事項
- 分流僅適用受信任網路環境
- 敏感資料系統 (ERP、HR、財務) 建議關閉分流強制走 VPN