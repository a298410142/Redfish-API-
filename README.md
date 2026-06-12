# Redfish Tester — BMC Redfish API 自動化測試工具

針對 Windows 環境開發的 BMC Redfish API 自動化測試工具，涵蓋 Redfish 規範的主要功能驗證（共 71 項測試），執行後自動產生 HTML / Excel / JSON 測試報告。

## 特色

- **71 項測試**橫跨 11 個類別：Service Root 協定、認證/Session、Systems（CPU/記憶體/儲存/網卡）、Chassis（溫度/風扇/電源）、Managers（BMC 韌體/網路/SEL）、UpdateService、AccountService、Event/Task/Certificate/Telemetry、全資源樹連結爬蟲驗證、錯誤處理、寫入測試
- **預設唯讀**：不會改變 BMC 狀態；寫入測試（電源控制、BMC 重啟等）需以 `--enable-write` 明確啟用
- **三種報告格式**：自包含單檔 HTML（含統計圖表與每項測試的 request/response 證據）、Excel（四工作表）、JSON（自動化整合用）
- **CLI + GUI** 雙介面，共用同一套測試引擎
- **廠商相容**：BMC 未實作的可選資源回報 SKIP 而非 FAIL；自簽憑證預設可用
- **可打包成免安裝 .exe**（PyInstaller）

## 安裝

需求：Python 3.10 以上

```bat
pip install -r requirements.txt
```

## 使用方式

### 命令列（CLI）

```bat
REM 基本用法（預設只跑唯讀測試，密碼省略則互動輸入）
python main.py --host 192.168.1.100 --user admin

REM 指定類別與報告格式
python main.py --host 192.168.1.100 --user admin --password ****** ^
    --categories Proto,Auth,Systems --formats html,xlsx,json

REM 啟用寫入測試（請勿對生產機器使用！）
python main.py --host 192.168.1.100 --user admin --enable-write ^
    --write-groups power,boot,account

REM 列出全部測試項目
python main.py --list

REM 使用設定檔（CLI 參數可覆寫設定檔值）
python main.py --config config.json
```

報告預設輸出至 `reports\<host>_<時間戳>\`。Exit code：無 FAIL/ERROR 為 0，否則為 1（可整合 CI）。

完整參數請見 `python main.py --help`，範例設定檔見 `config.example.json`。

### 圖形介面（GUI）

```bat
python gui_main.py
```

輸入連線資訊、勾選測試類別後按「開始測試」；完成後可直接按「開啟 HTML 報告」。啟用寫入測試時會跳出警告確認。

## 測試類別一覽

| 類別 | ID 前綴 | 內容 |
|---|---|---|
| Proto | PROTO | Service Root、Redfish 版本、OData 文件、回應標頭 |
| Auth | AUTH | Basic/Session 認證、401 行為、token 生命週期 |
| Systems | SYS | 系統屬性、電源狀態、CPU/記憶體/儲存/網卡、Boot 設定 |
| Chassis | CHA | 機箱屬性、溫度/風扇/電壓讀值與閾值、電源供應器 |
| Managers | MGR | BMC 韌體、網路協定/介面、SEL 日誌、虛擬媒體、時間 |
| Update | UPD | UpdateService、韌體版本清單 |
| Account | ACC | 密碼策略、帳號/角色、密碼不得洩漏 |
| Services | SVC | Event/Task/Certificate/Telemetry 能力 |
| Validation | VAL | 全資源樹爬蟲：壞連結、@odata 屬性、Status 列舉 |
| Errors | ERR | 404/401 錯誤格式、非法操作拒絕 |
| Write | WR | 電源重啟/循環、Boot override、測試帳號、HostName、BMC 重啟（需 `--enable-write`）|

### 寫入測試群組（`--write-groups`）

`power`（GracefulRestart）、`power-cycle`（ForceOff→On）、`boot`（Boot override 設定+還原）、`account`（測試帳號建立/刪除）、`network`（HostName 修改+還原）、`bmc-reset`（BMC 重啟，永遠最後執行）。所有寫入測試皆「記錄原狀 → 動作 → 驗證 → 還原」。

## 打包成 Windows 執行檔

```bat
build_exe.bat
```

產出 `dist\redfish-tester.exe`（CLI）與 `dist\redfish-tester-gui.exe`（GUI），免安裝 Python 即可執行。

## 開發與驗證（無需實體 BMC）

```bat
REM 自我測試：啟動內建 mock BMC，跑完整套件並斷言每項預期結果
python -m selftest.run_selftest

REM 手動啟動 mock BMC（http://127.0.0.1:8000，帳密 admin / Passw0rd!23）
python -m mock_server.mock_redfish_server 8000
python main.py --host 127.0.0.1 --port 8000 --scheme http --user admin --password Passw0rd!23
```

亦可搭配 DMTF 官方 [Redfish-Mockup-Server](https://github.com/DMTF/Redfish-Mockup-Server) 與公開 mockup bundle 做更完整的相容性測試。

## 專案結構

```
redfish_tester/        測試引擎
  client.py            Redfish HTTP 客戶端（認證/重試/證據紀錄）
  registry.py          @testcase 註冊機制與 TestContext
  runner.py            篩選、排序、寫入閘控、進度回報
  tests/               11 個測試模組（共 71 項測試）
  reporters/           HTML / Excel / JSON 報告產生器
  gui/                 tkinter 圖形介面
mock_server/           Mock BMC（開發/自測用）
selftest/              自我測試（迴歸測試）
```

## 新增測試

在 `redfish_tester/tests/` 對應模組加一個函式即可：

```python
@testcase("SYS-014", "我的新測試", "Systems", Severity.MEDIUM, order=33)
def my_test(ctx: TestContext):
    data = ctx.get_or_skip("/redfish/v1/Systems/1/Bios", "BIOS 設定")
    ctx.expect("Attributes" in data, "BIOS 資源缺少 Attributes")
```

`ctx.skip()` / `ctx.fail()` / `ctx.warn()` / `ctx.expect()` 控制結果；所有透過 `ctx.client` 發出的請求會自動記錄為報告中的證據。
